from dataclasses import replace

from app.ai.contracts import LLMCompletionResponse
from app.ai.evidence import build_ai_evidence
from app.models.ai_explanations import AIExplanationRepository
from app.services.ai_explanations import InsightExplanationService, _safe_evidence_fallback
from tests.test_ai_evidence import verified_insight


class FakeProvider:
    def complete(self, request):
        return LLMCompletionResponse(
            '{"summary":"10 kayıt üzerinde ortalama 55 ile ilişkili görünüyor.","limitations":["Fiyat verisi yok."],"next_check":"Fiyat verisini ekleyerek sonucu yeniden kontrol edin."}'
        )


class TurkishDecimalProvider:
    def complete(self, request):
        return LLMCompletionResponse(
            '{"summary":"10 kayıt üzerinde ortalama 55,0 ile ilişkili görünüyor.","limitations":["Fiyat verisi yok."],"next_check":"Fiyat verisini ekleyerek sonucu yeniden kontrol edin."}'
        )


class SingleLimitationProvider:
    def complete(self, request):
        return LLMCompletionResponse(
            '{"summary":"10 kayıt üzerinde ortalama 55 ile ilişkili görünüyor.","limitations":"Fiyat verisi yok.","next_check":"Fiyat verisini ekleyerek sonucu yeniden kontrol edin."}'
        )


class InvalidProvider:
    def complete(self, request):
        return LLMCompletionResponse('{"summary":"Eksik şemalı yanıt"}')


def test_service_persists_completed_explanation_from_safe_evidence():
    insight = verified_insight()
    repository = AIExplanationRepository()
    service = InsightExplanationService(repository, FakeProvider(), "nvidia", "meta/llama-3.1-8b-instruct")

    record = service.explain(insight)

    assert record.state == "completed"
    assert record.content["summary"] == "10 kayıt üzerinde ortalama 55 ile ilişkili görünüyor."
    assert record.content["limitations"] == ["Fiyat verisi yok."]
    assert record.content["next_check"] == "Fiyat verisini ekleyerek sonucu yeniden kontrol edin."
    assert record.content["evidence"] == record.content["summary"]
    assert "kaynaklandığını" in record.content["action_reason"]
    assert record.evidence_hash == build_ai_evidence(insight).evidence_hash


def test_service_accepts_turkish_decimal_format_for_verified_numbers():
    repository = AIExplanationRepository()
    service = InsightExplanationService(repository, TurkishDecimalProvider(), "nvidia", "test-model")

    record = service.explain(verified_insight())

    assert record.state == "completed"


def test_service_normalizes_a_single_string_limitation_from_model():
    repository = AIExplanationRepository()
    service = InsightExplanationService(repository, SingleLimitationProvider(), "nvidia", "test-model")

    record = service.explain(verified_insight())

    assert record.state == "completed"
    assert record.content["limitations"] == ["Fiyat verisi yok."]


def test_service_uses_verified_plain_language_fallback_when_provider_output_is_invalid():
    repository = AIExplanationRepository()
    service = InsightExplanationService(repository, InvalidProvider(), "nvidia", "test-model")

    record = service.ask(verified_insight(), "Ne yapmalıyım?")

    assert record.state == "completed"
    assert record.content["summary"]
    assert record.content["evidence"]
    assert record.content["next_check"]


def test_service_persists_unavailable_without_calling_provider():
    insight = verified_insight()
    repository = AIExplanationRepository()
    service = InsightExplanationService(repository, None, "nvidia", None)

    record = service.explain(insight)

    assert record.state == "unavailable"
    assert record.error_code == "LLM_NOT_CONFIGURED"


def test_safe_fallback_turns_a_category_distribution_into_a_specific_first_step():
    insight = replace(verified_insight(), result={
        "summary": "7 kaydın 4 tanesinde Şube alanı Merkez olarak görülüyor.",
        "evidence": {
            "summary": {"kind": "qualitative_distribution", "field": "Şube", "value": "Merkez", "count": 4, "sample": 7, "share": 57.14},
            "limitations": ["Bu dağılım tek başına satış sonucu göstermez."],
        },
    })

    content = _safe_evidence_fallback(insight)

    assert "Merkez" in content["next_check"]
    assert "Şube" in content["next_check"]
    assert "iş durumu" in content["action_reason"]
    assert content["evidence"] != content["summary"]
