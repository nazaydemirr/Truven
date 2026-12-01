from typing import Dict, List, Optional, Set

from app.core.errors import ErrorCode, TruvenError


def propose_cleaning(
    raw_rows: List[Dict[str, object]], duplicate_indexes: Set[int], metric_columns: Optional[Set[str]] = None
) -> Dict[str, object]:
    """Projects a clean version without mutating the immutable raw input."""
    projected_count = len(raw_rows) - len(duplicate_indexes)
    if projected_count < max(100, int(len(raw_rows) * 0.10)):
        raise TruvenError(ErrorCode.INSUFFICIENT_DATA, "Temizleme sonrası yeterli geçerli kayıt kalmayacak.")
    cleaned_rows = [row.copy() for index, row in enumerate(raw_rows) if index not in duplicate_indexes]
    normalized_count = 0
    ambiguous_columns = {}
    for row in cleaned_rows:
        for column in metric_columns or set():
            value = row.get(column)
            normalized = _normalize_metric(value)
            if normalized is not None and normalized != value:
                row[column] = normalized
                normalized_count += 1
            elif _is_ambiguous_metric(value):
                ambiguous_columns[column] = ambiguous_columns.get(column, 0) + 1
    transformations = []
    if duplicate_indexes:
        transformations.append({"operation_id": "remove-duplicates", "affected_count": len(duplicate_indexes), "reason_code": "DUPLICATE_RECORD"})
    if normalized_count:
        transformations.append({"operation_id": "normalize-metric", "affected_count": normalized_count, "reason_code": "METRIC_NORMALIZED"})
    return {
        "rows": cleaned_rows,
        "transformations": transformations,
        "review_items": [
            {"column": column, "reason_code": "AMBIGUOUS_METRIC_FORMAT", "affected_count": count}
            for column, count in sorted(ambiguous_columns.items())
        ],
    }


def _normalize_metric(value: object):
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return value
    if stripped.count(",") == 1 and stripped.count(".") >= 1:
        whole, decimal = stripped.rsplit(",", 1)
        if whole.replace(".", "").isdigit() and decimal.isdigit():
            return "{0}.{1}".format(whole.replace(".", ""), decimal)
    return value


def _is_ambiguous_metric(value: object) -> bool:
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    return stripped.count(",") == 1 and stripped.count(".") == 0 and len(stripped.rsplit(",", 1)[1]) == 3
