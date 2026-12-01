from dataclasses import dataclass
from io import BytesIO
from typing import List

from openpyxl import load_workbook

from app.core.errors import ErrorCode, TruvenError


@dataclass(frozen=True)
class SheetCandidate:
    name: str
    row_count: int
    column_count: int


def discover_sheets(content: bytes, max_sheets: int = 15) -> List[SheetCandidate]:
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "Excel çalışma kitabı güvenle okunamadı.") from exc
    if len(workbook.sheetnames) > max_sheets:
        raise TruvenError(ErrorCode.SHEET_LIMIT_EXCEEDED, "Excel sekme sınırını aşıyor.")
    return [
        SheetCandidate(name=sheet.title, row_count=sheet.max_row, column_count=sheet.max_column)
        for sheet in workbook.worksheets
    ]
