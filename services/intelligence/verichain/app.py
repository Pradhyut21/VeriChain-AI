import hashlib
import json
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, File, Header, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from pypdf.errors import PyPdfError

from .contracts import CoreReceipt, DecisionRequest, Outcome, Verdict
from .documents import MAX_UPLOAD, extract
from .pipeline import evidence_conflict, outcome_attribution, prepare, result_for
from .providers import Provider
from .scenarios import SCENARIOS, demo_files
from .storage import Store, serialize

ROOT = Path(__file__).resolve().parents[3]


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.code = code
        self.message = message


def problem(status, code, message, issues=None):
    details = {"code": code, "message": message}
    if issues is not None:
        details["issues"] = issues
    return JSONResponse(status_code=status, content={"error": details})


async def core_call(app, method, route, **kwargs):
    try:
        reply = await app.state.client.request(method, app.state.core_url + route, **kwargs)
        if reply.status_code == 409:
            raise Problem(
                409, "core_conflict", "The audit operation conflicts with an existing receipt"
            )
        if (
            reply.status_code == 422
            and reply.json().get("error", {}).get("code") == "decision_date_expired"
        ):
            raise Problem(
                422, "decision_date_expired", "Start a new decision for the current UTC date"
            )
        reply.raise_for_status()
        return reply.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise Problem(
            502, "core_unavailable", "Rust policy service could not complete the request"
        ) from exc


def summarize(rows):
    counts = {label: 0 for label in ("APPROVE", "REVIEW", "BLOCK")}
    cohorts = {
        "synthetic": {"outcomes": 0, "correct": 0},
        "reported": {"outcomes": 0, "correct": 0},
    }
    for synthetic, verdict, _, outcome in rows:
        counts[verdict] += 1
        if outcome:
            cohort = cohorts["synthetic" if synthetic else "reported"]
            cohort["outcomes"] += 1
            cohort["correct"] += json.loads(outcome)["observed_decision"] == verdict
    return {"decisions": sum(counts.values()), "counts": counts, "feedback": cohorts}


def create_app(store_path=None, core_url=None, transport=None):
    store = Store(store_path or os.getenv("VC_DB", "intelligence.sqlite"))

    @asynccontextmanager
    async def lifespan(app):
        await run_in_threadpool(store.initialize)
        app.state.provider = Provider.configured()
        app.state.core_url = (core_url or os.getenv("CORE_URL", "http://127.0.0.1:8001")).rstrip(
            "/"
        )
        async with (
            httpx.AsyncClient(
                timeout=6,
                transport=transport,
                limits=httpx.Limits(max_connections=24, max_keepalive_connections=12),
            ) as client,
            httpx.AsyncClient(timeout=15, transport=transport) as provider_client,
        ):
            app.state.client = client
            app.state.client.headers["x-core-token"] = os.getenv("CORE_TOKEN", "local-demo-core")
            app.state.provider_client = provider_client
            yield

    app = FastAPI(title="VeriChain Intelligence", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(Problem)
    async def failed(_, exc):
        return problem(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        return problem(
            422,
            "validation_error",
            "Request failed validation",
            [{"path": list(e["loc"]), "type": e["type"]} for e in exc.errors()],
        )

    @app.exception_handler(sqlite3.Error)
    async def storage_error(_, exc):
        return problem(503, "storage_unavailable", "Local transaction could not be completed")

    @app.get("/health")
    async def health():
        await core_call(app, "GET", "/health")
        return {
            "status": "ok",
            "service": "intelligence",
            "mode": app.state.provider.name if app.state.provider else "deterministic demo",
        }

    @app.post("/api/v1/documents", status_code=201)
    async def upload(file: UploadFile = File(...)):
        try:
            body = await file.read(MAX_UPLOAD + 1)
            doc = await run_in_threadpool(extract, file.filename or "", body)
        except (ValueError, PyPdfError, OSError, RecursionError) as exc:
            raise Problem(
                422,
                "invalid_document",
                "Document is unreadable, unsupported, or exceeds its evidence limits",
            ) from exc
        finally:
            await file.close()
        await run_in_threadpool(store.save_document, doc)
        return {key: value for key, value in doc.items() if key != "records"} | {
            "evidence_records": len(doc["records"])
        }

    async def decide(payload, decision_id, fingerprint=None):
        fingerprint = (
            fingerprint
            or hashlib.sha256(serialize(payload.model_dump(mode="json")).encode()).hexdigest()
        )
        pending = await run_in_threadpool(store.prepared, decision_id)
        if pending is None:
            documents = await run_in_threadpool(store.documents, payload.document_ids)
            if any(doc is None for doc in documents):
                raise Problem(404, "document_not_found", "One or more document IDs do not exist")
            if sum(len(doc["records"]) for doc in documents) > 64:
                raise Problem(422, "evidence_limit", "Use at most 64 evidence records per decision")
            if (
                sum(
                    len(row["evidence"]["excerpt"].encode())
                    for doc in documents
                    for row in doc["records"]
                )
                > 160_000
            ):
                raise Problem(422, "evidence_limit", "Evidence excerpts may total at most 160 KB")
            prepared = await prepare(
                payload,
                documents,
                decision_id,
                app.state.provider_client,
                None if payload.synthetic and app.state.force_demo else app.state.provider,
                run_in_threadpool,
            )
            pending = await run_in_threadpool(store.reserve, decision_id, fingerprint, prepared)
        stored_fingerprint, prepared, result = pending
        if fingerprint != stored_fingerprint:
            raise Problem(
                409, "idempotency_conflict", "Idempotency key already belongs to another input"
            )
        if result is not None:
            stored = await run_in_threadpool(store.get, decision_id)
            return {**stored, "evidence_conflict": evidence_conflict(stored)}
        start = perf_counter()
        raw = await core_call(app, "POST", "/v1/policy/evaluate", json=prepared["core"])
        try:
            receipt = CoreReceipt.model_validate(raw)
            if receipt.id != decision_id:
                raise ValueError("Mismatched receipt ID")
        except (ValidationError, ValueError) as exc:
            raise Problem(
                502, "invalid_core_response", "Core returned a receipt outside its contract"
            ) from exc
        observations = await run_in_threadpool(store.observations)
        result = result_for(prepared, receipt, observations, start)
        stored = await run_in_threadpool(store.finish, decision_id, result)
        return {**stored, "evidence_conflict": evidence_conflict(stored)}

    app.state.force_demo = os.getenv("VC_FORCE_SYNTHETIC_DEMO", "0") == "1"

    @app.post("/api/v1/decisions", status_code=201)
    async def decision(
        payload: DecisionRequest, idempotency_key: UUID | None = Header(default=None)
    ):
        return await decide(payload, str(idempotency_key or uuid4()))

    @app.get("/api/v1/decisions")
    async def list_decisions(
        limit: int = Query(50, ge=1, le=100),
        offset: int = Query(0, ge=0, le=10000),
        verdict: Verdict | None = None,
    ):
        entries = await run_in_threadpool(store.list, limit, offset, verdict)
        fields = (
            "id",
            "reference",
            "vendor",
            "amount_minor",
            "currency",
            "created_at",
            "synthetic",
            "receipt",
            "reliability",
            "outcome",
        )
        return [{key: entry[key] for key in fields} for entry in entries]

    async def get(id_):
        entry = await run_in_threadpool(store.get, str(id_))
        if entry is None:
            raise Problem(404, "decision_not_found", "No matching completed decision")
        return entry

    @app.get("/api/v1/decisions/{id}")
    async def get_decision(id: UUID):
        entry = await get(id)
        return {
            **entry,
            "outcome_attribution": outcome_attribution(entry),
            "evidence_conflict": evidence_conflict(entry),
        }

    @app.get("/api/v1/decisions/{id}/graph")
    async def get_graph(id: UUID):
        return (await get(id))["graph"]

    @app.post("/api/v1/decisions/{id}/outcome")
    async def outcome(id: UUID, payload: Outcome):
        entry = await get(id)
        fields = payload.model_dump(exclude={"verified"})
        event = await core_call(
            app,
            "POST",
            "/v1/ledger/append",
            json={**fields, "synthetic": entry["synthetic"], "reference": str(id)},
        )
        feedback = {
            **fields,
            "synthetic": entry["synthetic"],
            "ledger_sequence": event["sequence"],
            "ledger_hash": event["hash"],
            "recorded_at": event["timestamp"],
        }
        await run_in_threadpool(store.outcome, str(id), feedback)
        return feedback

    @app.get("/api/v1/metrics")
    async def metrics():
        return summarize(await run_in_threadpool(store.observations))

    @app.get("/api/v1/benchmarks")
    async def benchmarks():
        path = Path(os.getenv("VC_BENCHMARK", str(ROOT / "benchmark/results/summary.json")))

        def read_benchmarks():
            def read(asset, fallback):
                return (
                    json.loads(asset.read_text(encoding="utf-8")) if asset.is_file() else fallback
                )

            regression = read(path, {"status": "not_run", "systems": []})
            real = read(path.with_name("real-evidence-summary.json"), None)
            smoke = read(path.with_name("smoke.json"), {})
            regression_system = next(
                (system for system in regression["systems"] if system["id"] == "C"), None
            )
            safety = None
            if regression.get("synthetic") and regression_system:
                matrix = regression_system["confusion_matrix"]
                non_approval = [row for verdict, row in matrix.items() if verdict != "APPROVE"]
                safety = {
                    "unsafe_approvals": sum(row["APPROVE"] for row in non_approval),
                    "non_approval_cases": sum(sum(row.values()) for row in non_approval),
                    "tamper_detected": any(
                        item["scenario"] == "audit_tampering" and item["valid"] is False
                        for item in smoke.get("passed", [])
                    ),
                }
            return {**regression, "safety_regression": safety, "real_evidence": real}

        return await run_in_threadpool(read_benchmarks)

    @app.get("/api/v1/ledger/events")
    async def events(before: int | None = Query(None, gt=0), limit: int = Query(50, ge=1, le=100)):
        params = {"limit": limit}
        if before is not None:
            params["before"] = before
        return await core_call(app, "GET", "/v1/ledger/events", params=params)

    @app.get("/api/v1/ledger/verify")
    async def verify_ledger():
        return await core_call(app, "GET", "/v1/ledger/verify")

    @app.get("/api/v1/scenarios")
    async def scenarios():
        return [
            {"id": key, "title": value[0], "description": value[1], "synthetic": True}
            for key, value in SCENARIOS.items()
        ]

    @app.post("/api/v1/scenarios/{scenario}/run", status_code=201)
    async def run_scenario(scenario: str, idempotency_key: UUID | None = Header(default=None)):
        if scenario not in SCENARIOS:
            raise Problem(404, "scenario_not_found", "No matching synthetic scenario")
        decision_id = str(idempotency_key or uuid4())
        fingerprint = f"scenario/{scenario}"
        existing = await run_in_threadpool(store.prepared, decision_id)
        if existing and existing[0] != fingerprint:
            raise Problem(
                409, "idempotency_conflict", "Idempotency key already belongs to another input"
            )
        reference = f"DEMO-{decision_id[:8].upper()}"
        as_of = max(datetime.now(UTC).date(), datetime(2026, 2, 1, tzinfo=UTC).date())
        vendor, amount, files = demo_files(scenario, reference, as_of)
        docs = []
        if not existing:
            for filename, data in files:
                doc = await run_in_threadpool(extract, filename, data)
                await run_in_threadpool(store.save_document, doc)
                docs.append(doc["id"])
        return await decide(
            DecisionRequest(
                request_reference=reference,
                vendor=vendor,
                amount_minor=amount,
                document_ids=docs,
                as_of=as_of,
                synthetic=True,
            ),
            decision_id,
            fingerprint,
        )

    return app


app = create_app()
