"""Safe, schema-led planning for the project analysis agents.

The planner can recommend an analysis, but it cannot run arbitrary code or
look at raw row values.  The execution layer keeps its separate registered
tool allowlist.  This makes an LLM useful for choosing *what* to examine while
keeping calculations reproducible and project-scoped.
"""
import json
from typing import Optional

from app.ai.contracts import ChatMessage, LLMCompletionRequest, LLMProvider, LLMProviderError
from app.services.data_engine import Dataset, assess_quality, normalized_column_name
from app.services.data_understanding import safe_profile


ALLOWED_INTENTS = {
    "trend",
    "distribution",
    "comparison",
    "relationship",
    "qualitative",
    "quality",
    "forecast_eligibility",
}

TOOL_CATALOG = (
    {"intent": "trend", "tool": "trend.v1", "description": "Bir sayısal ölçümün seçili kapsamda değişimini kontrol eder."},
    {"intent": "distribution", "tool": "outliers.v1", "description": "Sıradışı sayısal değerleri kontrol eder."},
    {"intent": "comparison", "tool": "group_mean.v1", "description": "Bir ölçümü güvenli bir kırılıma göre karşılaştırır."},
    {"intent": "relationship", "tool": "correlation.v1", "description": "İki sayısal ölçümün birlikte değişimini kontrol eder."},
    {"intent": "qualitative", "tool": "qualitative.review.v1", "description": "Metin alanlarında tekrar eden, kişisel bilgiden arındırılmış ifadeleri sayar."},
    {"intent": "quality", "tool": "quality.review.v1", "description": "Mevcut kalite bulgularını özetler."},
    {"intent": "forecast_eligibility", "tool": "forecast.eligibility.v1", "description": "Tahmin için tarih ve ölçüm kapsamının yeterliliğini kontrol eder."},
)


class AnalysisPlanningService:
    def __init__(self, provider: Optional[LLMProvider] = None):
        self._provider = provider

    def plan(self, dataset: Dataset, objective: str = "") -> dict:
        # Quality checks are observable and do not mutate the source dataset.
        quality = _quality_summary(dataset)
        profile = safe_profile(dataset)
        fallback = _fallback_plan(profile, quality)
        if self._provider is None:
            return _result("FALLBACK", profile, quality, fallback, "LLM_NOT_CONFIGURED")
        try:
            response = self._provider.complete(
                LLMCompletionRequest(
                    messages=_prompt(profile, quality, objective), response_schema={"type": "object"}
                )
            )
            intents = _with_required_qualitative_check(_with_required_forecast_check(_normalize_intent_fields(_validate(json.loads(response.content), profile), profile), profile), profile)
            return _result("COMPLETED", profile, quality, intents, None)
        except (LLMProviderError, ValueError, TypeError, json.JSONDecodeError):
            return _result("FALLBACK", profile, quality, fallback, "LLM_OUTPUT_REJECTED")


def _result(state: str, profile: dict, quality: dict, intents: list[dict], error_code: Optional[str]) -> dict:
    return {
        "state": state,
        "profile": profile,
        "quality": quality,
        "tool_catalog": list(TOOL_CATALOG),
        "intents": intents,
        "error_code": error_code,
    }


def _quality_summary(dataset: Dataset) -> dict:
    issues = assess_quality(dataset)
    counts = {}
    for issue in issues:
        issue_type = issue["type"]
        counts[issue_type] = counts.get(issue_type, 0) + 1
    return {"issue_count": len(issues), "by_type": counts}


def _semantic_fields(profile: dict) -> dict:
    """Infer only structural roles; values never enter this decision."""
    metrics, dates, categories, texts = [], [], [], []
    for field in profile["fields"]:
        if field["pii_risk"]:
            continue
        name = field["name"]
        normalized = normalized_column_name(name)
        observed = field["observed_type"]
        # A clear date name wins over a permissive numeric parser.  Dates such
        # as 01.09.2026 can otherwise look numeric when all values are strings.
        if any(token in normalized for token in ("tarih", "date", "gun", "day", "month", "ay", "year", "yil")):
            dates.append(name)
        elif observed == "metric":
            metrics.append(name)
        elif any(token in normalized for token in ("segment", "bolge", "region", "kanal", "channel", "durum", "status", "kategori", "category", "tip", "type")):
            categories.append(name)
        elif observed != "identifier":
            texts.append(name)
    return {"metrics": metrics, "dates": dates, "categories": categories, "texts": texts}


def _intent(kind: str, fields: list[str], reason: str, priority: int) -> dict:
    return {"intent": kind, "fields": fields, "reason": reason, "priority": priority}


def _fallback_plan(profile: dict, quality: dict) -> list[dict]:
    fields = _semantic_fields(profile)
    metrics, dates, categories, texts = fields["metrics"], fields["dates"], fields["categories"], fields["texts"]
    intents = []
    if quality["issue_count"]:
        intents.append(_intent("quality", [], "Önce veri kalitesindeki dikkat gerektiren noktaları kontrol edin.", 1))
    if metrics:
        intents.append(_intent("distribution", [metrics[0]], "Bu sayısal alandaki olağandışı değerleri görün.", 2))
    if metrics and dates:
        intents.append(_intent("trend", [dates[0], metrics[0]], "Zaman içinde değişim olup olmadığını inceleyin.", 3))
    if metrics and categories:
        intents.append(_intent("comparison", [categories[0], metrics[0]], "Kırılımlar arasındaki farkları karşılaştırın.", 4))
    if len(metrics) >= 2:
        intents.append(_intent("relationship", metrics[:2], "İki sayısal alanın birlikte değişip değişmediğini kontrol edin; bu neden-sonuç değildir.", 5))
    if texts:
        intents.append(_intent("qualitative", [texts[0]], "Metin alanı, konu ve tekrar eden ifadeler için incelenebilir.", 6))
    if metrics and dates:
        intents.append(_intent("forecast_eligibility", [dates[0], metrics[0]], "Bu veri tahmin yapmaya yetecek zaman kapsamına sahip mi kontrol edin.", 7))
    return intents or [_intent("quality", [], "Önce veri yapısı ve kalite durumu gözden geçirilmeli.", 1)]


def _with_required_forecast_check(intents: list[dict], profile: dict) -> list[dict]:
    """Do not let optional AI planning hide an available safety check."""
    fields = _semantic_fields(profile)
    if fields["metrics"] and fields["dates"] and not any(item["intent"] == "forecast_eligibility" for item in intents):
        intents.append(_intent("forecast_eligibility", [fields["dates"][0], fields["metrics"][0]], "Bu veri tahmin için yeterli zaman kapsamına sahip mi kontrol edin.", 7))
    return sorted(intents, key=lambda item: item["priority"])


def _with_required_qualitative_check(intents: list[dict], profile: dict) -> list[dict]:
    """Do not let a planner omit readable text from a project's analysis scope."""
    texts = _semantic_fields(profile)["texts"]
    if texts and not any(item["intent"] == "qualitative" for item in intents):
        intents.append(_intent("qualitative", [texts[0]], "Metin kaynağındaki tekrar eden ifadeleri kişisel bilgi maskelenerek inceleyin.", 8))
    return sorted(intents, key=lambda item: item["priority"])


def _normalize_intent_fields(intents: list[dict], profile: dict) -> list[dict]:
    """Keep the agent's *choice of analysis* while enforcing each tool's schema.

    The planner may correctly identify a trend but return extra related fields.
    Calculation tools accept a precise field shape, so structural roles from the
    safe profile select the canonical date/metric/category pair.  This is not
    a business-value decision and never exposes raw data to the planner.
    """
    roles = _semantic_fields(profile)
    dates, metrics, categories, texts = roles["dates"], roles["metrics"], roles["categories"], roles["texts"]
    def preferred(candidates: list[str], submitted: list[str]) -> str:
        return next((field for field in submitted if field in candidates), candidates[0])

    normalized = []
    for item in intents:
        kind = item["intent"]
        fields = item["fields"]
        if kind in {"trend", "forecast_eligibility"} and dates and metrics:
            fields = [preferred(dates, fields), preferred(metrics, fields)]
        elif kind == "distribution" and metrics:
            fields = [preferred(metrics, fields)]
        elif kind == "comparison" and categories and metrics:
            fields = [preferred(categories, fields), preferred(metrics, fields)]
        elif kind == "relationship" and len(metrics) >= 2:
            selected = [field for field in fields if field in metrics]
            fields = (selected + [field for field in metrics if field not in selected])[:2]
        elif kind == "qualitative" and texts:
            fields = [preferred(texts, fields)]
        elif kind == "quality":
            fields = []
        normalized.append(_intent(kind, fields, item["reason"], item["priority"]))
    return normalized


def _prompt(profile: dict, quality: dict, objective: str):
    return (
        ChatMessage("system", "You are a data-analysis planning agent. Return JSON only. You see no raw rows and must never invent values, business facts, causal claims, fields, or tools. Use only provided non-PII fields."),
        ChatMessage("user", json.dumps({
            "project_objective": objective[:2000],
            "safe_profile": profile,
            "quality_summary": quality,
            "tool_catalog": list(TOOL_CATALOG),
            "required_schema": {"intents": [{"intent": "trend|distribution|comparison|relationship|qualitative|quality|forecast_eligibility", "fields": ["exact non-PII input field names only"], "reason": "plain Turkish, max 240 chars", "priority": "integer 1-20"}]},
        })),
    )


def _validate(payload: dict, profile: dict) -> list[dict]:
    items = payload.get("intents")
    allowed = {field["name"] for field in profile["fields"] if not field["pii_risk"]}
    if not isinstance(items, list) or not items:
        raise ValueError("Invalid analysis intents")
    output = []
    seen = set()
    for item in items[:7]:
        if not isinstance(item, dict) or item.get("intent") not in ALLOWED_INTENTS:
            raise ValueError("Invalid analysis intent")
        fields = item.get("fields")
        priority = item.get("priority")
        reason = item.get("reason")
        if not isinstance(fields, list) or any(not isinstance(name, str) or name not in allowed for name in fields):
            raise ValueError("Invalid analysis fields")
        if not isinstance(priority, int) or not 1 <= priority <= 20 or not isinstance(reason, str) or not reason.strip():
            raise ValueError("Invalid analysis intent metadata")
        key = (item["intent"], tuple(fields))
        if key in seen:
            continue
        seen.add(key)
        output.append(_intent(item["intent"], fields, reason.strip()[:240], priority))
    if not output:
        raise ValueError("Empty analysis intents")
    return sorted(output, key=lambda item: item["priority"])
