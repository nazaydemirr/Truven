"""Safe adapters from supported structured files to Truven datasets."""
import json
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from app.core.errors import ErrorCode, TruvenError
from app.services.data_engine import Dataset, dataset_from_rows, parse_csv
from app.parsers.pdf_parser import extract_pdf_text
from app.parsers.image_parser import extract_image_text


def parse_structured_sources(filename: str, content: bytes, workspace_id: str) -> list[Dataset]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return [parse_csv(filename, content, workspace_id)]
    if suffix == ".json":
        return [_parse_json(filename, content, workspace_id)]
    if suffix == ".xlsx":
        return _parse_xlsx(filename, content, workspace_id)
    if suffix == ".pdf":
        rows = extract_pdf_text(content)
        return [dataset_from_rows(Path(filename).stem, ["page", "text"], rows, workspace_id, content)]
    if suffix in {".png", ".jpg", ".jpeg"}:
        extracted = extract_image_text(content)
        return [dataset_from_rows(Path(filename).stem, ["image", "text", "confidence"], [{"image": "1", "text": extracted["text"], "confidence": str(extracted["confidence"])}], workspace_id, content)]
    raise TruvenError(ErrorCode.UNSUPPORTED_FILE, "Bu kaynak tablo olarak içe aktarılamaz.")


def _parse_json(filename: str, content: bytes, workspace_id: str) -> Dataset:
    try:
        decoded = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "JSON dosyası güvenle okunamadı.") from exc
    records = decoded if isinstance(decoded, list) else [decoded]
    if not records or not all(isinstance(record, dict) for record in records):
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "JSON, nesne veya nesne dizisi içermelidir.")
    columns = list(dict.fromkeys(key for record in records for key in record))
    rows = [{column: _cell_value(record.get(column)) for column in columns} for record in records]
    return dataset_from_rows(Path(filename).stem, columns, rows, workspace_id, content)


def _parse_xlsx(filename: str, content: bytes, workspace_id: str) -> list[Dataset]:
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "Excel çalışma kitabı güvenle okunamadı.") from exc
    if len(workbook.sheetnames) > 15:
        raise TruvenError(ErrorCode.SHEET_LIMIT_EXCEEDED, "Excel sekme sınırını aşıyor.")
    datasets = []
    for sheet in workbook.worksheets:
        values = list(sheet.iter_rows(values_only=True))
        if not values or not any(cell is not None and str(cell).strip() for row in values for cell in row):
            continue
        headers = [_header_value(value, index) for index, value in enumerate(values[0])]
        rows = []
        for row in values[1:]:
            if not any(value is not None and str(value).strip() for value in row):
                continue
            rows.append({header: _cell_value(row[index] if index < len(row) else None) for index, header in enumerate(headers)})
        if rows:
            datasets.append(dataset_from_rows(f"{Path(filename).stem} · {sheet.title}", headers, rows, workspace_id, content))
    if not datasets:
        raise TruvenError(ErrorCode.INSUFFICIENT_DATA, "Excel çalışma kitabında içe aktarılabilir satır bulunamadı.")
    return datasets


def _header_value(value, index: int) -> str:
    text = _cell_value(value).strip()
    return text or f"column_{index + 1}"


def _cell_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)
