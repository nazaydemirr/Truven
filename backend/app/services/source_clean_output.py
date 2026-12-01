"""Create readable, source-traceable outputs from non-tabular imports.

The source file is never changed.  A visual or document source becomes a
separate, downloadable text table only when it is not a probable table.  A
probable table continues through the explicit table-review path so the system
never silently invents columns from OCR.
"""
from __future__ import annotations

from app.services.data_engine import Dataset
from app.services.extracted_table import extracted_table_candidate


def build_source_clean_output(dataset: Dataset) -> dict:
    is_image = tuple(dataset.columns) == ("image", "text", "confidence")
    is_document = tuple(dataset.columns) == ("page", "text")
    if not (is_image or is_document):
        raise ValueError("Bu çıktı yalnız görsel veya belge kaynaklarından hazırlanabilir.")
    review_rows = _extract_review_records(dataset) if is_image else []
    if review_rows:
        return {
            "name": f"{dataset.name} — yapılandırılmış yorumlar",
            "output_kind": "FEEDBACK_RECORDS",
            "columns": ["kaynak_dosyası", "kaynak_sırası", "kayıt_sırası", "yorum_sahibi", "yorum_tarihi", "yorum", "ocr_güveni"],
            "rows": review_rows,
            "history": {
                "source_name": dataset.name,
                "source_type": "IMAGE",
                "output_kind_label": "Yapılandırılmış müşteri yorumları",
                "raw_item_count": len(dataset.rows),
                "clean_row_count": len(review_rows),
                "changes": [{"type": "review_records_extracted", "count": len(review_rows), "reason_code": "REVIEW_RECORDS_EXTRACTED"}],
            },
        }

    candidate = extracted_table_candidate(dataset)
    if candidate["state"] != "NOT_TABULAR":
        raise ValueError("Bu kaynakta tablo olabilecek bir yapı bulundu. Önce tablo önizlemesini doğrulayın.")

    rows: list[dict[str, str]] = []
    normalized_count = 0
    for source_row in dataset.rows:
        source_position = str(source_row.get("image" if is_image else "page", "1"))
        confidence = str(source_row.get("confidence", "")) if is_image else ""
        for sequence, raw_line in enumerate(str(source_row.get("text", "")).splitlines(), start=1):
            cleaned_line = " ".join(raw_line.split())
            if not cleaned_line:
                continue
            if cleaned_line != raw_line:
                normalized_count += 1
            row = {"kaynak_dosyası": dataset.name, "kaynak_sırası": source_position, "metin_sırası": str(sequence), "metin": cleaned_line}
            if is_image:
                row["ocr_güveni"] = confidence
            rows.append(row)
    if not rows:
        raise ValueError("Bu kaynaktan indirilebilir temiz içerik çıkarılamadı.")

    columns = ["kaynak_dosyası", "kaynak_sırası", "metin_sırası", "metin"] + (["ocr_güveni"] if is_image else [])
    kind = "Yorum ve görsel metin" if is_image else "Belge metni"
    return {
        "name": f"{dataset.name} — okunan metin",
        "output_kind": "FEEDBACK_TEXT" if is_image else "DOCUMENT_TEXT",
        "columns": columns,
        "rows": rows,
        "history": {
            "source_name": dataset.name,
            "source_type": "IMAGE" if is_image else "DOCUMENT",
            "output_kind_label": kind,
            "raw_item_count": len(dataset.rows),
            "clean_row_count": len(rows),
            "changes": ([{"type": "whitespace_normalized", "count": normalized_count, "reason_code": "WHITESPACE_NORMALIZED"}] if normalized_count else []),
        },
    }


def _extract_review_records(dataset: Dataset) -> list[dict[str, str]]:
    """Conservatively turn review-list screenshots into analysis-ready records.

    A record is emitted only when OCR provides both a Turkish date and text
    after it.  Ratings are deliberately omitted: star glyphs are commonly
    misread, and inventing a score would make downstream analysis misleading.
    """
    import re

    date_pattern = re.compile(r"(?P<day>\d{1,2})\s*(?P<month>Ocak|[ŞS]ubat|Mart|Nisan|Mayıs|Mayis|Haziran|Temmuz|A[ğg]ustos|Eylül|Eylul|Ekim|Kasım|Kasim|Aralık|Aralik)\s*(?P<year>20\d{2})", re.IGNORECASE)
    records: list[dict[str, str]] = []
    for source_row in dataset.rows:
        lines = [" ".join(line.split()) for line in str(source_row.get("text", "")).splitlines()]
        current: dict[str, str] | None = None
        for line in lines:
            if not line:
                continue
            match = date_pattern.search(line)
            if match:
                if current and current["yorum"]:
                    records.append(current)
                author = _review_author(line[:match.start()])
                current = {
                    "kaynak_dosyası": dataset.name,
                    "kaynak_sırası": str(source_row.get("image", "1")),
                    "kayıt_sırası": str(len(records) + 1),
                    "yorum_sahibi": author,
                    "yorum_tarihi": _normalized_turkish_date(match),
                    "yorum": "",
                    "ocr_güveni": str(source_row.get("confidence", "")),
                }
            elif current and line.casefold() not in {"by", "en yeni", "müşteri yorumları"}:
                current["yorum"] = " ".join(part for part in [current["yorum"], line] if part).strip()
        if current and current["yorum"]:
            records.append(current)
    return records


def _review_author(raw_header: str) -> str:
    import re

    # OCR often glues initials to the name and inserts star/icon noise after it.
    candidate = re.search(r"[A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğıöşü]+(?:\s+[A-ZÇĞİÖŞÜ]\.)?\.?", raw_header)
    return candidate.group(0) if candidate else "Bilinmiyor"


def _normalized_turkish_date(match) -> str:
    month_names = {
        "ocak": "Ocak", "şubat": "Şubat", "subat": "Şubat", "mart": "Mart", "nisan": "Nisan", "mayıs": "Mayıs", "mayis": "Mayıs",
        "haziran": "Haziran", "temmuz": "Temmuz", "ağustos": "Ağustos", "agustos": "Ağustos", "eylül": "Eylül", "eylul": "Eylül",
        "ekim": "Ekim", "kasım": "Kasım", "kasim": "Kasım", "aralık": "Aralık", "aralik": "Aralık",
    }
    return f"{match.group('day')} {month_names[match.group('month').casefold()]} {match.group('year')}"
