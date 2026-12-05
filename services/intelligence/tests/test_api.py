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
                "findings": [],
                "ledger_sequence": 1,
                "ledger_hash": "2" * 64,
            },
        )
    if request.url.path == "/v1/ledger/append":
        assert json.loads(request.content)["observed_decision"] == "APPROVE"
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
        assert client.get("/api/v1/metrics").json()["feedback"]["synthetic"]["correct"] == 1
        later = client.post("/api/v1/scenarios/clean/run").json()
        assert later["reliability"]["score"] > first_score
        assert later["reliability"]["feedback_samples"] == 1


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
