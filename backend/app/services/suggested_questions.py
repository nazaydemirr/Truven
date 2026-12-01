"""Safe follow-up question suggestions derived from verified insight metadata."""
import json
import re
from typing import Optional

from app.ai.contracts import ChatMessage, LLMCompletionRequest, LLMProvider, LLMProviderError


def suggest_questions(draft: dict, provider: Optional[LLMProvider] = None) -> dict:
    fallback = _fallback(draft)
    if provider is None:
        return {"state": "FALLBACK", "questions": fallback, "error_code": "LLM_NOT_CONFIGURED"}
    try:
        response = provider.complete(LLMCompletionRequest(messages=_prompt(draft), response_schema={"type": "object"}))
        return {"state": "COMPLETED", "questions": _validate(json.loads(response.content)), "error_code": None}
    except (LLMProviderError, ValueError, TypeError, json.JSONDecodeError):
        return {"state": "FALLBACK", "questions": fallback, "error_code": "LLM_OUTPUT_REJECTED"}


def _prompt(draft: dict):
    evidence = draft["evidence"]
    context = {"title": draft["title"], "verified_tool": evidence["trace"]["tool"], "sample": evidence["summary"]["sample"]}
    return (
        ChatMessage("system", "You suggest follow-up questions for a beginner. Return JSON only. Never invent facts, values, causal claims, personal data, or fields. Questions must be plain Turkish and refer only to the verified analysis focus."),
        ChatMessage("user", json.dumps({"safe_context": context, "required_schema": {"questions": ["3 short Turkish questions, 12-180 chars"]}})),
    )


def _validate(payload: dict) -> list[str]:
    questions = payload.get("questions")
    if not isinstance(questions, list) or not 2 <= len(questions) <= 5:
        raise ValueError("Invalid question list")
    output = []
    for question in questions:
        if not isinstance(question, str) or not 12 <= len(question.strip()) <= 180 or re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", question):
            raise ValueError("Invalid question")
        if question.strip() not in output:
            output.append(question.strip())
    if len(output) < 2:
        raise ValueError("Not enough unique questions")
    return output


def _fallback(draft: dict) -> list[str]:
    tool = draft["evidence"]["trace"]["tool"]
    common = ["Bu bulgu hangi dönem veya kırılımda daha belirgin?", "Bu sonucu etkilemiş olabilecek başka bilgileri hangi veriyle kontrol etmeliyim?"]
    if tool == "trend.v1":
        return ["Bu değişim hangi tarihten sonra belirginleşti?", "Değişim tüm kırılımlarda benzer mi?", *common]
    if tool == "group_mean.v1":
        return ["Kırılımlar arasındaki fark hangi dönemde oluştu?", "Öne çıkan kırılımı etkileyen başka bir alan var mı?", *common]
    if tool == "correlation.v1":
        return ["Bu iki ölçüm arasındaki bağlantı her dönemde görülüyor mu?", "Bu bağlantıyı açıklayabilecek başka bir kırılım var mı?", *common]
    if tool == "outliers.v1":
        return ["Alışılmadık değerler aynı kaynak veya dönemde mi toplanıyor?", "Bu değerler veri hatası mı, gerçek bir istisna mı?", *common]
    return ["Kalite sorunları hangi alanlarda yoğunlaşıyor?", "Bu sorunlar sonucu ne ölçüde etkileyebilir?", *common]
