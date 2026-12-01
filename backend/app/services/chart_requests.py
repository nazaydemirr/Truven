"""Interpret a user's visual request without changing or extending verified evidence."""
import json
import re
from typing import Optional

from app.ai.contracts import ChatMessage, LLMCompletionRequest, LLMProvider, LLMProviderError
from app.services.data_engine import Dataset, normalized_column_name, parse_numeric_value


_VISUAL_WORDS = ("grafik", "göster", "goster", "çiz", "ciz", "karşılaştır", "karsilastir", "çubuk", "cubuk", "tablo")
_SENSITIVE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|(?:\+?\d[\d ()-]{8,}\d)")


def request_chart_view(request: str, chart_plan: dict, provider: Optional[LLMProvider] = None, dataset: Optional[Dataset] = None, job_id: Optional[str] = None) -> dict:
    """Return the exact verified plan only when the request is visibly a chart/table request."""
    normalized = request.strip()
    if _SENSITIVE.search(normalized):
        return {"state": "NEEDS_CLARIFICATION", "message": "Görsel isteğinde kişi veya iletişim bilgisi kullanmayın; yalnız görmek istediğiniz ölçümü ve kırılımı yazın.", "chart_plan": None}
    if not any(word in normalized.lower() for word in _VISUAL_WORDS):
        return {"state": "NEEDS_CLARIFICATION", "message": "Nasıl görmek istediğinizi de yazın. Örn. “Bölgelere göre gelirleri grafikle göster”.", "chart_plan": None}
    requested_plan = _source_chart_plan(dataset, job_id, normalized) if dataset is not None and job_id else None
    if requested_plan is not None:
        return {"state": "READY", "message": "İstediğiniz görünüm, yalnız seçili projenin analiz kapsamındaki değerleriyle hazırlandı.", "chart_plan": requested_plan}
    message = _fallback_message(chart_plan)
    if provider is not None:
        try:
            generated = json.loads(provider.complete(LLMCompletionRequest(messages=_prompt(normalized, chart_plan), response_schema={"type": "object"})).content)
            message = _valid_message(generated)
        except (LLMProviderError, ValueError, TypeError, json.JSONDecodeError):
            pass
    return {"state": "READY", "message": message, "chart_plan": chart_plan}


def _source_chart_plan(dataset: Dataset, job_id: str, request: str) -> Optional[dict]:
    """Prepare a bounded chart from selected-project, non-PII source fields.

    The user explicitly asks for a visualisation. Values are aggregated locally
    from the same dataset already used by this analysis; no external data or
    unverified AI-generated values enter the result.
    """
    text = request.casefold()
    metric = next((column for column in dataset.columns if _mentions(text, column) and _numeric_column(dataset, column)), None)
    if metric is None:
        return None
    date = next((column for column in dataset.columns if _is_date_name(column)), None)
    category = next((column for column in dataset.columns if _is_category_name(column) and _mentions(text, column)), None)
    if date and any(token in text for token in ("ay", "tarih", "zaman", "yıl", "yil", "dönem", "donem")):
        return _aggregate_chart(dataset, job_id, date, metric, "LINE", "Aylara göre {0}".format(metric))
    if category:
        return _aggregate_chart(dataset, job_id, category, metric, "BAR", "{0} kırılımında {1}".format(category, metric))
    return None


def _aggregate_chart(dataset: Dataset, job_id: str, dimension: str, metric: str, chart_type: str, title: str) -> Optional[dict]:
    totals: dict[str, float] = {}
    for row in dataset.rows:
        label = str(row.get(dimension, "")).strip()
        value = parse_numeric_value(row.get(metric))
        if not label or value is None:
            continue
        totals[label] = totals.get(label, 0.0) + value
    if len(totals) < 2:
        return None
    points = [{"label": label, "value": round(value, 6)} for label, value in sorted(totals.items())]
    return {
        "state": "READY",
        "chart_type": chart_type,
        "title": title,
        "description": "Her nokta, {0} için toplanan {1} değerini gösterir.".format(dimension, metric),
        "reason": "İstekte zaman/kırılım ve sayısal ölçüm açıkça belirtildiği için uygun görünüm seçildi.",
        "data": points,
        "table": {"columns": [dimension, metric], "rows": [{dimension: point["label"], metric: point["value"]} for point in points]},
        "evidence": {"analysis_job_id": job_id, "tool": "source.aggregate.v1", "scope_row_count": len(dataset.rows)},
    }


def _mentions(text: str, column: str) -> bool:
    normalized = normalized_column_name(column)
    request = normalized_column_name(text)
    if normalized in request:
        return True
    # Business fields often carry a unit suffix (`gelir_tl`, `satis_adedi`).
    # A user naturally asks for “gelirleri” or “satışları”, not the database
    # column name, so matching the meaningful field token is both explicit and
    # safer than falling back to an unrelated existing chart.
    ignored = {"tl", "try", "usd", "eur", "amount", "adet", "adedi", "count", "total", "net", "brut"}
    return any(len(token) >= 3 and token not in ignored and token in request for token in normalized.split("_"))


def _is_date_name(column: str) -> bool:
    normalized = normalized_column_name(column)
    return any(token in normalized for token in ("tarih", "date", "gun", "day", "month", "ay", "year", "yil"))


def _is_category_name(column: str) -> bool:
    normalized = normalized_column_name(column)
    return any(token in normalized for token in ("segment", "bolge", "region", "kanal", "channel", "durum", "status", "kategori", "category", "tip", "type"))


def _numeric_column(dataset: Dataset, column: str) -> bool:
    values = [parse_numeric_value(row.get(column)) for row in dataset.rows]
    usable = [value for value in values if value is not None]
    return bool(usable) and len(usable) / max(1, len(values)) >= 0.8


def _prompt(request: str, chart_plan: dict) -> tuple[ChatMessage, ChatMessage]:
    safe_context = {
        "requested_view": request,
        "available_view": chart_plan.get("chart_type") or "TABLE_ONLY",
        "title": chart_plan.get("title"),
        "columns": (chart_plan.get("table") or {}).get("columns", []),
        "scope_row_count": (chart_plan.get("evidence") or {}).get("scope_row_count"),
    }
    return (
        ChatMessage("system", "You explain a selected, already-verified chart to a beginner in Turkish. Return JSON only: {message:string}. Do not invent values, fields, causes, people, or new chart types. Keep it 20-180 characters."),
        ChatMessage("user", json.dumps({"safe_context": safe_context}, ensure_ascii=False)),
    )


def _valid_message(payload: dict) -> str:
    message = payload.get("message")
    if not isinstance(message, str) or not 20 <= len(message.strip()) <= 180 or _SENSITIVE.search(message):
        raise ValueError("Geçersiz grafik açıklaması")
    return message.strip()


def _fallback_message(chart_plan: dict) -> str:
    if chart_plan.get("chart_type") == "BAR":
        return "İstediğiniz karşılaştırma görünümü hazır. Çubuklar yalnız bu analizde doğrulanmış değerleri gösterir; sayıları aşağıdaki tablodan kontrol edebilirsiniz."
    return "Bu istek için güvenilir bir grafik noktası yok. Aynı doğrulanmış sonucu yanıltmadan tablo olarak gösteriyorum."
