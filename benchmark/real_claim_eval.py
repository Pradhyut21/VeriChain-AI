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
    INSUFFICIENT,
    LABELS,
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
    negatives = len(rows) - sum(matrix[SUPPORTED].values())
    false_supports = sum(matrix[label][SUPPORTED] for label in LABELS if label != SUPPORTED)
    insufficient = sum(matrix[label][INSUFFICIENT] for label in LABELS)
    return {
        "cases": len(rows),
        "correct": sum(matrix[label][label] for label in LABELS),
        "macro_f1": statistics.mean(item["f1"] for item in per_label.values()),
        "false_supports": false_supports,
        "non_supported_cases": negatives,
        "false_support_rate": false_supports / negatives if negatives else None,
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
    header = (
        "# Real evidence evaluation\n\n"
        f"AVeriTeC development split. **{report['scored_rows']}/{report['dataset_rows']}** rows had "
        "eligible extractive evidence. Dataset authors supplied the verdict labels. This run estimates "
        "verification performance given candidate extracts. It does not measure open-web retrieval "
        "or real procurement approval accuracy.\n\n"
        "| System | Correct | Macro F1 | Incorrect support | Resolved | Support recall |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: |\n"
    )
    rows = []
    for item in report["systems"]:
        rows.append(
            f"| {item['label']} | {item['correct']}/{item['cases']} | {item['macro_f1']:.3f} | "
            f"{item['false_supports']}/{item['non_supported_cases']} | "
            f"{item['resolved_cases']}/{item['cases']} | {item['support_recall']:.1%} |"
        )
    panel = report["challenge_panel"]
    challenge = (
        f"\n\n## Curated real-case challenge panel\n\n"
        f"{panel['scored']}/{panel['requested']} eligible cases were scored. "
        f"The gate differed from the publisher on {panel['gate_mismatches']} of those cases.\n\n"
        "| AVeriTeC row | Review focus | Publisher verdict | Gate verdict |\n"
        "| ---: | --- | --- | --- |\n"
    )
    challenges = [
        f"| {item['case_index']} | {item['challenge'].replace('|', '/')} | "
        f"{item.get('gold', '—')} | {item.get('evidence_gate', 'Ineligible')} |"
        for item in panel["rows"]
    ]
    limitations = "\n\n## Boundaries\n\n" + "\n".join(f"- {x}" for x in report["limitations"])
    (output / "REAL_EVIDENCE.md").write_text(
        header + "\n".join(rows) + challenge + "\n".join(challenges) + limitations + "\n",
        encoding="utf-8",
        newline="\n",
    )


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
    checksums = {}
    for asset, expected in MODEL_SHA256.items():
        location = model_path / asset.rsplit("/", 1)[-1]
        obtained = fetch(f"https://huggingface.co/{MODEL}/resolve/{MODEL_REV}/{asset}", location)
        checksums[asset] = hashlib.sha256(obtained).hexdigest()
        if checksums[asset] != expected:
            raise ValueError(f"Model checksum mismatch for {asset}")
    rows, excluded = evaluate(data, LocalNLI(model_path))
    index = {row["case_index"]: row for row in rows}
    selections = json.loads((BENCHMARK / "real_cases.review.json").read_text(encoding="utf-8"))
    panel = [entry | index.get(entry["case_index"], {}) for entry in selections]
    panel_scored = [item for item in panel if "gold" in item]
    if len({item["case_index"] for item in selections}) != len(selections):
        raise ValueError("The curated real-case panel contains duplicates")
    report = {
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
        "model_sha256": checksums,
        "gate_thresholds": {"support": 0.80, "refute": 0.70, "opposition_review": 0.55},
        "systems": [
            {"id": "top1_nli", "label": "BM25 top passage + NLI", **summarize(rows, "top1_nli")},
            {
                "id": "strongest_nli",
                "label": "Multi-passage strongest signal + NLI",
                **summarize(rows, "strongest_nli"),
            },
            {
                "id": "evidence_gate",
                "label": "Multi-passage evidence gate",
                **summarize(rows, "evidence_gate"),
            },
        ],
        "gate_pipeline_p95_ms": sorted(row["elapsed_ms"] for row in rows)[
            math.ceil(0.95 * len(rows)) - 1
        ],
        "challenge_panel": {
            "requested": len(selections),
            "scored": len(panel_scored),
            "gate_mismatches": sum(row["gold"] != row["evidence_gate"] for row in panel_scored),
            "rows": panel,
        },
        "limitations": [
            "Real published claims and independent labels. Only supplied extractive snippets are scored; this is not the official AVeriTeC end-to-end leaderboard task.",
            "Rows without an eligible excerpt are excluded. Abstractive summaries, boolean labels, questions, justifications and same-publisher fact-check sources are excluded from model input.",
            "All systems use the same CPU NLI weights. The strongest-signal baseline scores the same top five excerpts as the gate. Both baselines have three outputs and cannot explicitly call mixed evidence.",
            "A single-passage contradiction can be irrelevant or narrowly scoped. A support prediction on a refuted, insufficient or mixed case is counted as incorrect support.",
            "This audit measures an optional evidence-gate implementation. Rust procurement decisions are evaluated separately with local regression fixtures.",
        ],
    }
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
