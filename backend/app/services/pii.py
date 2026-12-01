import re
from typing import Dict, List

from app.core.errors import ErrorCode, TruvenError

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s()\-]{6,}$")
EMAIL_IN_TEXT_PATTERN = re.compile(r"\b[^@\s]+@[^@\s]+\.[^@\s]+\b")
PHONE_IN_TEXT_PATTERN = re.compile(r"(?<!\w)\+?[0-9][0-9\s()\-]{6,}[0-9](?!\w)")
UNCERTAIN_COLUMN_HINTS = {"kimlik", "identity", "ssn", "passport"}


def prepare_external_payload(rows: List[Dict[str, object]], columns: List[str]) -> Dict[str, object]:
    _fail_on_uncertain_columns(columns)
    masked_rows = []
    for row in rows:
        masked_rows.append({column: _mask_value(row.get(column)) for column in columns})
    return {"rows": masked_rows, "masked": True}


def _fail_on_uncertain_columns(columns: List[str]) -> None:
    for column in columns:
        lowered = column.lower()
        if any(hint in lowered for hint in UNCERTAIN_COLUMN_HINTS):
            raise TruvenError(
                ErrorCode.PII_DETECTION_UNCERTAIN,
                "Hassas olabilecek alan otomatik olarak sınıflandırılamadı.",
            )


def _mask_value(value: object) -> object:
    if not isinstance(value, str):
        return value
    return mask_text(value)


def mask_text(value: str) -> str:
    """Mask whole-cell and embedded contact details before text review/AI use."""
    if EMAIL_PATTERN.match(value):
        return "[PII:EMAIL]"
    if PHONE_PATTERN.match(value):
        return "[PII:PHONE]"
    value = EMAIL_IN_TEXT_PATTERN.sub("[PII:EMAIL]", value)
    return PHONE_IN_TEXT_PATTERN.sub("[PII:PHONE]", value)
