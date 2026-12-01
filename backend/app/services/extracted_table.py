"""Project-safe, source-neutral table candidate contract.

This is the common boundary used before a CSV, PDF or image becomes a
user-approved analytical table.  It deliberately exposes only a bounded
preview and provenance-friendly metadata; raw files stay immutable.
"""
from app.services.data_engine import Dataset
from app.services.table_reconstruction import preview_reconstructed_table, preview_reconstructed_tables, table_reconstruction_candidate


def extracted_table_candidate(dataset: Dataset) -> dict:
    is_image = tuple(dataset.columns) == ("image", "text", "confidence")
    is_document = tuple(dataset.columns) == ("page", "text")
    if not (is_image or is_document):
        rows = [{column: row.get(column, "") for column in dataset.columns} for row in dataset.rows[:20]]
        return {
            "state": "READY",
            "reason": "Kaynak zaten sütunlu bir tablo olarak okundu.",
            "columns": list(dataset.columns),
            "rows": rows,
            "column_count": len(dataset.columns),
            "row_count": len(dataset.rows),
            "source_type": "structured",
            "extraction_method": "direct_parse",
        }

    text = "\n".join(str(row.get("text", "")) for row in dataset.rows)
    confidence = None
    if is_image:
        values = [float(str(row.get("confidence", "0")).replace(",", ".")) for row in dataset.rows]
        confidence = sum(values) / len(values) if values else 0.0
    candidate = table_reconstruction_candidate(text, confidence)
    preview = preview_reconstructed_table(text)
    previews = preview_reconstructed_tables(text, confidence)
    return {
        **candidate,
        "columns": preview["columns"],
        "rows": preview["rows"],
        "source_type": "image" if is_image else "pdf",
        "extraction_method": "local_ocr" if is_image else "local_pdf_text",
        "candidate_count": len(previews),
        **({"confidence": round(confidence, 2)} if confidence is not None else {}),
    }
