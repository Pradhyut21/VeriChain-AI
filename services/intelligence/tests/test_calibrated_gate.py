from verichain.calibrated_gate import (
    SUPPORT_FEATURES,
    GateParameters,
    classify_calibrated,
    conflicting_sources,
    support_probability,
)
from verichain.local_verification import CONFLICTING, INSUFFICIENT, SUPPORTED, EvidenceScore


def test_calibrated_conflict_takes_priority_over_high_support():
    parameters = GateParameters(0.35, 0.35, 0.8, (0.0,) * len(SUPPORT_FEATURES), 4.0)
    support = EvidenceScore("source-a", 0.52, 0.06, 0.42)
    opposition = EvidenceScore("source-b", 0.13, 0.48, 0.39)
    assert classify_calibrated([support], parameters) == SUPPORTED
    assert conflicting_sources([support, opposition], 0.35, 0.35) == ("source-a", "source-b")
    assert classify_calibrated([support, opposition], parameters) == CONFLICTING
    assert support_probability([support, opposition], parameters) is None


def test_calibrated_gate_keeps_source_identity_and_abstains_without_support():
    parameters = GateParameters(0.35, 0.35, 0.8, (0.0,) * len(SUPPORT_FEATURES), 0.0)
    rows = [
        EvidenceScore("same", 0.56, 0.03, 0.41),
        EvidenceScore("same", 0.05, 0.48, 0.47),
    ]
    assert conflicting_sources(rows, 0.35, 0.35) is None
    assert classify_calibrated(rows, parameters) == INSUFFICIENT
    assert classify_calibrated([], parameters) == INSUFFICIENT
