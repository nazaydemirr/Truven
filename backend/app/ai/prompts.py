"""Versioned prompts for evidence-only insight explanations."""
import json

from app.ai.contracts import ChatMessage
from app.ai.evidence import AIEvidencePackage


INSIGHT_EXPLANATION_PROMPT_VERSION = "INSIGHT_EXPLANATION_V3"


_PLAIN_LANGUAGE_RESPONSE_RULES = (
    "Yalnız verilen kanıta dayalı, sade Türkçe JSON üret. Yeni sayı, kesin nedensellik veya kişisel veri ekleme. "
    "Teknik kimlik, veri sürümü, araç adı, korelasyon veya metodoloji terimi kullanma. "
    "Yanıt iş kullanıcısı içindir: doğrudan ne anlama geldiğini ve ne yapması gerektiğini söyle. "
    "Kullanıcı özellikle sayısal bir değer istemedikçe hiçbir sayı, yüzde veya para tutarı yazma. "
    "Yalnız summary, evidence, next_check, action_reason ve limitations anahtarlarını üret. "
    "summary: kullanıcının anlayacağı dille ne gördüğümüzü en fazla 2 kısa cümlede açıkla. "
    "evidence: bu sonucu hangi gözlemden çıkardığımızı tek kısa cümlede açıkla. "
    "next_check: kullanıcının şimdi yapacağı tek somut adımı yaz. "
    "action_reason: bu adımın neden faydalı olduğunu tek kısa cümlede anlat. "
    "limitations: tek ve en fazla 16 kelimelik sade bir dikkat notu yaz."
)


def build_insight_explanation_prompt(evidence: AIEvidencePackage) -> tuple[ChatMessage, ...]:
    return (
        ChatMessage(
            "system",
            _PLAIN_LANGUAGE_RESPONSE_RULES,
        ),
        ChatMessage("user", json.dumps(evidence.prompt_payload, ensure_ascii=False, sort_keys=True)),
    )


def build_ask_ai_prompt(evidence: AIEvidencePackage, question: str) -> tuple[ChatMessage, ...]:
    return (
        ChatMessage(
            "system",
            _PLAIN_LANGUAGE_RESPONSE_RULES + " Kullanıcının sorusuna ilk cümlede doğrudan cevap ver. Soru kanıtın cevaplayamayacağı bir şeyi soruyorsa bunu açıkça söyle; kanıt dışı tahmin yapma. Öneriyi, kullanıcının tek başına uygulayabileceği sade bir iş adımı olarak yaz.",
        ),
        ChatMessage("user", json.dumps({"question": question, "evidence": evidence.prompt_payload}, ensure_ascii=False, sort_keys=True)),
    )
