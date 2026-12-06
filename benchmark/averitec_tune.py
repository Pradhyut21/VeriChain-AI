"""Fit support calibration and choose operating thresholds using only AVeriTeC train."""

import argparse
import hashlib
import json
import math
import random
from collections import Counter
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path

import numpy as np
from averitec_score import SPLIT_SHA256, digest
from real_claim_eval import (
    CONFLICTING,
    SUPPORTED,
    classify_strongest_excerpt,
    classify_top_excerpt,
)

from verichain.calibrated_gate import (
    SUPPORT_FEATURES,
    GateParameters,
    conflicting_sources,
    support_features,
    support_probability,
)
from verichain.local_verification import EvidenceScore

CONFLICT_GRID = (0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85)
RISK_CAP = 0.01
CALIBRATION_RISK_CAP = 0.0075
SEED = 2605
METHODS = ("top1_nli", "strongest_nli", "calibrated_gate")


def load_scores(path: Path, split: str) -> tuple[dict, list[dict]]:
    with path.open(encoding="utf-8") as handle:
        metadata = json.loads(next(handle))
        if (
            metadata["split"] != split
            or metadata["split_sha256"] != SPLIT_SHA256[split]
        ):
            raise ValueError(f"Expected the pinned {split} score cache")
        rows = [json.loads(line) for line in handle]
    if len({row["case_index"] for row in rows}) != len(rows):
        raise ValueError("Repeated AVeriTeC case index")
    for row in rows:
        row["scores"] = [
            EvidenceScore(str(source), *values) for source, *values in row["scores"]
        ]
    return metadata, rows


def partitions(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    grouped = {}
    for row in rows:
        grouped.setdefault(row["gold"], []).append(row)
    randomizer = random.Random(SEED)
    fit, calibration = [], []
    for gold in sorted(grouped):
        items = sorted(grouped[gold], key=lambda row: row["case_index"])
        randomizer.shuffle(items)
        cutoff = len(items) // 3
        calibration.extend(items[:cutoff])
        fit.extend(items[cutoff:])
    return fit, calibration


def fit_support(rows: list[dict]) -> tuple[tuple[float, ...], float]:
    raw = np.asarray([support_features(row["scores"]) for row in rows])
    labels = np.asarray([row["gold"] == SUPPORTED for row in rows], dtype=float)
    centre = raw.mean(axis=0)
    scale = raw.std(axis=0)
    scale[scale == 0] = 1
    matrix = (raw - centre) / scale
    weights = np.zeros(raw.shape[1])
    intercept = 0.0
    for _ in range(400):
        logits = np.clip(matrix @ weights + intercept, -60.0, 60.0)
        residual = 1.0 / (1.0 + np.exp(-logits)) - labels
        weights -= 0.20 * (matrix.T @ residual / len(labels) + 0.03 * weights)
        intercept -= 0.20 * residual.mean()
    coefficients = weights / scale
    return tuple(float(weight) for weight in coefficients), float(
        intercept - coefficients @ centre
    )


def choose_conflict(rows: list[dict]) -> dict:
    total_positive = sum(row["gold"] == CONFLICTING for row in rows)
    candidates = []
    for entailment, contradiction in product(CONFLICT_GRID, repeat=2):
        predictions = [
            row
            for row in rows
            if conflicting_sources(row["scores"], entailment, contradiction) is not None
        ]
        true_positives = sum(row["gold"] == CONFLICTING for row in predictions)
        precision = true_positives / len(predictions) if predictions else 0.0
        recall = true_positives / total_positive if total_positive else 0.0
        f1 = (
            2 * true_positives / (len(predictions) + total_positive)
            if total_positive
            else 0.0
        )
        candidates.append(
            {
                "entails_min": entailment,
                "contradicts_min": contradiction,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "correct_conflicts": true_positives,
                "predicted_conflicts": len(predictions),
                "mixed_cases": total_positive,
            }
        )
    return max(
        candidates,
        key=lambda item: (
            item["f1"],
            item["precision"],
            item["contradicts_min"],
            item["entails_min"],
        ),
    )


def confidence_scores(
    scores: list[EvidenceScore], parameters: GateParameters
) -> dict[str, float | None]:
    top_supports = classify_top_excerpt(scores[0]) == SUPPORTED
    strongest_supports = classify_strongest_excerpt(scores) == SUPPORTED
    return {
        "top1_nli": scores[0].entails if top_supports else None,
        "strongest_nli": max(score.entails for score in scores)
        if strongest_supports
        else None,
        "calibrated_gate": support_probability(scores, parameters),
    }


def choose_support(scored: list[tuple[float | None, bool]]) -> dict:
    negatives = sum(not supported for _, supported in scored)
    proposed = sorted({score for score, _ in scored if score is not None}, reverse=True)
    best = {
        "threshold": math.nextafter(1.0, math.inf),
        "true_supports": 0,
        "false_supports": 0,
        "non_supported_cases": negatives,
        "cases": len(scored),
    }
    for threshold in proposed:
        selected = [
            gold for score, gold in scored if score is not None and score >= threshold
        ]
        true_supports = sum(selected)
        false_supports = len(selected) - true_supports
        if false_supports > negatives * CALIBRATION_RISK_CAP:
            break
        if (true_supports, -false_supports) > (
            best["true_supports"],
            -best["false_supports"],
        ):
            best.update(
                threshold=threshold,
                true_supports=true_supports,
                false_supports=false_supports,
            )
    return best


def fit_configuration(path: Path) -> dict:
    metadata, rows = load_scores(path, "train")
    fit, calibration = partitions(rows)
    weights, intercept = fit_support(fit)
    conflict = choose_conflict(calibration)
    parameters = GateParameters(
        conflict["entails_min"],
        conflict["contradicts_min"],
        1.0,
        weights,
        intercept,
    )
    candidates = {}
    for method in ("logistic", "raw_entailment"):
        candidate = replace(parameters, support_score_method=method)
        candidates[method] = choose_support(
            [
                (
                    support_probability(row["scores"], candidate),
                    row["gold"] == SUPPORTED,
                )
                for row in calibration
            ]
        )
    winner = max(
        candidates,
        key=lambda method: (
            candidates[method]["true_supports"],
            -candidates[method]["false_supports"],
        ),
    )
    parameters = replace(parameters, support_score_method=winner)
    scored = [
        (confidence_scores(row["scores"], parameters), row["gold"] == SUPPORTED)
        for row in calibration
    ]
    thresholds = {
        method: choose_support([(scores[method], gold) for scores, gold in scored])
        for method in METHODS
    }
    parameters = replace(
        parameters, support_threshold=thresholds["calibrated_gate"]["threshold"]
    )
    calibration_ids = ",".join(str(row["case_index"]) for row in calibration).encode()
    return {
        "model": metadata["model"],
        "training_dataset_sha256": metadata["split_sha256"],
        "training_score_sha256": digest(path.read_bytes()),
        "eligible_limit": metadata.get("eligible_limit"),
        "training_rows": len(rows),
        "fit_rows": len(fit),
        "calibration_rows": len(calibration),
        "calibration_split_sha256": hashlib.sha256(calibration_ids).hexdigest(),
        "calibration_labels": dict(Counter(row["gold"] for row in calibration)),
        "conflict_calibration": conflict,
        "support_score_calibration": candidates,
        "support_calibration": thresholds,
        "parameters": asdict(parameters),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-scores", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    models = [fit_configuration(path) for path in args.train_scores]
    chosen = min(models, key=lambda item: item["eligible_limit"] is not None)
    content = {
        "protocol": "averitec-train-calibrated-v1",
        "features": SUPPORT_FEATURES,
        "conflict_threshold_grid": CONFLICT_GRID,
        "reported_risk_cap": RISK_CAP,
        "calibration_risk_cap": CALIBRATION_RISK_CAP,
        "calibration_seed": SEED,
        "model_selection": (
            "Predeclare the full-training xsmall model for the same-model comparison. "
            "Use budgeted larger weights as a secondary comparison."
        ),
        "selected_model": chosen["model"]["name"],
        "models": models,
    }
    args.output.write_text(
        json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        f"Froze train-only operating points for {len(models)} model(s) in {args.output}"
    )


if __name__ == "__main__":
    main()
