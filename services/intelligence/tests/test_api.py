import json
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from verichain.app import create_app
from verichain.contracts import CoreRequest


def transport(request):
    if request.url.path == "/health":
        return httpx.Response(200, json={"status": "ok"})
    if request.url.path == "/v1/policy/evaluate":
        assert request.headers["x-core-token"] == "local-demo-core"
        core = CoreRequest.model_validate_json(request.content)
        decision = "REVIEW" if core.contradiction_ids else "APPROVE"
        return httpx.Response(
            200,
            json={
                "id": core.decision_id,
                "decision": decision,
                "policy_version": "procurement/1.0.0",
                "policy_hash": "1" * 64,
                "findings": [
                    {
                        "code": "EVIDENCE_CONFLICT",
                        "disposition": "REVIEW",
                        "message": "The quotation disagrees with the purchase order.",
                        "evidence_ids": core.contradiction_ids,
                    }
                ]
                if core.contradiction_ids
                else [],
                "ledger_sequence": 1,
                "ledger_hash": "2" * 64,
            },
        )
    if request.url.path == "/v1/ledger/append":
        assert set(json.loads(request.content)) == {
            "observed_decision",
            "reviewer",
            "verification_reference",
            "synthetic",
            "reference",
        }
        return httpx.Response(
            200, json={"sequence": 2, "hash": "3" * 64, "timestamp": "2026-12-05T12:00:00Z"}
        )
    return httpx.Response(404)


def test_scenario_idempotency_graph_and_outcome(tmp_path):
    app = create_app(
        tmp_path / "ai.sqlite", "http://core", transport=httpx.MockTransport(transport)
    )
    with TestClient(app) as client:
        key = str(uuid4())
        headers = {"Idempotency-Key": key}
        result = client.post("/api/v1/scenarios/clean/run", headers=headers)
        assert result.status_code == 201
        result = result.json()
        assert result["receipt"]["decision"] == "APPROVE"
        assert result["evidence_conflict"]["state"] == "NO_CONFLICT_RECORDED"
        assert result["id"] == key
        assert client.post("/api/v1/scenarios/clean/run", headers=headers).json() == result
        assert client.post("/api/v1/scenarios/conflict/run", headers=headers).status_code == 409
        assert client.get(f"/api/v1/decisions/{key}/graph").json() == result["graph"]
        first_score = result["reliability"]["score"]
        payload = {
            "observed_decision": "APPROVE",
            "reviewer": "Synthetic reviewer",
            "verification_reference": "fixture/test-1",
            "verified": True,
        }
        assert client.post(f"/api/v1/decisions/{key}/outcome", json=payload).status_code == 200
        assert client.get(f"/api/v1/decisions/{key}").json()["outcome_attribution"] is None
        assert client.get("/api/v1/metrics").json()["feedback"]["synthetic"]["correct"] == 1
        later = client.post("/api/v1/scenarios/clean/run").json()
        assert later["reliability"]["score"] > first_score
        assert later["reliability"]["feedback_samples"] == 1


def test_disagreement_links_receipt_findings_to_sources_and_preserves_the_receipt(tmp_path):
    app = create_app(
        tmp_path / "ai.sqlite", "http://core", transport=httpx.MockTransport(transport)
    )
    with TestClient(app) as client:
        result = client.post("/api/v1/scenarios/conflict/run").json()
        detail = f"/api/v1/decisions/{result['id']}"
        assert result["receipt"]["decision"] == "REVIEW"
        assert result["evidence_conflict"] == {
            "state": "CONFLICTING",
            "finding_codes": ["EVIDENCE_CONFLICT"],
            "evidence_ids": sorted(result["receipt"]["findings"][0]["evidence_ids"]),
        }
        assert client.get(detail).json()["outcome_attribution"] is None
        payload = {
            "observed_decision": "BLOCK",
            "reviewer": "Synthetic reviewer",
            "verification_reference": "fixture/reconciliation",
            "verified": True,
        }
        feedback = client.post(f"{detail}/outcome", json=payload)
        assert feedback.status_code == 200
        recorded = client.get(detail).json()
        assert recorded["receipt"] == result["receipt"]
        assert recorded["evidence_conflict"] == result["evidence_conflict"]
        assert recorded["outcome"]["ledger_sequence"] == 2
        assert recorded["outcome_attribution"] == {
            "recorded_decision": "REVIEW",
            "reviewed_decision": "BLOCK",
            "determining_findings": result["receipt"]["findings"],
            "disagreement_cause": "undetermined",
        }
        evidence_ids = recorded["outcome_attribution"]["determining_findings"][0]["evidence_ids"]
        sources = {
            node["id"]: node["source"] for node in recorded["graph"]["nodes"] if "source" in node
        }
        assert evidence_ids
        assert all(sources[id_]["locator"] and sources[id_]["excerpt"] for id_ in evidence_ids)


def test_invalid_contract_and_unavailable_core_are_structured(tmp_path):
    def broken(_):
        raise httpx.ConnectError("offline")

    app = create_app(tmp_path / "ai.sqlite", "http://core", transport=httpx.MockTransport(broken))
    with TestClient(app) as client:
        assert (
            client.post("/api/v1/decisions", json={}).json()["error"]["code"] == "validation_error"
        )
        assert client.get("/health").json()["error"]["code"] == "core_unavailable"
        assert client.post("/api/v1/scenarios/clean/run").status_code == 502
        assert client.get("/api/v1/decisions").json() == []
