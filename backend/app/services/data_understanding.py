"""PII-safe Data Understanding Agent with a deterministic fail-closed fallback."""
import json
import re
from typing import Optional

from app.ai.contracts import ChatMessage, LLMCompletionRequest, LLMProvider, LLMProviderError
from app.services.data_engine import Dataset, normalized_column_name, profile_dataset


def safe_profile(dataset: Dataset) -> dict:
    profile = profile_dataset(dataset)
    return {
        "row_count": profile["row_count"],
        "fields": [
            {"name": column["name"], "observed_type": column["semantic_type"], "missing_count": column["missing"], "pii_risk": column["name"] in profile["pii_columns"]}
            for column in profile["columns"]
        ],
    }


class DataUnderstandingService:
    def __init__(self, provider: Optional[LLMProvider] = None):
        self._provider = provider

    def understand(self, dataset: Dataset, objective: str = "") -> dict:
        profile = safe_profile(dataset)
        fallback = _fallback(profile)
        if self._provider is None:
            return {"state": "FALLBACK", "profile": profile, "fields": fallback, "error_code": "LLM_NOT_CONFIGURED"}
        try:
            response = self._provider.complete(LLMCompletionRequest(messages=_prompt(profile, objective), response_schema={"type": "object"}))
            fields = _validate(json.loads(response.content), profile)
            return {"state": "COMPLETED", "profile": profile, "fields": fields, "error_code": None}
        except (LLMProviderError, ValueError, TypeError, json.JSONDecodeError):
            return {"state": "FALLBACK", "profile": profile, "fields": fallback, "error_code": "LLM_OUTPUT_REJECTED"}


def _prompt(profile: dict, objective: str):
    return (
        ChatMessage("system", "You are a schema analyst. Return JSON only. Never infer values or facts not in the supplied field profile."),
        ChatMessage("user", json.dumps({"objective": objective, "profile": profile, "required_schema": {"fields": [{"name": "must exactly match input", "semantic_type": "identifier|metric|date|category|text", "confidence": "0-100", "reason": "brief Turkish explanation"}]}})),
    )


def _fallback(profile: dict) -> list[dict]:
    return [_fallback_field(field) for field in profile["fields"]]


def _fallback_field(field: dict) -> dict:
    name = normalized_column_name(field["name"])
    if field["pii_risk"]:
        semantic, confidence, reason = "text", 100, "PII riski taşıdığı için ham içerik kullanılmadan korunur."
    elif field["observed_type"] == "identifier":
        semantic, confidence, reason = "identifier", 95, "Alan adı ve değer yapısı kimlik anahtarına işaret ediyor."
    elif any(token in name for token in ("tarih", "date", "day", "month", "ay", "year", "yil")):
        semantic, confidence, reason = "date", 90, "Alan adı tarih/zaman bağlamına işaret ediyor."
    elif field["observed_type"] == "metric":
        semantic, confidence, reason = "metric", 88, "Değerlerin büyük bölümü sayısal biçimde."
    elif any(token in name for token in ("segment", "bolge", "region", "kanal", "channel", "durum", "status", "kategori", "category")):
        semantic, confidence, reason = "category", 75, "Alan adı sınıflandırma/kırılım bağlamına işaret ediyor."
    else:
        semantic, confidence, reason = "text", 60, "Güvenli profil tek başına daha kesin anlam çıkarmaya yeterli değil."
    return {"name": field["name"], "semantic_type": semantic, "confidence": confidence, "reason": reason, "pii_risk": field["pii_risk"]}


def _validate(payload: dict, profile: dict) -> list[dict]:
    fields = payload.get("fields")
    allowed = {field["name"]: field for field in profile["fields"]}
    if not isinstance(fields, list) or len(fields) != len(allowed):
        raise ValueError("Invalid field set")
    output = []
    for item in fields:
        if not isinstance(item, dict) or item.get("name") not in allowed or item.get("semantic_type") not in {"identifier", "metric", "date", "category", "text"}:
            raise ValueError("Invalid field")
        confidence = item.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 100 or not isinstance(item.get("reason"), str):
            raise ValueError("Invalid confidence")
        if re.search(r"[^\u0000-\u024F\u2000-\u206F\u20A0-\u20CF]", item["reason"]):
            raise ValueError("Invalid explanation script")
        profile_field = allowed[item["name"]]
        # Date detection is evidence-based and must not be downgraded by an
        # otherwise valid but less precise model description.
        semantic_type = "date" if profile_field["observed_type"] == "date" else item["semantic_type"]
        output.append({"name": item["name"], "semantic_type": semantic_type, "confidence": round(confidence), "reason": item["reason"][:240], "pii_risk": profile_field["pii_risk"]})
    return output
