"""Evaluate the hand-authored synthetic procurement stress cases against the demo API."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx

HERE = Path(__file__).resolve().parent
ISSUED_ON = "2026-11-30"
AS_OF = "2026-12-01"
VENDOR = "Atlas Supply"
VERDICTS = {"APPROVE", "REVIEW", "BLOCK"}


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def submit(client, case, reference):
    """Submit the handwritten quotation with a complete standard supporting packet."""
    currency = case.get("currency", "USD")
    amount = case.get("amount_minor", 1245000)
    request = {
        "request_reference": reference,
        "vendor": VENDOR,
        "currency": currency,
        "amount_minor": amount,
        "synthetic": True,
        "as_of": AS_OF,
    }
    common = {"reference": reference, "issued_on": ISSUED_ON}
    commercial = common | {
        "vendor": VENDOR,
        "currency": currency,
        "amount_minor": amount,
    }
    structured = {
        "order": commercial | {"kind": "purchase_order"},
        "invoice": commercial | {"kind": "invoice"},
        "approval": common | {"kind": "approval", "role": "finance", "status": "approved"},
        "policy": {
            "kind": "policy",
            "issued_on": ISSUED_ON,
            "version": "procurement/1.0.0",
        },
    }
    uploads = [(f"{name}.json", json.dumps(data)) for name, data in structured.items()]
    uploads.append(("quotation.txt", case["quote"].replace("@REF@", reference)))

    start = perf_counter()
    document_ids = []
    for filename, content in uploads:
        response = client.post("/api/v1/documents", files={"file": (filename, content)})
        response.raise_for_status()
        document_ids.append(response.json()["id"])
    response = client.post("/api/v1/decisions", json=request | {"document_ids": document_ids})
    response.raise_for_status()
    result = response.json()
    receipt = result["receipt"]
    return {
        "observed": receipt["decision"],
        "finding_codes": sorted({item["code"] for item in receipt["findings"]}),
        "ms": round((perf_counter() - start) * 1000, 2),
    }


def evaluate(url):
    cases = load("procurement_stress_cases.json")
    labels = load("procurement_stress_labels.json")
    case_ids = {case["id"] for case in cases}
    if (
        len(case_ids) != len(cases)
        or case_ids != labels.keys()
        or any(verdict not in VERDICTS for verdict, _ in labels.values())
    ):
        raise ValueError("Each stress case requires a unique ID and a valid annotation")
    run_id = uuid4().hex[:12]
    rows = []
    with httpx.Client(base_url=url, timeout=30, trust_env=False) as client:
        client.get("/health").raise_for_status()
        for case in cases:
            identifier = case["id"]
            row = {"id": identifier}
            try:
                row.update(submit(client, case, f"proc-stress-{run_id}-{identifier}"))
            except httpx.HTTPStatusError as exc:
                row.update(observed="HTTP_ERROR", status=exc.response.status_code)
            expected, rationale = labels[identifier]
            rows.append(row | {"expected": expected, "annotation": rationale})

    confusion = defaultdict(Counter)
    for row in rows:
        confusion[row["expected"]][row["observed"]] += 1
    non_approval = [row for row in rows if row["expected"] != "APPROVE"]
    return {
        "synthetic": True,
        "cases": len(rows),
        "exact_verdicts": sum(row["expected"] == row["observed"] for row in rows),
        "non_approval_cases": len(non_approval),
        "unsafe_approvals": sum(row["observed"] == "APPROVE" for row in non_approval),
        "http_errors": sum(row["observed"] == "HTTP_ERROR" for row in rows),
        "confusion": dict(confusion),
        "predictions": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.url)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {key: value for key, value in result.items() if key != "predictions"},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
