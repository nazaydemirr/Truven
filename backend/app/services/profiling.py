import re
from typing import Dict, List


def profile_columns(columns: List[str], rows: List[Dict[str, str]]) -> Dict[str, object]:
    candidate_keys = [column for column in columns if _is_identifier(column)]
    time_granularity = _time_granularity(columns, rows)
    column_profiles = {}
    for column in columns:
        values = [str(row.get(column, "")) for row in rows]
        non_empty = [value for value in values if value]
        column_profiles[column] = {
            "type": "metric" if non_empty and all(re.match(r"^[-+]?\d+(?:[.,]\d+)?$", value) for value in non_empty) else "text",
            "missing_count": len(values) - len(non_empty),
        }
    fingerprints = [tuple(str(row.get(column, "")) for column in columns) for row in rows]
    duplicate_row_count = len(fingerprints) - len(set(fingerprints))
    return {
        "candidate_keys": candidate_keys,
        "time_granularity": time_granularity,
        "columns": column_profiles,
        "duplicate_row_count": duplicate_row_count,
    }


def _is_identifier(column: str) -> bool:
    normalized = column.casefold().replace(" ", "_")
    return normalized.endswith(("_id", "_no")) or normalized in {"id", "müşteri_no", "customer_id"}


def _time_granularity(columns: List[str], rows: List[Dict[str, str]]):
    date_column = next((column for column in columns if "tarih" in column.casefold() or "date" in column.casefold()), None)
    if not date_column or not rows:
        return None
    values = [str(row.get(date_column, "")) for row in rows]
    if all(re.match(r"^\d{4}-\d{2}-\d{2}", value) for value in values if value):
        return "month"
    return "unknown"
