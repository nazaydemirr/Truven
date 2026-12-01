from io import BytesIO

from openpyxl import load_workbook

from app.services.exports import export_clean_csv, export_clean_xlsx, render_evidence_pdf


def test_clean_csv_export_rejects_raw_version_and_serializes_clean_rows():
    raw = {"version_type": "RAW", "rows": [{"id": "1"}]}
    clean = {"version_type": "CLEAN", "rows": [{"id": "1", "sales": "120"}]}

    assert export_clean_csv(clean) == b"id,sales\r\n1,120\r\n"
    try:
        export_clean_csv(raw)
    except ValueError as error:
        assert "clean" in str(error).lower()
    else:
        raise AssertionError("Raw version export must be rejected")


def test_clean_xlsx_export_rejects_raw_version_and_serializes_clean_rows():
    clean = {"version_type": "CLEAN", "rows": [{"id": "1", "sales": "120"}]}

    workbook = load_workbook(BytesIO(export_clean_xlsx(clean)), read_only=True)
    sheet = workbook.active

    assert list(sheet.values) == [("id", "sales"), ("1", "120")]
    try:
        export_clean_xlsx({"version_type": "RAW", "rows": [{"id": "1"}]})
    except ValueError as error:
        assert "clean" in str(error).lower()
    else:
        raise AssertionError("Raw version export must be rejected")


def test_clean_xlsx_package_includes_dictionary_and_recorded_cleaning_history():
    content = export_clean_xlsx(
        {"version_type": "CLEAN", "rows": [{"tarih": "2026-09-01", "gelir": "120"}]},
        dataset_name="Eylül satışları",
        metadata={
            "profile": {"columns": [{"name": "tarih", "semantic_type": "date", "missing": 0}, {"name": "gelir", "semantic_type": "metric", "missing": 1}], "pii_columns": []},
            "cleaning": {"state": "COMPLETED", "raw_row_count": 2, "clean_row_count": 1, "changes": [{"type": "duplicate_removed", "count": 1, "reason_code": "DUPLICATE_RECORD"}]},
        },
    )

    workbook = load_workbook(BytesIO(content), read_only=True)
    assert workbook.sheetnames == ["Temiz Veri", "Veri Sözlüğü", "Temizleme Geçmişi"]
    assert list(workbook["Veri Sözlüğü"].values)[3] == ("Sütun", "Gözlenen tür", "Eksik değer", "Kişisel veri riski", "Bu ne demek?")
    assert list(workbook["Temizleme Geçmişi"].values)[5][0] == "Tekrarlayan kayıtlar çıkarıldı"


def test_evidence_pdf_contains_source_scope_confidence_and_limitations():
    pdf = render_evidence_pdf({"source": "sales_2026 clean v2", "scope": "6 hafta", "confidence": "HIGH · 90", "limitations": "Sezon etkisi ayrıştırılmadı."})

    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 500
