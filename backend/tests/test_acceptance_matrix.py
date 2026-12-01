from pathlib import Path


def test_acceptance_matrix_maps_security_and_workflow_criteria_to_tests():
    matrix = Path("docs/ACCEPTANCE_MATRIX.md").read_text(encoding="utf-8")

    for required in ("Makro/parola/bozuk CSV", "Ham PII egress", "Keyfi tool input", "Review ve checkpoint resume", "Confidence ve insufficient data", "Docker iç ağ"):
        assert required in matrix
