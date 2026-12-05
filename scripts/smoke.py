"""Run the VeriChain eight-scenario acceptance suite against disposable service databases."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from time import perf_counter

import httpx

CASES = {
    "clean": ("APPROVE", None),
    "budget": ("BLOCK", "BUDGET_OR_CURRENCY"),
    "conflict": ("REVIEW", "EVIDENCE_CONFLICT"),
    "missing": ("REVIEW", "MISSING_APPROVAL"),
    "outdated": ("REVIEW", "OUTDATED_EVIDENCE"),
    "injection": ("REVIEW", "UNTRUSTED_INSTRUCTIONS"),
}


def run(base, core_db):
    results = []
    with httpx.Client(base_url=base, timeout=30) as client:

        def call(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()

        call("GET", "/health")
        for scenario, (verdict, code) in CASES.items():
            start = perf_counter()
            case = call("POST", f"/api/v1/scenarios/{scenario}/run")
            assert case["receipt"]["decision"] == verdict, case
            if code:
                assert code in {item["code"] for item in case["receipt"]["findings"]}
            assert case["graph"] == call("GET", f"/api/v1/decisions/{case['id']}/graph")
            assert all(item["excerpt"] for item in case["citations"])
            results.append(
                {
                    "scenario": scenario,
                    "verdict": verdict,
                    "finding": code,
                    "tokens": case["tokens"],
                    "ms": (perf_counter() - start) * 1000,
                }
            )
        if core_db:
            assert call("GET", "/api/v1/ledger/verify")["valid"]
            with closing(sqlite3.connect(core_db, timeout=5)) as connection:
                row = connection.execute(
                    "SELECT sequence,payload FROM events ORDER BY sequence LIMIT 1"
                ).fetchone()
                assert row is not None
                sequence, original = row
                with connection:
                    connection.execute(
                        "UPDATE events SET payload='{}' WHERE sequence=?", (sequence,)
                    )
                try:
                    proof = call("GET", "/api/v1/ledger/verify")
                    assert not proof["valid"], proof
                    results.append(
                        {"scenario": "audit_tampering", "valid": False, "error": proof["error"]}
                    )
                finally:
                    with connection:
                        connection.execute(
                            "UPDATE events SET payload=? WHERE sequence=?", (original, sequence)
                        )
            assert call("GET", "/api/v1/ledger/verify")["valid"]
        before = call("POST", "/api/v1/scenarios/clean/run")
        metric_before = call("GET", "/api/v1/metrics")["feedback"]["synthetic"]["outcomes"]
        event = call(
            "POST",
            f"/api/v1/decisions/{before['id']}/outcome",
            json={
                "observed_decision": "APPROVE",
                "reviewer": "Smoke test",
                "verification_reference": "synthetic-fixture/inspection",
                "verified": True,
            },
        )
        after = call("POST", "/api/v1/scenarios/clean/run")
        assert metrics_increased(metric_before, call("GET", "/api/v1/metrics"))
        assert (
            after["reliability"]["feedback_samples"]
            == before["reliability"]["feedback_samples"] + 1
        )
        assert after["reliability"]["score"] > before["reliability"]["score"]
        assert call("GET", "/api/v1/ledger/verify")["valid"]
        results.append(
            {
                "scenario": "outcome_feedback",
                "verdict": event["observed_decision"],
                "prior_score": before["reliability"]["score"],
                "updated_score": after["reliability"]["score"],
                "feedback_samples": after["reliability"]["feedback_samples"],
            }
        )
    return results


def metrics_increased(before, after):
    return after["feedback"]["synthetic"]["outcomes"] == before + 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--disposable-core-db", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.disposable_core_db and not args.disposable_core_db.is_file():
        parser.error("Disposable core DB must be an existing file")
    result = {"passed": run(args.url, args.disposable_core_db), "synthetic": True}
    report = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    print(report)
