import csv
import io
from dataclasses import dataclass
from typing import Dict, List

from app.core.errors import ErrorCode, TruvenError


@dataclass(frozen=True)
class ParsedCsv:
    encoding: str
    delimiter: str
    headers: List[str]
    rows: List[Dict[str, str]]


def parse_csv_candidate(filename: str, content: bytes) -> ParsedCsv:
    text, encoding = _decode(content)
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    rows = list(reader)
    if not reader.fieldnames:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "CSV başlık satırı içermiyor.")
    return ParsedCsv(
        encoding=encoding,
        delimiter=dialect.delimiter,
        headers=list(reader.fieldnames),
        rows=rows,
    )


def _decode(content: bytes):
    for encoding in ("utf-8-sig", "shift_jis"):
        try:
            return content.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise TruvenError(ErrorCode.ENCODING_ERROR, "CSV encoding’i güvenle belirlenemedi.")
