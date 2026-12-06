"""A train-calibrated text gate with explicit cross-source conflict review."""

import math
from dataclasses import dataclass
from statistics import mean

from .local_verification import (
    CONFLICTING,
    INSUFFICIENT,
    REFUTED,
    SUPPORTED,
    EvidenceScore,
)

SUPPORT_FEATURES = (
    "max_entailment",
    "second_entailment",
    "max_contradiction",
    "mean_neutral",
    "top_passage_entailment",
    "top_passage_contradiction",
    "max_entailment_margin",
    "entailment_minus_other_opposition",
    "source_count",
)


def support_features(scores: list[EvidenceScore]) -> tuple[float, ...]:
    entailments = sorted((score.entails for score in scores), reverse=True)
    best = max(scores, key=lambda score: score.entails)
    opposing = max(
        (score.contradicts for score in scores if score is not best),
        default=0.0,
    )
    return (
        entailments[0],
        entailments[1] if len(entailments) > 1 else 0.0,
        max(score.contradicts for score in scores),
        mean(score.neutral for score in scores),
        scores[0].entails,
        scores[0].contradicts,
        max(score.entails - max(score.neutral, score.contradicts) for score in scores),
        best.entails - opposing,
        float(len({score.source for score in scores})),
    )


def conflicting_sources(
    scores: list[EvidenceScore], entails_min: float, contradicts_min: float
) -> tuple[str, str] | None:
    pairs = (
        (supporting, opposing)
        for supporting in scores
        for opposing in scores
        if supporting.source != opposing.source
        and supporting.entails >= entails_min
        and opposing.contradicts >= contradicts_min
    )
    best = max(
        pairs,
        key=lambda pair: (min(pair[0].entails, pair[1].contradicts), pair[0].entails),
        default=None,
    )
    return (best[0].source, best[1].source) if best is not None else None


@dataclass(frozen=True)
class GateParameters:
    entails_min: float
    contradicts_min: float
    support_threshold: float
    support_weights: tuple[float, ...]
    support_intercept: float
    support_score_method: str = "logistic"


def support_probability(scores: list[EvidenceScore], parameters: GateParameters) -> float | None:
    if not scores or not any(score.entails > score.contradicts for score in scores):
        return None
    if conflicting_sources(scores, parameters.entails_min, parameters.contradicts_min):
        return None
    if parameters.support_score_method == "raw_entailment":
        return max(score.entails for score in scores)
    if parameters.support_score_method != "logistic":
        raise ValueError("Unknown calibrated support score")
    logit = parameters.support_intercept + sum(
        value * weight
        for value, weight in zip(support_features(scores), parameters.support_weights, strict=True)
    )
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, logit))))


def classify_calibrated(scores: list[EvidenceScore], parameters: GateParameters) -> str:
    if conflicting_sources(scores, parameters.entails_min, parameters.contradicts_min):
        return CONFLICTING
    probability = support_probability(scores, parameters)
    if probability is not None and probability >= parameters.support_threshold:
        return SUPPORTED
    if any(score.contradicts >= 0.70 for score in scores) and all(
        score.entails < 0.55 for score in scores
    ):
        return REFUTED
    return INSUFFICIENT
