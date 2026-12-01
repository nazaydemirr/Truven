import re
from typing import Optional


def _identifier_root(name: str) -> str:
    return re.sub(r"(?:_|-)?(?:id|no)$", "", name.lower().replace(" ", ""))


def _value_type(values: list) -> str:
    populated = [value for value in values if value not in (None, "")]
    if not populated:
        return "EMPTY"
    if all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in populated):
        return "NUMBER"
    if all(re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", str(value)) for value in populated):
        return "DATE"
    return "TEXT"


def _time_granularity(columns: dict[str, list]) -> Optional[str]:
    temporal = [values for name, values in columns.items() if any(token in name.lower() for token in ("date", "time", "month", "day"))]
    if not temporal:
        return None
    values = temporal[0]
    if all(re.fullmatch(r"\d{4}-\d{2}", str(value)) for value in values if value not in (None, "")):
        return "MONTH"
    return "DAY"


def _coverage(left_values: list, right_values: list) -> float:
    overlap = set(left_values) & set(right_values)
    return round(100 * len(overlap) / max(1, len(set(left_values))), 2)


def discover_connection(left: dict[str, list], right: dict[str, list]) -> dict:
    """Scores a shared identifier deterministically; it never implies causal meaning."""
    candidates = [
        (left_name, right_name)
        for left_name in left for right_name in right
        if left_name.lower().endswith(("id", "_id", "no", "_no"))
        and right_name.lower().endswith(("id", "_id", "no", "_no"))
        and _identifier_root(left_name) == _identifier_root(right_name)
    ]
    if not candidates:
        return {"status": "NO_CANDIDATE", "coverage": 0.0, "cardinality": "UNKNOWN", "explanation": "Ortak ve teknik olarak uygun bir anahtar bulunamadı."}
    ranked_candidates = sorted(
        candidates,
        key=lambda pair: (
            -_coverage(
                [value for value in left[pair[0]] if value not in (None, "")],
                [value for value in right[pair[1]] if value not in (None, "")],
            ),
            pair[0], pair[1],
        ),
    )
    key, right_key = ranked_candidates[0]
    left_values = [value for value in left[key] if value not in (None, "")]
    right_values = [value for value in right[right_key] if value not in (None, "")]
    coverage = _coverage(left_values, right_values)
    left_unique = len(left_values) == len(set(left_values))
    right_unique = len(right_values) == len(set(right_values))
    cardinality = "ONE_TO_ONE" if left_unique and right_unique else "ONE_TO_MANY"
    left_type, right_type = _value_type(left_values), _value_type(right_values)
    left_time, right_time = _time_granularity(left), _time_granularity(right)
    time_status = "NOT_APPLICABLE" if left_time is None and right_time is None else ("MATCHED" if left_time == right_time else "MISMATCH")
    measures = {
        "semantic": {"score": 100.0, "left_field": key, "right_field": right_key},
        "type": {"left": left_type, "right": right_type, "compatible": left_type == right_type},
        "time_granularity": {"left": left_time, "right": right_time, "status": time_status},
    }
    approved = coverage >= 85 and cardinality == "ONE_TO_ONE" and measures["type"]["compatible"] and time_status != "MISMATCH"
    return {
        "status": "AUTO_APPROVED" if approved else "REVIEW_REQUIRED",
        "key": key,
        "right_key": right_key,
        "coverage": coverage,
        "cardinality": cardinality,
        "measures": measures,
        "explanation": "{0} ↔ {1} alanları semantik eşleşme, tür uyumu, zaman ayrıntısı, %{2} değer örtüşmesi ve {3} cardinality ile test edildi; bu yalnızca teknik bağlantı kanıtıdır.".format(key, right_key, coverage, cardinality),
    }
