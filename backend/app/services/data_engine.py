import csv
import hashlib
import io
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

from app.core.errors import ErrorCode, TruvenError

MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_ROWS = 1_000_000


def parse_numeric_value(value: object) -> Optional[float]:
    """Parse common Turkish and international business-number formats safely.

    Identifiers and dates remain text because callers only use this function
    after the column's values have passed a high numeric-completeness check.
    """
    if value is None:
        return None
    text = str(value).strip().replace("\u00a0", " ")
    if not text:
        return None
    text = re.sub(r"(?i)(tl|try|usd|eur|₺|\$|€|%|adet|kisi|kişi)", "", text).strip()
    text = text.replace(" ", "")
    if not re.fullmatch(r"[-+]?\d[\d.,]*", text):
        return None
    sign = -1 if text.startswith("-") else 1
    unsigned = text.lstrip("+-")
    comma, dot = unsigned.rfind(","), unsigned.rfind(".")
    if comma >= 0 and dot >= 0:
        decimal_index = max(comma, dot)
        integer = re.sub(r"[.,]", "", unsigned[:decimal_index])
        fraction = re.sub(r"[.,]", "", unsigned[decimal_index + 1:])
        normalized = f"{integer}.{fraction}" if fraction else integer
    elif comma >= 0 or dot >= 0:
        separator = "," if comma >= 0 else "."
        left, right = unsigned.rsplit(separator, 1)
        # A three-digit tail is more commonly a thousands grouping; values
        # such as 12,5 and 12.50 remain decimal values.
        if len(right) == 3 and left.replace(separator, "").isdigit():
            normalized = unsigned.replace(separator, "")
        else:
            compact_left = left.replace(separator, "")
            normalized = f"{compact_left}.{right}" if right else compact_left
    else:
        normalized = unsigned
    try:
        return sign * float(normalized)
    except ValueError:
        return None


@dataclass
class Dataset:
    id: str
    name: str
    workspace_id: str
    columns: list[str]
    rows: list[dict]
    source_hash: str
    created_at: str
    quality_issues: list[dict]
    changes: list[dict]


def detect_pii(columns: list[str]) -> list[str]:
    sensitive = {"email", "e_mail", "phone", "telefon", "identity", "tc", "kimlik", "ssn"}
    # Column names often carry a business prefix (for example
    # ``musteri_email``). Treat a complete normalized name token as sensitive,
    # while avoiding a broad substring search that could flag unrelated names.
    return [
        column for column in columns
        if any(token in normalized_column_name(column).split("_") for token in sensitive)
    ]


def _infer_type(values: list[str]) -> str:
    non_empty = [value for value in values if value not in (None, "")]
    if not non_empty:
        return "text"
    if sum(parse_numeric_value(value) is not None for value in non_empty) / len(non_empty) >= 0.85:
        return "metric"
    if sum(_is_date_like(value) for value in non_empty) / len(non_empty) >= 0.85:
        return "date"
    return "text"


def _is_date_like(value: object) -> bool:
    """Recognize common date values before an LLM describes the schema.

    This keeps an ISO date column such as ``2026-10-01`` from being presented
    as a generic category.  The deliberately strict all-values ratio above
    avoids interpreting arbitrary identifier-like text as a date.
    """
    text = str(value).strip()
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            datetime.strptime(text, pattern)
            return True
        except ValueError:
            continue
    return False


def normalized_column_name(column: str) -> str:
    turkish_safe = column.translate(str.maketrans({"ı": "i", "İ": "I", "ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G", "ü": "u", "Ü": "U", "ö": "o", "Ö": "O", "ç": "c", "Ç": "C"}))
    normalized = unicodedata.normalize("NFKD", turkish_safe).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")


def profile_dataset(dataset: Dataset) -> dict:
    columns = []
    for column in dataset.columns:
        values = [str(row.get(column, "")) for row in dataset.rows]
        semantic = "identifier" if column.lower().endswith(("id", "no", "_no")) else _infer_type(values)
        columns.append({"name": column, "semantic_type": semantic, "missing": sum(not value for value in values)})
    return {"row_count": len(dataset.rows), "columns": columns, "pii_columns": detect_pii(dataset.columns)}


def parse_csv(filename: str, content: bytes, workspace_id: str) -> Dataset:
    if len(content) > MAX_FILE_BYTES:
        raise TruvenError(ErrorCode.FILE_TOO_LARGE, "Dosya 50 MB varsayılan sınırını aşıyor.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise TruvenError(ErrorCode.ENCODING_ERROR, "CSV UTF-8 olarak güvenle okunamadı.") from exc
    try:
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO(text), dialect=dialect)
        rows = list(reader)
    except (csv.Error, UnicodeError) as exc:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "CSV ayrıştırılamadı.") from exc
    if not reader.fieldnames:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "CSV başlık satırı içermiyor.")
    if len(rows) > MAX_ROWS:
        raise TruvenError(ErrorCode.ROW_LIMIT_EXCEEDED, "CSV satır sınırını aşıyor.")
    return dataset_from_rows(Path(filename).stem, list(reader.fieldnames), rows, workspace_id, content)


def dataset_from_rows(name: str, columns: list[str], rows: list[dict], workspace_id: str, source_content: bytes) -> Dataset:
    return Dataset(
        id=f"ds_{uuid4().hex[:12]}", name=name, workspace_id=workspace_id,
        columns=columns, rows=rows, source_hash=hashlib.sha256(source_content).hexdigest(),
        created_at=datetime.now(timezone.utc).isoformat(), quality_issues=[], changes=[],
    )


def serialize_csv(columns: list[str], rows: list[dict]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def assess_quality(dataset: Dataset) -> list[dict]:
    """Record observable data-quality concerns without changing the source.

    The checks deliberately describe a concern, rather than deciding that a
    value is wrong.  That distinction is important for non-technical users:
    the later cleaning flow can explain the finding and ask for a decision
    where the correct business interpretation is not knowable automatically.
    """
    issues: list[dict] = []
    seen: set[tuple] = set()
    for index, row in enumerate(dataset.rows):
        fingerprint = tuple(row.get(column, "") for column in dataset.columns)
        if fingerprint in seen:
            issues.append({"row": index + 1, "type": "duplicate", "action": "review", "reason_code": "DUPLICATE_RECORD"})
        seen.add(fingerprint)
        for column in dataset.columns:
            if row.get(column, "") == "":
                issues.append({"row": index + 1, "column": column, "type": "missing", "action": "keep_as_is", "reason_code": "MISSING_VALUE"})

    # A column is treated as a metric only when almost all supplied values can
    # be read as numbers. Remaining non-empty values are then worth reviewing;
    # identifiers and free-form text never enter this check.
    for column in dataset.columns:
        non_empty = [(index, row.get(column, "")) for index, row in enumerate(dataset.rows) if str(row.get(column, "")).strip()]
        parsed = [(index, parse_numeric_value(value)) for index, value in non_empty]
        numeric_values = [value for _, value in parsed if value is not None]
        if not non_empty or len(numeric_values) / len(non_empty) < 0.85:
            continue
        for index, value in parsed:
            if value is None:
                issues.append({"row": index + 1, "column": column, "type": "type_mismatch", "action": "review", "reason_code": "TYPE_MISMATCH"})
        if len(numeric_values) < 4:
            continue
        lower, upper = _iqr_bounds(numeric_values)
        for index, value in parsed:
            if value is not None and (value < lower or value > upper):
                issues.append({"row": index + 1, "column": column, "type": "outlier", "action": "review", "reason_code": "OUTLIER_VALUE"})
    dataset.quality_issues = issues
    return issues


def _iqr_bounds(values: list[float]) -> tuple[float, float]:
    """Return conservative Tukey outlier bounds without a statistics package."""
    ordered = sorted(values)

    def percentile(fraction: float) -> float:
        position = (len(ordered) - 1) * fraction
        lower_index = int(position)
        upper_index = min(lower_index + 1, len(ordered) - 1)
        remainder = position - lower_index
        return ordered[lower_index] + (ordered[upper_index] - ordered[lower_index]) * remainder

    first_quartile, third_quartile = percentile(0.25), percentile(0.75)
    spread = third_quartile - first_quartile
    return first_quartile - 1.5 * spread, third_quartile + 1.5 * spread


def clean_dataset(dataset: Dataset) -> Dataset:
    """Create a cleaned projection while preserving the raw Dataset unchanged."""
    duplicates = {issue["row"] for issue in dataset.quality_issues if issue["type"] == "duplicate"}
    projected = len(dataset.rows) - len(duplicates)
    if projected < max(10, int(len(dataset.rows) * 0.10)):
        raise TruvenError(ErrorCode.INSUFFICIENT_DATA, "Temizleme sonrası yeterli geçerli kayıt kalmayacak.")
    cleaned = Dataset(
        id=dataset.id,
        name=dataset.name,
        workspace_id=dataset.workspace_id,
        columns=list(dataset.columns),
        rows=[row.copy() for index, row in enumerate(dataset.rows, start=1) if index not in duplicates],
        source_hash=dataset.source_hash,
        created_at=dataset.created_at,
        quality_issues=list(dataset.quality_issues),
        changes=[],
    )
    metric_columns = {column["name"] for column in profile_dataset(dataset)["columns"] if column["semantic_type"] == "metric"}
    date_columns = {column for column in dataset.columns if _is_date_column(column)}
    normalized_count = 0
    date_normalized_count = 0
    whitespace_normalized_count = 0
    for row in cleaned.rows:
        for column in cleaned.columns:
            value = row.get(column)
            if isinstance(value, str) and value != value.strip():
                row[column] = value.strip()
                whitespace_normalized_count += 1
        for column in metric_columns:
            normalized = _normalized_metric_text(row.get(column))
            if normalized is not None and normalized != row.get(column):
                row[column] = normalized
                normalized_count += 1
        for column in date_columns:
            normalized = _normalized_date_text(row.get(column))
            if normalized is not None and normalized != row.get(column):
                row[column] = normalized
                date_normalized_count += 1
    if duplicates:
        cleaned.changes.append({"type": "duplicate_removed", "count": len(duplicates), "reason_code": "DUPLICATE_RECORD"})
    if normalized_count:
        cleaned.changes.append({"type": "metric_normalized", "count": normalized_count, "reason_code": "METRIC_NORMALIZED"})
    if date_normalized_count:
        cleaned.changes.append({"type": "date_normalized", "count": date_normalized_count, "reason_code": "DATE_NORMALIZED"})
    if whitespace_normalized_count:
        cleaned.changes.append({"type": "whitespace_normalized", "count": whitespace_normalized_count, "reason_code": "WHITESPACE_NORMALIZED"})
    return cleaned


def _normalized_metric_text(value: object) -> Optional[str]:
    if not isinstance(value, str):
        return None
    parsed = parse_numeric_value(value)
    if parsed is None:
        return None
    return format(parsed, ".12g")


def _is_date_column(column: str) -> bool:
    normalized = normalized_column_name(column)
    return any(token in normalized for token in ("date", "tarih", "gun", "day", "month", "ay", "year", "yil"))


def _normalized_date_text(value: object) -> Optional[str]:
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(candidate, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def connection_score(left: Dataset, right: Dataset) -> dict:
    shared = [column for column in left.columns if column in right.columns]
    if not shared:
        return {"status": "NO_CANDIDATE", "confidence": 0, "keys": [], "coverage": 0}
    key = next((column for column in shared if column.lower().endswith(("id", "no"))), shared[0])
    left_values = {row.get(key) for row in left.rows if row.get(key)}
    right_values = {row.get(key) for row in right.rows if row.get(key)}
    coverage = round(100 * len(left_values & right_values) / max(1, len(left_values)), 2)
    confidence = round(min(1.0, 0.35 + coverage / 100 * 0.65), 2)
    return {"status": "AUTO_APPROVED" if confidence >= 0.85 else "REVIEW_REQUIRED", "confidence": confidence, "keys": [key], "coverage": coverage}


def public_dataset(dataset: Dataset) -> dict:
    return asdict(dataset) | {"profile": profile_dataset(dataset)}
