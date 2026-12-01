"""Conservative eligibility check for text/OCR table reconstruction.

This never creates a dataset or joins it: it only reports whether a human can
review a structurally plausible tabular extraction.
"""
def table_reconstruction_candidate(text: str, confidence=None) -> dict:
    previews = preview_reconstructed_tables(text, confidence)
    if not previews:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not any(mark in line for mark in (";", "\t", ",", "|") for line in lines):
            return {"state": "NOT_TABULAR", "reason": "Yinelenen sütun ayıracı bulunamadı."}
        return {"state": "NOT_TABULAR", "reason": "Satırlar tutarlı sütun yapısı göstermiyor."}
    preview = previews[0]
    if confidence is not None and confidence < 85:
        return {"state": "REVIEW_REQUIRED", "reason": "Tablo yapısı olası ancak OCR güveni düşük.", "column_count": len(preview["columns"]), "row_count": preview["row_count"]}
    return {"state": "REVIEW_REQUIRED", "reason": "Tablo yapısı olası; kaynakla karşılaştırarak kullanıcı doğrulaması gerekir.", "column_count": len(preview["columns"]), "row_count": preview["row_count"]}


def preview_reconstructed_table(text: str) -> dict:
    """Return a bounded review preview only for consistently delimited text."""
    previews = preview_reconstructed_tables(text)
    if not previews:
        return {"state": "NOT_AVAILABLE", "columns": [], "rows": []}
    preview = previews[0]
    return {"state": "REVIEW_REQUIRED", "columns": preview["columns"], "rows": preview["rows"]}


def preview_reconstructed_tables(text: str, confidence=None) -> list[dict]:
    """Find distinct, contiguous table blocks in PDF/OCR text.

    PDF pages commonly contain prose before, between and after tables.  Each
    consistent block is kept separate so unrelated tables cannot be silently
    fused into a false wide table.
    """
    blocks: list[tuple[str, list[str]]] = []
    current_delimiter = None
    current_lines: list[str] = []

    def commit() -> None:
        nonlocal current_delimiter, current_lines
        if current_delimiter and len(current_lines) >= 2:
            widths = [len(line.split(current_delimiter)) for line in current_lines]
            # OCR can place tabs between visually separated parts of a
            # sentence.  A two-line block is a table only when its first row
            # looks like compact field names; otherwise customer comments can
            # be incorrectly held back for manual table verification.
            has_consistent_columns = len(set(widths)) == 1 and widths[0] >= 2
            has_enough_rows = len(current_lines) >= 3
            has_compact_header = _looks_like_compact_header(current_lines[0], current_delimiter)
            if has_consistent_columns and (has_enough_rows or has_compact_header):
                blocks.append((current_delimiter, current_lines))
        current_delimiter, current_lines = None, []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        delimiter = next((mark for mark in (";", "\t", "|", ",") if mark in line), None)
        if not line or delimiter is None:
            commit()
        elif current_delimiter in (None, delimiter):
            current_delimiter = delimiter
            current_lines.append(line)
        else:
            commit()
            current_delimiter, current_lines = delimiter, [line]
    commit()

    previews = []
    for index, (delimiter, lines) in enumerate(blocks, start=1):
        records = [[cell.strip() for cell in line.split(delimiter)] for line in lines]
        headers = records[0]
        previews.append({"index": index, "columns": headers, "rows": [dict(zip(headers, row)) for row in records[1:21]], "row_count": len(records)})
    return previews


def _looks_like_compact_header(line: str, delimiter: str) -> bool:
    cells = [cell.strip() for cell in line.split(delimiter)]
    return bool(cells) and all(0 < len(cell) <= 24 and len(cell.split()) <= 3 and not cell.endswith((".", "!", "?")) for cell in cells)
