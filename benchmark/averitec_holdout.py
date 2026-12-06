"""Report frozen AVeriTeC operating points on the original development rows."""

import argparse
import json
import math
import statistics
from pathlib import Path

from averitec_score import digest
from averitec_tune import METHODS, confidence_scores, load_scores
from real_claim_eval import (
    BENCHMARK,
    CONFLICTING,
    INSUFFICIENT,
    SUPPORTED,
    classify_strongest_excerpt,
    classify_top_excerpt,
    classify_with_gate,
    summarize,
)
from risk_coverage import sweep_support, write_risk_coverage_svg

from verichain.calibrated_gate import (
    GateParameters,
    classify_calibrated,
    conflicting_sources,
)

METHOD_LABELS = {
    "top1_nli": "BM25 top passage + NLI",
    "strongest_nli": "Multi-passage strongest signal + NLI",
    "calibrated_gate": "Calibrated evidence gate",
    "legacy_gate": "Original fixed-threshold gate",
}


def baseline_label(label: str, score: float | None, threshold: float) -> str:
    if label == SUPPORTED and (score is None or score < threshold):
        return INSUFFICIENT
    return label


def report_model(metadata: dict, rows: list[dict], settings: dict) -> tuple[dict, list[dict]]:
    parameters = GateParameters(**settings["parameters"])
    thresholds = {
        method: settings["support_calibration"][method]["threshold"] for method in METHODS
    }
    evaluated = []
    for row in rows:
        scores = row["scores"]
        confidence = confidence_scores(scores, parameters)
        conflict = conflicting_sources(scores, parameters.entails_min, parameters.contradicts_min)
        calibrated = classify_calibrated(scores, parameters)
        evaluated.append(
            {
                "case_index": row["case_index"],
                "gold": row["gold"],
                "top1_nli": baseline_label(
                    classify_top_excerpt(scores[0]),
                    confidence["top1_nli"],
                    thresholds["top1_nli"],
                ),
                "strongest_nli": baseline_label(
                    classify_strongest_excerpt(scores),
                    confidence["strongest_nli"],
                    thresholds["strongest_nli"],
                ),
                "calibrated_gate": calibrated,
                "calibrated_route": "AUTO_SUPPORT" if calibrated == SUPPORTED else "REVIEW",
                "legacy_gate": classify_with_gate(scores),
                "support_scores": confidence,
                "conflict_source_ids": conflict,
                "elapsed_ms": row["elapsed_ms"],
            }
        )
    systems = {method: summarize(evaluated, method) for method in (*METHODS, "legacy_gate")}
    curves = {
        method: sweep_support(
            [row["support_scores"][method] for row in evaluated],
            [row["gold"] == SUPPORTED for row in evaluated],
            operating_threshold=thresholds[method],
        )
        for method in METHODS
    }
    times = sorted(row["elapsed_ms"] for row in evaluated)
    return {
        "model": metadata["model"],
        "thresholds": thresholds,
        "conflict_thresholds": {
            "entailment": parameters.entails_min,
            "contradiction": parameters.contradicts_min,
        },
        "systems": systems,
        "median_ms": statistics.median(times),
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
        "risk_coverage": curves,
    }, evaluated


def pct(numerator: int, denominator: int) -> str:
    return f"{100 * numerator / denominator:.1f}%" if denominator else "—"


def markdown(result: dict) -> str:
    selected = next(
        model for model in result["models"] if model["model"]["name"] == result["selected_model"]
    )
    cap = result["risk_cap"]
    gate = selected["systems"]["calibrated_gate"]
    original = selected["systems"]["legacy_gate"]
    lines = [
        "# AVeriTeC risk and coverage",
        "",
        "The thresholds were frozen on the pinned AVeriTeC training split. "
        "Evaluation uses the same 310 development claims with supplied, eligible extractive evidence "
        "as the original report. No development labels were used to choose an operating point.",
        "",
        f"The predeclared primary model is **{result['selected_model']}**. The support threshold for each "
        "method targets at most 0.75% empirical incorrect support on an internal train calibration "
        "partition. The development reference target is 1%.",
        "",
        f"The calibrated primary gate supported {gate['true_supports']} publisher-supported claims, "
        f"compared with {original['true_supports']} for the original gate. Their incorrect-support "
        f"counts were {gate['false_supports']} and {original['false_supports']}, respectively.",
        "",
        "## Frozen development operating points",
        "",
        "| Model and method | Auto-support coverage | Incorrect supports | Correct supports | "
        "Review | Mixed cases detected | Mixed precision | 4-way accuracy | Macro F1 | p95 CPU ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for model in result["models"]:
        model_name = model["model"]["name"].split("/")[-1].removeprefix("nli-")
        for method, metrics in model["systems"].items():
            mixed = metrics["by_label"][CONFLICTING]
            mixed_hits = metrics["confusion_matrix"][CONFLICTING][CONFLICTING]
            mixed_predictions = sum(
                row[CONFLICTING] for row in metrics["confusion_matrix"].values()
            )
            lower, upper = metrics["false_support_wilson_95"]
            lines.append(
                f"| {model_name} · {METHOD_LABELS[method]} | "
                f"{metrics['auto_supported']}/{metrics['cases']} "
                f"({pct(metrics['auto_supported'], metrics['cases'])}) | "
                f"{metrics['false_supports']}/{metrics['non_supported_cases']} "
                f"({pct(metrics['false_supports'], metrics['non_supported_cases'])}, "
                f"95% Wilson {lower:.2%}–{upper:.2%}) | "
                f"{metrics['true_supports']}/{metrics['supported_cases']} | "
                f"{metrics['review_cases']}/{metrics['cases']} | "
                f"{mixed_hits}/{mixed['support']} | "
                f"{mixed_hits}/{mixed_predictions} | "
                f"{pct(metrics['correct'], metrics['cases'])} | "
                f"{metrics['macro_f1']:.3f} | {model['p95_ms']:.1f} |"
            )
    supported = selected["systems"]["calibrated_gate"]["supported_cases"]
    negative = result["scored_rows"] - supported
    maximum = supported + math.floor(negative * cap)
    lines.extend(
        [
            "",
            "The latency column measures shared CPU passage ranking and inference for up to five "
            "excerpts per claim, including for the top-passage baseline. It excludes model loading "
            "and network retrieval. Identical values across methods indicate reuse of that score cache. "
            "The CPU scores came from local development runs with varying background load.",
            "",
            "## Reading the curve",
            "",
            "- The x-axis is automatic support among all scored cases. Refuted, insufficient and "
            "conflicting decisions route to review for the operational metric.",
            "- The y-axis is incorrect support among all publisher non-supported cases. The plotted "
            "sweeps are descriptive. Markers show train-frozen operating points.",
            f"- At a 1% cap, even a perfect support ranking on this mixture could auto-support at "
            f"most {maximum}/{result['scored_rows']} ({pct(maximum, result['scored_rows'])}). "
            f"The minimum possible review rate is "
            f"{pct(result['scored_rows'] - maximum, result['scored_rows'])}.",
            "",
            "![Risk–coverage curve for the primary model](averitec-risk-coverage.svg)",
            "",
            "Mixed-evidence detection requires entailment and contradiction scores above the "
            "frozen thresholds from different source documents. Mixed recall and precision measure "
            "this detector against the publisher label, which also includes cherry-picking.",
            "",
            "This diagnostic uses supplied excerpts. The development split is public. The "
            "intervals describe these cases and do not guarantee operation below the risk target.",
            "",
            "[Original evaluation](REAL_EVIDENCE.md) · [Frozen settings](averitec-frozen.json) · "
            "[Per-case verdicts](averitec-heldout-predictions.jsonl) · "
            "[Machine-readable results](averitec-heldout-summary.json) · "
            "[Dataset](https://fever.ai/dataset/averitec.html) · "
            "[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--dev-scores", type=Path, required=True, action="append")
    parser.add_argument("--output", type=Path, default=BENCHMARK / "results")
    args = parser.parse_args()
    frozen_raw = args.frozen.read_bytes()
    frozen = json.loads(frozen_raw)
    if frozen["protocol"] != "averitec-train-calibrated-v1":
        raise ValueError("Unrecognized frozen configuration")
    settings = {model["model"]["name"]: model for model in frozen["models"]}
    original = {
        int(json.loads(line)["case_index"])
        for line in (BENCHMARK / "results/real-evidence-predictions.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    }
    models, predictions = [], []
    for path in args.dev_scores:
        metadata, rows = load_scores(path, "dev")
        name = metadata["model"]["name"]
        if metadata["model"] != settings[name]["model"]:
            raise ValueError(
                f"Model revision or checksum differs from the frozen configuration: {name}"
            )
        if {row["case_index"] for row in rows} != original:
            raise ValueError(f"{name} did not score the original eligible development rows")
        model, evaluated = report_model(metadata, rows, settings.pop(name))
        models.append(model)
        predictions.extend({"model": name, **row} for row in evaluated)
    if settings:
        raise ValueError(f"Missing dev scores for frozen models: {', '.join(settings)}")
    result = {
        "dataset": "AVeriTeC development split",
        "scored_rows": len(original),
        "frozen_sha256": digest(frozen_raw),
        "selected_model": frozen["selected_model"],
        "risk_cap": frozen["reported_risk_cap"],
        "models": models,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for name, contents in (
        ("averitec-heldout-summary.json", json.dumps(result, indent=2) + "\n"),
        (
            "averitec-heldout-predictions.jsonl",
            "".join(json.dumps(row) + "\n" for row in predictions),
        ),
        ("AVERITEC_RISK_COVERAGE.md", markdown(result)),
    ):
        (args.output / name).write_text(contents, encoding="utf-8", newline="\n")
    selected = next(model for model in models if model["model"]["name"] == frozen["selected_model"])
    write_risk_coverage_svg(
        {METHOD_LABELS[key]: points for key, points in selected["risk_coverage"].items()},
        args.output / "averitec-risk-coverage.svg",
        title="AVeriTeC development risk and coverage",
        max_wrong_support_rate=result["risk_cap"],
    )
    print(markdown(result))


if __name__ == "__main__":
    main()
