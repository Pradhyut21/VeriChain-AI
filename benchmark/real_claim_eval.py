"""Measure claim verification on published AVeriTeC evidence excerpts."""

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

BENCHMARK = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCHMARK.parent / "services/intelligence"))

from verichain.local_verification import (  # noqa: E402
    CONFLICTING,
    INSUFFICIENT,
    LABELS,
    REFUTED,
    SUPPORTED,
    LocalNLI,
    classify_strongest_excerpt,
    classify_top_excerpt,
    classify_with_gate,
)

DATASET_REV = "7c62d1ec8df3fb560d6efe2b85fa191135636f81"
DATASET = f"https://raw.githubusercontent.com/MichSchli/AVeriTeC/{DATASET_REV}/data/dev.json"
DATASET_SHA256 = "499793726b4a5406780928a3d9dedc48d6dd53de778f22437d129cacdb08e300"
MODEL = "cross-encoder/nli-deberta-v3-xsmall"
MODEL_REV = "a150876415327c80daeff35ca6f68f5ed8cf5c24"
MODEL_SHA256 = {
    "config.json": "8d9f07bf7ba54a6fc3b1962483056f94c39dcf188db4cf61843e1c88f94b2342",
    "tokenizer.json": "5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964",
    "onnx/model_quint8_avx2.onnx": "21b14751a95520953bfcc607ceeb617de7cbeaeb6d60f4c8966716c743985337",
}
TOKEN = re.compile(r"\b[a-z0-9]+(?:[.,][0-9]+)*\b", re.ASCII)
ARCHIVE = re.compile(r"^https?://web\.archive\.org/web/[^/]+/(https?://.+)$", re.IGNORECASE)
MODEL_SYSTEMS = (
    ("top1_nli", "BM25 top passage + NLI"),
    ("strongest_nli", "Multi-passage strongest signal + NLI"),
    ("evidence_gate", "Multi-passage evidence gate"),
)


def fetch(url: str, output: Path) -> bytes:
    if not output.exists():
        request = urllib.request.Request(url, headers={"User-Agent": "VeriChain-Benchmark/1.0"})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
    return output.read_bytes()


def canonical_source(value: str) -> tuple[str, str]:
    value = value.strip()
    archive = ARCHIVE.match(value)
    parsed = urlsplit(archive.group(1) if archive else value)
    host = (parsed.hostname or "").casefold().removeprefix("www.")
    return host, f"{host}{parsed.path.rstrip('/')}"


def evidence_excerpts(item: dict) -> list[tuple[str, str]]:
    factcheck_host, _ = canonical_source(item["fact_checking_article"] or "")
    excerpts: list[tuple[str, str]] = []
    seen = set()
    for question in item["questions"]:
        for answer in question["answers"]:
            if answer["answer_type"] != "Extractive":
                continue
            host, source = canonical_source(answer["source_url"] or "")
            content = " ".join((answer["answer"] or "").split())
            same_publisher = host == factcheck_host or host.endswith(f".{factcheck_host}")
            if not host or (factcheck_host and same_publisher) or len(content) < 15:
                continue
            unique = (source, content.casefold())
            if unique not in seen:
                seen.add(unique)
                excerpts.append((source, content))
    return excerpts


def rank_bm25(claim: str, candidates: list[tuple[str, str]]) -> list[tuple[str, str]]:
    texts = [TOKEN.findall(text.casefold()) for _, text in candidates]
    query = set(TOKEN.findall(claim.casefold()))
    doc_counts = [Counter(text) for text in texts]
    average = statistics.mean(len(text) for text in texts) or 1
    frequency = {term: sum(term in doc for doc in doc_counts) for term in query}
    scores = []
    for position, count in enumerate(doc_counts):
        length_factor = 1.2 * (0.25 + 0.75 * len(texts[position]) / average)
        score = sum(
            math.log1p((len(texts) - frequency[term] + 0.5) / (frequency[term] + 0.5))
            * count[term]
            * 2.2
            / (count[term] + length_factor)
            for term in query
            if count[term]
        )
        scores.append((score, position))
    return [candidates[position] for _, position in sorted(scores, key=lambda x: (-x[0], x[1]))]


def wilson_95(successes: int, total: int) -> tuple[float, float] | None:
    if not total:
        return None
    z = 1.959963984540054
    proportion = successes / total
    denominator = 1 + z**2 / total
    centre = (proportion + z**2 / (2 * total)) / denominator
    half_width = z * math.sqrt(proportion * (1 - proportion) / total + z**2 / (4 * total**2))
    half_width /= denominator
    return max(0.0, centre - half_width), min(1.0, centre + half_width)


def compare_false_supports(rows: list[dict], baseline: str) -> dict:
    """Exact two-sided McNemar test on paired support decisions for non-supported claims."""
    gate_only = baseline_only = total = 0
    for item in rows:
        if item["gold"] == SUPPORTED:
            continue
        total += 1
        gate_supports = item["evidence_gate"] == SUPPORTED
        baseline_supports = item[baseline] == SUPPORTED
        gate_only += gate_supports and not baseline_supports
        baseline_only += baseline_supports and not gate_supports
    discordant = gate_only + baseline_only
    tail = sum(math.comb(discordant, i) for i in range(min(gate_only, baseline_only) + 1))
    return {
        "baseline_id": baseline,
        "non_supported_cases": total,
        "gate_only_false_supports": gate_only,
        "baseline_only_false_supports": baseline_only,
        "exact_mcnemar_p": min(1.0, 2 * tail / 2**discordant),
    }


def summarize(rows: list[dict], prediction_key: str) -> dict:
    matrix = {label: {pred: 0 for pred in LABELS} for label in LABELS}
    for item in rows:
        matrix[item["gold"]][item[prediction_key]] += 1
    per_label = {}
    for label in LABELS:
        true_positive = matrix[label][label]
        support = sum(matrix[label].values())
        predicted = sum(matrix[gold][label] for gold in LABELS)
        precision = true_positive / predicted if predicted else 0.0
        recall = true_positive / support if support else 0.0
        per_label[label] = {
            "precision": precision,
            "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "support": support,
        }
    positives = sum(matrix[SUPPORTED].values())
    negatives = len(rows) - positives
    false_supports = sum(matrix[label][SUPPORTED] for label in LABELS if label != SUPPORTED)
    true_supports = matrix[SUPPORTED][SUPPORTED]
    auto_supported = true_supports + false_supports
    insufficient = sum(matrix[label][INSUFFICIENT] for label in LABELS)
    return {
        "cases": len(rows),
        "correct": sum(matrix[label][label] for label in LABELS),
        "macro_f1": statistics.mean(item["f1"] for item in per_label.values()),
        "false_supports": false_supports,
        "non_supported_cases": negatives,
        "false_support_rate": false_supports / negatives if negatives else None,
        "false_support_wilson_95": wilson_95(false_supports, negatives),
        "true_supports": true_supports,
        "supported_cases": positives,
        "auto_supported": auto_supported,
        "review_cases": len(rows) - auto_supported,
        "insufficient_predictions": insufficient,
        "resolved_cases": len(rows) - insufficient,
        "support_recall": per_label[SUPPORTED]["recall"],
        "by_label": per_label,
        "confusion_matrix": matrix,
    }


def evaluate(data: list[dict], verifier: LocalNLI) -> tuple[list[dict], Counter]:
    rows = []
    excluded = Counter()
    for index, item in enumerate(data):
        excerpts = evidence_excerpts(item)
        gold = item["label"]
        if gold not in LABELS:
            raise ValueError(f"Unrecognized publisher label at {index}")
        if not excerpts:
            excluded[gold] += 1
            continue
        started = time.perf_counter()
        ranked = rank_bm25(item["claim"], excerpts)[:5]
        scores = verifier.score(item["claim"], ranked)
        rows.append(
            {
                "case_index": index,
                "gold": gold,
                "top1_nli": classify_top_excerpt(scores[0]),
                "strongest_nli": classify_strongest_excerpt(scores),
                "evidence_gate": classify_with_gate(scores),
                "excerpts": len(scores),
                "source_documents": len({score.source for score in scores}),
                "source_hosts": sorted({score.source.partition("/")[0] for score in scores}),
                "claim_type": item["claim_types"],
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
            }
        )
        if len(rows) % 50 == 0:
            print(f"Scored {len(rows)} eligible published claims", flush=True)
    return rows, excluded


def write_report(report: dict, output: Path) -> None:
    systems = report["systems"]
    gate = next(item for item in systems if item["id"] == "evidence_gate")
    majority = next(item for item in systems if item["id"] == "majority")
    strongest = next(item for item in systems if item["id"] == "strongest_nli")
    strongest_test = next(
        item
        for item in report["false_support_comparisons"]
        if item["baseline_id"] == "strongest_nli"
    )
    top_test = next(
        item for item in report["false_support_comparisons"] if item["baseline_id"] == "top1_nli"
    )
    mixed_total = gate["by_label"][CONFLICTING]["support"]
    mixed_correct = gate["confusion_matrix"][CONFLICTING][CONFLICTING]
    mixed_predictions = sum(row[CONFLICTING] for row in gate["confusion_matrix"].values())
    majority_correct = majority["correct"] / majority["cases"]
    header = (
        "# Real evidence evaluation\n\n"
        f"AVeriTeC development split. **{report['scored_rows']}/{report['dataset_rows']}** rows had "
        "eligible extractive evidence. The dataset authors supplied the labels. This evaluates "
        "claim verification using supplied excerpts. Open-web retrieval and real procurement "
        "approval remain unmeasured.\n\n"
        "## Operational decision gate\n\n"
        "A Supported prediction maps to automatic support. Every other prediction routes to "
        "review, including Refuted and mixed evidence. This is an evaluation mapping for claims.\n\n"
        "| System | Incorrect supports among non-supported claims | 95% Wilson interval | "
        "Correct supports among supported claims (recall) | Auto-support | Review |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: |\n"
    )
    operational_rows = []
    for item in systems:
        interval = item["false_support_wilson_95"]
        wilson = f"{interval[0]:.2%}–{interval[1]:.2%}" if interval else "Unavailable"
        false_rate = item["false_support_rate"]
        rate = f" ({false_rate:.2%})" if false_rate is not None else ""
        operational_rows.append(
            f"| {item['label']} | {item['false_supports']}/{item['non_supported_cases']}{rate} "
            f"| {wilson} | "
            f"{item['true_supports']}/{item['supported_cases']} "
            f"({item['support_recall']:.1%}) | {item['auto_supported']}/{item['cases']} | "
            f"{item['review_cases']}/{item['cases']} ({item['review_cases'] / item['cases']:.1%}) |"
        )
    comparison = (
        "\n\nNeither comparison established a difference in incorrect support on these rows. "
        f"The two-sided paired exact McNemar test gives p = {strongest_test['exact_mcnemar_p']:.2f} "
        f"against the strongest-signal baseline and p = {top_test['exact_mcnemar_p']:.2f} against "
        "the top-passage baseline. These exploratory tests use the paired non-supported cases. "
        "A low incorrect-support count accompanies low true-support recall and high reviewer workload.\n\n"
        "## Four-way verdict diagnostics\n\n"
        f"Always predicting the scored subset's most frequent label, **{report['majority_label']}**, "
        f"matched **{majority['correct']}/{majority['cases']} ({majority_correct:.1%})** and beat "
        f"all model-based systems on four-way accuracy. The strongest-signal baseline also "
        f"matched more verdicts than the gate ({strongest['correct']} versus {gate['correct']}). "
        "The majority baseline uses this sample's label distribution as a descriptive comparator. "
        "Here, a resolved verdict is any prediction other than Not Enough Evidence. It is broader "
        "than auto-support.\n\n"
        f"The gate recovered **{mixed_correct}/{mixed_total}** mixed-evidence labels and emitted "
        f"**{mixed_predictions}** conflict verdicts. This run provides no evidence of reliable "
        "mixed-evidence recognition.\n\n"
        "| System | Correct | Macro F1 | Resolved verdicts |\n"
        "| --- | ---: | ---: | ---: |\n"
    )
    diagnostic_rows = [
        f"| {item['label']} | {item['correct']}/{item['cases']} | {item['macro_f1']:.3f} | "
        f"{item['resolved_cases']}/{item['cases']} |"
        for item in systems
    ]
    panel = report["challenge_panel"]
    panel_mixed = [item for item in panel["rows"] if item.get("gold") == CONFLICTING]
    panel_refuted_abstentions = sum(
        item.get("gold") == REFUTED and item.get("evidence_gate") == INSUFFICIENT
        for item in panel["rows"]
    )
    panel_mixed_abstentions = sum(item.get("evidence_gate") == INSUFFICIENT for item in panel_mixed)
    panel_mixed_refuted = sum(item.get("evidence_gate") == REFUTED for item in panel_mixed)
    challenge = (
        f"\n\n## Curated real-case challenge panel\n\n"
        f"The hand-selected panel illustrates failure modes rather than estimating accuracy. "
        f"{panel['scored']} of {panel['requested']} selected cases were eligible for scoring. "
        f"The gate differed from the publisher on {panel['gate_mismatches']} of those scored cases. "
        f"For the {len(panel_mixed)} mixed-evidence cases, the gate returned Not Enough Evidence "
        f"{panel_mixed_abstentions} times and Refuted {panel_mixed_refuted} times. "
        f"It returned Not Enough Evidence on {panel_refuted_abstentions} publisher-labelled Refuted cases. "
        "The notes are author commentary. The publisher's verdict remains the scoring label even "
        "when abstaining seems defensible with the supplied excerpts.\n\n"
        "| AVeriTeC row | Author commentary | Publisher verdict | Gate verdict |\n"
        "| ---: | --- | --- | --- |\n"
    )
    challenges = [
        f"| {item['case_index']} | {item['challenge'].replace('|', '/')} | "
        f"{item.get('gold', '—')} | {item.get('evidence_gate', 'Ineligible')} |"
        for item in panel["rows"]
    ]
    limitations = "\n\n## Boundaries\n\n" + "\n".join(f"- {x}" for x in report["limitations"])
    (output / "REAL_EVIDENCE.md").write_text(
        header
        + "\n".join(operational_rows)
        + comparison
        + "\n".join(diagnostic_rows)
        + challenge
        + "\n".join(challenges)
        + limitations
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


def build_report(rows: list[dict], data: list[dict], excluded: Counter) -> dict:
    if not rows:
        raise ValueError("No AVeriTeC rows have eligible evidence")
    index = {row["case_index"]: row for row in rows}
    selections = json.loads((BENCHMARK / "real_cases.review.json").read_text(encoding="utf-8"))
    if len({item["case_index"] for item in selections}) != len(selections):
        raise ValueError("The curated real-case panel contains duplicates")
    panel = [
        entry | {"gold": data[entry["case_index"]]["label"]} | index.get(entry["case_index"], {})
        for entry in selections
    ]
    panel_scored = [item for item in panel if "evidence_gate" in item]
    counts = Counter(row["gold"] for row in rows)
    majority = max(LABELS, key=lambda label: counts[label])
    return {
        "status": "complete",
        "dataset": "AVeriTeC development split",
        "dataset_url": "https://fever.ai/dataset/averitec.html",
        "dataset_license": "CC BY-NC 4.0",
        "dataset_revision": DATASET_REV,
        "dataset_sha256": DATASET_SHA256,
        "dataset_rows": len(data),
        "scored_rows": len(rows),
        "excluded_by_gold": dict(excluded),
        "same_model": MODEL,
        "model_revision": MODEL_REV,
        "model_sha256": MODEL_SHA256,
        "gate_thresholds": {"support": 0.80, "refute": 0.70, "opposition_review": 0.55},
        "majority_label": majority,
        "false_support_comparisons": [
            compare_false_supports(rows, baseline) for baseline in ("top1_nli", "strongest_nli")
        ],
        "systems": [
            {"id": key, "label": label, **summarize(rows, key)} for key, label in MODEL_SYSTEMS
        ]
        + [
            {
                "id": "majority",
                "label": f"Majority class (always {majority})",
                **summarize([row | {"majority": majority} for row in rows], "majority"),
            },
        ],
        "gate_pipeline_p95_ms": sorted(row["elapsed_ms"] for row in rows)[
            math.ceil(0.95 * len(rows)) - 1
        ],
        "challenge_panel": {
            "requested": len(selections),
            "scored": len(panel_scored),
            "gate_mismatches": sum(row["gold"] != row["evidence_gate"] for row in panel_scored),
            "purpose": "Hand-selected failure-mode examples. Review notes are author commentary.",
            "rows": panel,
        },
        "limitations": [
            "Real published claims and independent labels. Only supplied extractive snippets are scored; this is not the official AVeriTeC end-to-end leaderboard task.",
            "Rows without an eligible excerpt are excluded. Abstractive summaries, boolean labels, questions, justifications and same-publisher fact-check sources are excluded from model input.",
            "The three NLI systems use the same CPU weights. The strongest-signal baseline scores the same top five excerpts as the gate. Neither NLI baseline can emit a mixed-evidence verdict.",
            "A single-passage contradiction can be irrelevant or narrowly scoped. A support prediction on a refuted, insufficient or mixed case is counted as incorrect support.",
            "This audit measures an optional evidence-gate implementation. Rust procurement decisions are evaluated separately with local regression fixtures.",
            "The scored rows are a filtered subset of a public development split. Their Wilson intervals are descriptive. Thresholds were unchanged in this reporting update.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=BENCHMARK / "results")
    parser.add_argument(
        "--model-path", type=Path, help="Optional path to a verified local model snapshot"
    )
    args = parser.parse_args()
    raw = fetch(DATASET, args.cache / "averitec-dev.json")
    if hashlib.sha256(raw).hexdigest() != DATASET_SHA256:
        raise ValueError("AVeriTeC dev checksum mismatch")
    data = json.loads(raw)
    model_path = args.model_path or args.cache / "model"
    for asset, expected in MODEL_SHA256.items():
        location = model_path / asset.rsplit("/", 1)[-1]
        obtained = fetch(f"https://huggingface.co/{MODEL}/resolve/{MODEL_REV}/{asset}", location)
        if hashlib.sha256(obtained).hexdigest() != expected:
            raise ValueError(f"Model checksum mismatch for {asset}")
    rows, excluded = evaluate(data, LocalNLI(model_path))
    report = build_report(rows, data, excluded)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "real-evidence-summary.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    with (args.output / "real-evidence-predictions.jsonl").open(
        "w", encoding="utf-8", newline="\n"
    ) as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    write_report(report, args.output)
    print(f"Evaluated {len(rows)}/{len(data)} originally published development rows.")
    for system in report["systems"]:
        print(system["label"], system["correct"], system["false_supports"], system["macro_f1"])


if __name__ == "__main__":
    main()
