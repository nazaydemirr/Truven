from app.analysis.verifier import verify
from app.analysis.evidence import build_evidence


def test_evidence_keeps_required_fields_and_stable_slices_within_budget():
    evidence = build_evidence({"sample_size": 20}, {"rows": 20}, ["No causal claim"], "trace://1", [{"id": "a"}, {"id": "b"}], 130)

    assert evidence["trace_ref"] == "trace://1"
    assert evidence["slices"] == [{"id": "a"}]


def test_evidence_returns_none_when_required_fields_exceed_budget():
    assert build_evidence({"sample_size": 20}, {"rows": 20}, ["x" * 100], "trace://1", [], 20) is None


def test_verifier_returns_repeatable_confidence_and_evidence_for_sufficient_input():
    result = verify({"sample_size": 200, "data_quality": 0.9, "coverage": 0.95, "effect": 0.7})

    assert result["status"] == "VERIFIED"
    assert result["confidence"] == 0.9
    assert result["class"] == "HIGH"
    assert result["evidence"]["trace"] == "backend-retained"


def test_verifier_hard_stops_without_confidence_when_sample_is_insufficient():
    result = verify({"sample_size": 9, "data_quality": 0.9, "coverage": 0.95, "effect": 0.7})

    assert result == {"status": "INSUFFICIENT_DATA", "reason": "Örneklem doğrulama için yeterli değil."}


def test_verifier_hard_stops_without_confidence_when_required_evidence_exceeds_budget():
    result = verify({"sample_size": 20, "data_quality": 0.9, "coverage": 0.9, "effect": 0.9}, max_evidence_bytes=1)

    assert result["status"] == "EVIDENCE_UNAVAILABLE"
    assert "confidence" not in result and "class" not in result
