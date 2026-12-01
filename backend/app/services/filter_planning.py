"""Fail-closed natural-language filter planning; plans never mutate data."""
import re

from app.services.data_engine import Dataset, parse_numeric_value
from app.services.data_understanding import safe_profile


def build_filter_preview(dataset: Dataset, request: str) -> dict:
    profile = safe_profile(dataset)
    allowed = [field for field in profile["fields"] if not field["pii_risk"]]
    text = request.strip()
    selected = next((field for field in allowed if field["name"].casefold() in text.casefold()), None)
    if not selected:
        inferred = _infer_common_filters(dataset, allowed, text)
        if inferred:
            matching = [row for row in dataset.rows if all(_matches(row.get(item["field"]), item["operator"], item["value"]) for item in inferred)]
            return {
                "state": "READY",
                "message": "İfadeyi veri içindeki değerlerle eşleştirdik. Onaylarsanız sonraki analiz yalnız bu kapsamla çalışır.",
                "filters": inferred,
                "matching_row_count": len(matching),
            }
        return {"state": "NEEDS_CLARIFICATION", "message": "Ne görmek istediğinizi günlük dille yazın; örneğin ‘2025 yılında Marmara bölgesindeki satışlar’ veya ‘gelir 150 bin üzeri’.", "filters": [], "matching_row_count": None}
    tail = text.casefold().split(selected["name"].casefold(), 1)[-1]
    number = re.search(r"[-+]?\d[\d.,]*", tail)
    if number and any(word in tail for word in ("üzeri", "ustü", "üstü", "fazla", ">")):
        operator, value = "GT", number.group(0)
    elif number and any(word in tail for word in ("altı", "az", "<")):
        operator, value = "LT", number.group(0)
    else:
        quoted = re.search(r"[\"']([^\"']+)[\"']", tail)
        value = quoted.group(1) if quoted else (number.group(0) if number else "")
        operator = "EQ"
    if not value:
        inferred = _infer_common_filters(dataset, allowed, text)
        if inferred:
            matching = [row for row in dataset.rows if all(_matches(row.get(item["field"]), item["operator"], item["value"]) for item in inferred)]
            return {
                "state": "READY",
                "message": "İfadeyi veri içindeki değerlerle eşleştirdik. Onaylarsanız sonraki analiz yalnız bu kapsamla çalışır.",
                "filters": inferred,
                "matching_row_count": len(matching),
            }
        return {"state": "NEEDS_CLARIFICATION", "message": "Bu alan için hangi değeri istediğinizi de yazın; örneğin ‘bölge Ankara’. ", "filters": [], "matching_row_count": None}
    if operator != "EQ" and selected["observed_type"] != "metric":
        return {"state": "NEEDS_CLARIFICATION", "message": "Üzeri/altı karşılaştırması için sayısal bir alan seçin.", "filters": [], "matching_row_count": None}
    matching = [row for row in dataset.rows if _matches(row.get(selected["name"]), operator, value)]
    label = {"EQ": "eşit", "GT": "üzerinde", "LT": "altında"}[operator]
    return {"state": "READY", "message": "Filtre henüz uygulanmadı. Onaylarsanız sonraki analiz yalnız bu kapsamla çalışır.", "filters": [{"field": selected["name"], "operator": operator, "value": value, "label": "{0} {1} {2}".format(selected["name"], label, value)}], "matching_row_count": len(matching)}


def _matches(raw, operator: str, wanted: str) -> bool:
    if operator == "EQ":
        return str(raw or "").strip().casefold() == wanted.strip().casefold()
    if operator == "CONTAINS":
        return wanted.strip().casefold() in str(raw or "").casefold()
    actual, target = parse_numeric_value(raw), parse_numeric_value(wanted)
    return actual is not None and target is not None and (actual > target if operator == "GT" else actual < target)


def apply_filter_plan(dataset: Dataset, filters: list[dict]) -> list[dict]:
    """Apply an already-previewed plan to an analysis copy; never mutate source rows."""
    if not isinstance(filters, list) or not 1 <= len(filters) <= 3:
        raise ValueError("Filtre planı geçersiz.")
    allowed = {field["name"] for field in safe_profile(dataset)["fields"] if not field["pii_risk"]}
    for item in filters:
        if not isinstance(item, dict) or item.get("field") not in allowed or item.get("operator") not in {"EQ", "CONTAINS", "GT", "LT"} or not isinstance(item.get("value"), str):
            raise ValueError("Filtre planı proje alan sınırını aşıyor.")
    return [row for row in dataset.rows if all(_matches(row.get(item["field"]), item["operator"], item["value"]) for item in filters)]


def _infer_common_filters(dataset: Dataset, allowed: list[dict], request: str) -> list[dict]:
    """Recognise visible category values and calendar years without exposing data.

    This remains bounded: only non-PII fields and values already present in the
    selected dataset are considered, and it merely prepares a preview.
    """
    folded = request.casefold()
    inferred: list[dict] = []
    for field in allowed:
        if field["observed_type"] == "metric":
            continue
        name = field["name"]
        values = {str(row.get(name, "")).strip() for row in dataset.rows}
        values.discard("")
        match = next((value for value in sorted(values, key=len, reverse=True) if value.casefold() in folded), None)
        if match:
            inferred.append({"field": name, "operator": "EQ", "value": match, "label": f"{name} eşit {match}"})
            continue
        year = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", folded)
        if year and any(year.group(1) in value for value in values):
            inferred.append({"field": name, "operator": "CONTAINS", "value": year.group(1), "label": f"{name} {year.group(1)} yılını içerir"})
        if len(inferred) == 3:
            break
    return inferred
