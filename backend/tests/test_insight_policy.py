import pytest

from app.ai.validator import validate_insight


def test_evidence_backed_insight_with_scope_and_limitations_is_accepted():
    evidence = {"numbers": ["42", "6 hafta"], "pii": False}
    text = "42 kayıt, 6 hafta kapsamındaki veride ilişki gösteriyor. Sınırlılık: başka faktörler incelenmedi."

    assert validate_insight(text, evidence) == text


def test_policy_rejects_invented_numbers_causal_claims_and_pii():
    with pytest.raises(ValueError):
        validate_insight("99 kayıt satış artışına neden oldu.", {"numbers": ["42"], "pii": False})
    with pytest.raises(ValueError):
        validate_insight("42 kayıt için e-posta test@example.com görünüyor.", {"numbers": ["42"], "pii": False})
