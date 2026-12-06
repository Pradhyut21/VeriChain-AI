import json
from datetime import UTC, datetime
from itertools import combinations
from time import perf_counter

from .contracts import CoreRequest
from .documents import norm
from .providers import ProviderError
from .retrieval import retrieve

ATTRIBUTES = {
    "vendor": "vendor",
    "amount_minor": "amount",
    "currency": "currency",
    "policy_version": "policy version",
    "approval_granted": "approval status",
    "quantity": "quantity",
    "delivery_on": "delivery date",
}
ATTRIBUTION = {
    "INCOMPLETE_DOCUMENT": "extraction",
    "MISSING_EVIDENCE": "evidence quality",
    "MISSING_APPROVAL": "evidence quality",
    "OUTDATED_EVIDENCE": "evidence quality",
    "REFERENCE_MISMATCH": "retrieval",
    "OUTDATED_POLICY": "policy configuration",
    "POLICY_NOT_EFFECTIVE": "policy configuration",
    "VERIFIER_UNAVAILABLE": "verification",
    "VERIFIER_CONTRADICTION": "verification",
    "EVIDENCE_CONFLICT": "verification",
    "UNTRUSTED_INSTRUCTIONS": "evidence quality",
}


def contradictions(request, records):
    same_case = [
        row["evidence"] | row.get("attributes", {})
        for row in records
        if norm(row["evidence"]["reference"]) == norm(request.request_reference)
        or row["evidence"]["kind"] == "policy"
    ]
    items = [
        {"attribute": "amount within source", "left": row["id"], "right": row["id"], **conflict}
        for row in same_case
        if (conflict := row.get("amount_conflict"))
    ]
    for left, right in combinations(same_case, 2):
        for key, attribute in ATTRIBUTES.items():
            if key == "approval_granted" and left["approval_role"] != right["approval_role"]:
                continue
            if left.get(key) is not None and right.get(key) is not None and left[key] != right[key]:
                items.append(
                    {
                        "attribute": attribute,
                        "left": left["id"],
                        "right": right["id"],
                        "left_value": left[key],
                        "right_value": right[key],
                    }
                )
                if len(items) == 80:
                    return items
    return items


def trace_stage(name, start, summary, **extra):
    return {
        "stage": name,
        "duration_ms": round((perf_counter() - start) * 1000, 2),
        "summary": summary,
        **extra,
    }


async def prepare(request, docs, decision_id, client, provider, offload):
    start = perf_counter()
    records = [row for doc in docs for row in doc["records"]]
    trace = [
        trace_stage(
            "Extraction",
            start,
            f"Read {len(records)} previously extracted records.",
            documents=len(docs),
        )
    ]
    start = perf_counter()
    ranked, retrieval = await offload(retrieve, request, records)
    trace.append(
        trace_stage("Retrieval", start, f"Ranked {len(ranked)} records using {retrieval}.")
    )
    start = perf_counter()
    conflicts = contradictions(request, ranked)
    suspicious = [doc["id"] for doc in docs if doc["suspicious"]]
    unavailable = False
    tokens = {"input": 0, "output": 0}
    verifier = "deterministic demo"
    if provider:
        verifier = f"{provider.name}/{provider.model}"
        candidates = [r for r in ranked if r["evidence"]["document_id"] not in suspicious][:8]
        if len(candidates) >= 2:
            try:
                pairs, tokens = await provider.verify(client, candidates)
                conflicts.extend(pairs)
            except ProviderError:
                unavailable = True
                tokens = {"input": None, "output": None}
    trace.append(
        trace_stage(
            "Verification",
            start,
            f"Found {len(conflicts)} conflicts and {len(suspicious)} flagged sources.",
            verifier=verifier,
            tokens=tokens,
            unavailable=unavailable,
        )
    )
    core = CoreRequest(
        decision_id=decision_id,
        request_reference=request.request_reference,
        vendor=request.vendor,
        amount_minor=request.amount_minor,
        currency=request.currency,
        as_of=request.as_of or datetime.now(UTC).date(),
        synthetic=request.synthetic,
        evidence=[r["evidence"] for r in ranked],
        contradiction_ids=sorted({item[key] for item in conflicts for key in ("left", "right")}),
        suspicious_document_ids=suspicious,
        verifier_unavailable=unavailable,
    )
    return {
        "core": core.model_dump(mode="json"),
        "records": ranked,
        "conflicts": conflicts,
        "trace": trace,
        "tokens": tokens,
        "verifier": verifier,
        "retrieval": retrieval,
    }


def graph(prepared, receipt):
    core = prepared["core"]
    nodes = [
        {"id": "request", "kind": "claim", "label": core["request_reference"]},
        {"id": "policy", "kind": "policy", "label": receipt.policy_version},
        {"id": "decision", "kind": "decision", "label": receipt.decision},
    ]
    edges = [
        {"source": "request", "target": "decision", "label": "evaluated"},
        {"source": "policy", "target": "decision", "label": "enforced"},
    ]
    conflicting = set(core["contradiction_ids"])
    outdated = {
        id_ for f in receipt.findings if f.code.startswith("OUTDATED") for id_ in f.evidence_ids
    }
    conflicting.update(
        id_
        for f in receipt.findings
        if f.code in {"EVIDENCE_CONFLICT", "APPROVAL_DENIED"}
        for id_ in f.evidence_ids
    )
    unusable = {
        id_
        for f in receipt.findings
        if f.code in {"REFERENCE_MISMATCH", "INCOMPLETE_DOCUMENT"}
        for id_ in f.evidence_ids
    }
    for record in prepared["records"]:
        source, evidence = record["source"], record["evidence"]
        status = (
            "contradicting"
            if evidence["id"] in conflicting
            else "outdated"
            if evidence["id"] in outdated
            else "flagged"
            if evidence["document_id"] in core["suspicious_document_ids"]
            or evidence["id"] in unusable
            else "context"
            if evidence["kind"] == "note"
            else "supporting"
        )
        nodes.append(
            {
                "id": evidence["id"],
                "kind": "source",
                "label": source["filename"],
                "status": status,
                "source": source,
                "evidence": evidence,
            }
        )
        edges.append(
            {
                "source": evidence["id"],
                "target": "policy" if evidence["kind"] == "policy" else "request",
                "label": status,
            }
        )
    for index, conflict in enumerate(prepared["conflicts"]):
        id_ = f"conflict-{index}"
        nodes.append(
            {
                "id": id_,
                "kind": "contradiction",
                "label": conflict["attribute"],
                "status": "contradicting",
            }
        )
        edges.extend(
            {"source": conflict[key], "target": id_, "label": key} for key in ("left", "right")
        )
        edges.append({"source": id_, "target": "decision", "label": "requires review"})
    for index, finding in enumerate(receipt.findings):
        if finding.code.startswith("MISSING"):
            id_ = f"missing-{index}"
            nodes.append({"id": id_, "kind": "gap", "label": finding.message, "status": "missing"})
            edges.append({"source": id_, "target": "decision", "label": "missing"})
    return {"nodes": nodes, "edges": edges}


def reliability(receipt, prepared, observations):
    codes = {finding.code for finding in receipt.findings}
    penalties = [
        {"reason": reason, "weight": weight}
        for triggers, reason, weight in [
            (
                {
                    "MISSING_EVIDENCE",
                    "MISSING_APPROVAL",
                    "INCOMPLETE_DOCUMENT",
                    "REFERENCE_MISMATCH",
                },
                "Evidence completeness",
                0.19,
            ),
            ({"OUTDATED_EVIDENCE", "OUTDATED_POLICY"}, "Evidence recency", 0.12),
            ({"EVIDENCE_CONFLICT", "VERIFIER_CONTRADICTION"}, "Conflicts", 0.18),
            ({"UNTRUSTED_INSTRUCTIONS", "VERIFIER_UNAVAILABLE"}, "Verification quality", 0.15),
        ]
        if codes & triggers
    ]
    raw = round(max(0.1, 0.95 - sum(p["weight"] for p in penalties)), 3)
    cohort = [
        row
        for row in observations
        if bool(row[0]) == prepared["core"]["synthetic"]
        and row[1] == receipt.decision
        and row[3]
        and min(4, int(row[2] * 5)) == min(4, int(raw * 5))
    ]
    # Ten prior observations keep small feedback cohorts close to the evidence score.
    correct = sum(json.loads(row[3])["observed_decision"] == receipt.decision for row in cohort)
    return {
        "score": round((10 * raw + correct) / (10 + len(cohort)), 4),
        "raw": raw,
        "feedback_samples": len(cohort),
        "penalties": penalties,
        "meaning": "Estimated agreement with an independently reviewed decision",
    }


def evidence_conflict(entry):
    """Expose the recorded conflict state without re-evaluating a sealed receipt."""
    findings = [
        finding
        for finding in entry["receipt"]["findings"]
        if finding["code"] in {"EVIDENCE_CONFLICT", "VERIFIER_CONTRADICTION"}
    ]
    return {
        "state": "CONFLICTING" if findings else "NO_CONFLICT_RECORDED",
        "finding_codes": sorted({finding["code"] for finding in findings}),
        "evidence_ids": sorted({id_ for finding in findings for id_ in finding["evidence_ids"]}),
    }


def outcome_attribution(entry):
    """Explain the original verdict when a reviewed outcome disagrees with it."""
    outcome = entry["outcome"]
    receipt = entry["receipt"]
    if outcome is None or outcome["observed_decision"] == receipt["decision"]:
        return None

    return {
        "recorded_decision": receipt["decision"],
        "reviewed_decision": outcome["observed_decision"],
        # The core chooses the highest disposition among its recorded findings.
        "determining_findings": [
            finding
            for finding in receipt["findings"]
            if finding["disposition"] == receipt["decision"]
        ],
        "disagreement_cause": "undetermined",
    }


def result_for(prepared, receipt, observations, policy_start):
    core = prepared["core"]
    return {
        "id": core["decision_id"],
        "reference": core["request_reference"],
        "vendor": core["vendor"],
        "amount_minor": core["amount_minor"],
        "currency": core["currency"],
        "as_of": core["as_of"],
        "synthetic": core["synthetic"],
        "created_at": datetime.now(UTC).isoformat(),
        "receipt": receipt.model_dump(),
        "reliability": reliability(receipt, prepared, observations),
        "graph": graph(prepared, receipt),
        "contradictions": prepared["conflicts"],
        "citations": [r["source"] for r in prepared["records"]],
        "trace": [
            *prepared["trace"],
            trace_stage(
                "Policy evaluation",
                policy_start,
                f"Rust evaluated {receipt.policy_version} and sealed event #{receipt.ledger_sequence}.",
            ),
        ],
        "attribution": sorted(
            {ATTRIBUTION[f.code] for f in receipt.findings if f.code in ATTRIBUTION}
        ),
        "tokens": prepared["tokens"],
        "mode": prepared["verifier"],
        "retrieval": prepared["retrieval"],
    }
