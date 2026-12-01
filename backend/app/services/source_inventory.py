"""Safe, project-scoped summaries for imported sources.

The inventory deliberately exposes structural metadata only.  It is a
handoff between import and the later cleaning/understanding stages, not a
second data preview: raw cell values and OCR/document text never appear here.
"""
from typing import Optional

from app.services.data_engine import Dataset, profile_dataset
from app.services.extracted_table import extracted_table_candidate
from app.services.source_clean_output import _extract_review_records


def source_inventory_item(dataset: Dataset) -> dict:
    """Return a PII-safe source profile suitable for the project UI."""
    profile = profile_dataset(dataset)
    column_set = tuple(dataset.columns)
    if column_set == ("image", "text", "confidence"):
        confidence = _ocr_confidence(dataset)
        candidate = extracted_table_candidate(dataset)
        has_text = _has_extracted_text(dataset)
        if not has_text:
            source_kind, readiness, readiness_reason = "UNREADABLE", "REVIEW_REQUIRED", "NO_READABLE_CONTENT"
            participation, participation_reason, next_action = "UNAVAILABLE", "Okunabilir içerik bulunamadı.", "Daha net bir görsel yükleyin veya metni içeren asıl dosyayı ekleyin."
        elif _extract_review_records(dataset):
            source_kind, readiness, readiness_reason = "FEEDBACK_IMAGE", "READY", "REVIEW_RECORDS_READY"
            participation, participation_reason, next_action = "ELIGIBLE", "Görselden yorum kayıtları çıkarıldı; her kayıt ayrı değerlendirilir.", "Tüm kaynakları analiz ettiğinizde bu yorumlar diğer görsellerden ayrı olarak değerlendirilir."
        elif candidate["state"] != "NOT_TABULAR":
            source_kind, readiness, readiness_reason = "IMAGE_TABLE", "REVIEW_REQUIRED", "IMAGE_TABLE_VERIFICATION_REQUIRED"
            participation, participation_reason, next_action = "VALIDATION_REQUIRED", "Görselde tablo olabilecek bir yapı bulundu.", "Sütunları önizleyip tabloyu doğrulayın."
        else:
            source_kind, readiness, readiness_reason = "FEEDBACK_IMAGE", "READY", "TEXT_EXTRACTION_READY"
            participation, participation_reason, next_action = "ELIGIBLE", "Görseldeki metin, nitel analiz için kullanılabilir.", "Tüm kaynakları analiz ettiğinizde yorum temaları da değerlendirilir."
        return {
            "id": dataset.id,
            "name": dataset.name,
            "source_type": "IMAGE",
            "source_kind": source_kind,
            "readiness": readiness,
            "readiness_reason": readiness_reason,
            "analysis_participation": participation,
            "participation_reason": participation_reason,
            "next_action": next_action,
            "ocr_confidence": confidence,
            "table_candidate": candidate,
            "summary": {"item_count": len(dataset.rows), "field_count": 0, "quality_issue_count": len(dataset.quality_issues)},
        }
    if column_set == ("page", "text"):
        candidate = extracted_table_candidate(dataset)
        has_text = _has_extracted_text(dataset)
        if not has_text:
            source_kind, readiness, readiness_reason = "UNREADABLE", "REVIEW_REQUIRED", "NO_READABLE_CONTENT"
            participation, participation_reason, next_action = "UNAVAILABLE", "Belgeden okunabilir içerik çıkarılamadı.", "Daha okunaklı veya metin katmanı olan bir PDF yükleyin."
        elif candidate["state"] != "NOT_TABULAR":
            source_kind, readiness, readiness_reason = "DOCUMENT_TABLE", "REVIEW_REQUIRED", "DOCUMENT_TABLE_VERIFICATION_REQUIRED"
            participation, participation_reason, next_action = "VALIDATION_REQUIRED", "Belgede tablo olabilecek bir yapı bulundu.", "Sütunları önizleyip tabloyu doğrulayın."
        else:
            source_kind, readiness, readiness_reason = "DOCUMENT_TEXT", "READY", "TEXT_EXTRACTION_READY"
            participation, participation_reason, next_action = "ELIGIBLE", "Belge metni, nitel analiz için kullanılabilir.", "Tüm kaynakları analiz ettiğinizde belgedeki başlıklar ve temalar değerlendirilir."
        return {
            "id": dataset.id,
            "name": dataset.name,
            "source_type": "DOCUMENT",
            "source_kind": source_kind,
            "readiness": readiness,
            "readiness_reason": readiness_reason,
            "analysis_participation": participation,
            "participation_reason": participation_reason,
            "next_action": next_action,
            "table_candidate": candidate,
            "summary": {"item_count": len(dataset.rows), "field_count": 0, "quality_issue_count": len(dataset.quality_issues)},
        }
    has_rows = bool(dataset.rows)
    return {
        "id": dataset.id,
        "name": dataset.name,
        "source_type": "TABLE",
        "source_kind": "TABLE" if has_rows else "UNREADABLE",
        "readiness": "READY" if has_rows else "REVIEW_REQUIRED",
        "readiness_reason": "TABULAR_PROFILE_READY" if has_rows else "EMPTY_SOURCE",
        "analysis_participation": "ELIGIBLE" if has_rows else "UNAVAILABLE",
        "participation_reason": "Sütunlu kaynak, proje analizine alınabilir." if has_rows else "Kaynakta analiz edilecek kayıt bulunamadı.",
        "next_action": "Tüm kaynakları analiz ettiğinizde bu tablo değerlendirilir." if has_rows else "Başlık ve en az bir veri satırı içeren dosyayı yeniden yükleyin.",
        "summary": {
            "item_count": profile["row_count"],
            "field_count": len(profile["columns"]),
            "quality_issue_count": len(dataset.quality_issues),
        },
    }


def _ocr_confidence(dataset: Dataset) -> Optional[float]:
    values = []
    for row in dataset.rows:
        try:
            values.append(float(str(row.get("confidence", "")).replace(",", ".")))
        except ValueError:
            continue
    return round(sum(values) / len(values), 2) if values else None


def _has_extracted_text(dataset: Dataset) -> bool:
    return any(str(row.get("text", "")).strip() for row in dataset.rows)
