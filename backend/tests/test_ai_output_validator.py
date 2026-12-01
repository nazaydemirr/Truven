import pytest

from app.ai.evidence import build_ai_evidence
from app.ai.validator import AIOutputValidationError, validate_ai_explanation
from tests.test_ai_evidence import verified_insight


def test_ai_explanation_rejects_number_that_is_not_in_evidence():
    package = build_ai_evidence(verified_insight())

    with pytest.raises(AIOutputValidationError, match="kanıt dışı sayı"):
        validate_ai_explanation(
            {"summary": "60 kayıt üzerinde ilişki görülüyor.", "limitations": ["Fiyat verisi yok."], "next_check": "Fiyat verisini ekleyin."},
            package,
        )


def test_ai_explanation_accepts_structured_noncausal_response_with_limitations():
    package = build_ai_evidence(verified_insight())

    explanation = validate_ai_explanation(
        {
            "summary": "10 kayıt üzerinde ortalama 55 ile ilişkili görünüyor.",
            "limitations": ["Fiyat verisi yok."],
            "next_check": "Fiyat verisini ekleyerek sonucu yeniden kontrol edin.",
        },
        package,
    )

    assert explanation.summary == "10 kayıt üzerinde ortalama 55 ile ilişkili görünüyor."
    assert explanation.limitations == ("Fiyat verisi yok.",)


def test_ai_explanation_rejects_mixed_script_output_that_would_confuse_turkish_users():
    package = build_ai_evidence(verified_insight())

    with pytest.raises(AIOutputValidationError, match="uygun olmayan karakter"):
        validate_ai_explanation(
            {"summary": "10 kayıt üzerinde ilişki görünüyor.", "limitations": ["Fiyat verisi yok."], "next_check": "Sonucu リスク olmadan yeniden kontrol edin."},
            package,
        )
