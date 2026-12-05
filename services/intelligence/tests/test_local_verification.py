from verichain.local_verification import (
    CONFLICTING,
    INSUFFICIENT,
    REFUTED,
    SUPPORTED,
    EvidenceScore,
    classify_top_excerpt,
    classify_with_gate,
)


def test_abstention_and_conflicts_use_source_identity():
    supporting = EvidenceScore("a", 0.94, 0.02, 0.04)
    refuting = EvidenceScore("b", 0.03, 0.90, 0.07)
    assert classify_with_gate([supporting]) == SUPPORTED
    assert classify_with_gate([refuting]) == REFUTED
    assert classify_with_gate([supporting, refuting]) == CONFLICTING
    assert classify_with_gate([supporting, EvidenceScore("a", 0.03, 0.90, 0.07)]) == INSUFFICIENT
    assert classify_with_gate([supporting, EvidenceScore("b", 0.12, 0.64, 0.24)]) == INSUFFICIENT
    assert classify_with_gate([]) == INSUFFICIENT


def test_single_passage_baseline_forces_strongest_class():
    score = EvidenceScore("a", 0.44, 0.20, 0.36)
    assert classify_top_excerpt(score) == SUPPORTED
    assert classify_with_gate([score]) == INSUFFICIENT
