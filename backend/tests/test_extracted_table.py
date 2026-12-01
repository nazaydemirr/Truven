from app.services.data_engine import dataset_from_rows
from app.services.extracted_table import extracted_table_candidate


def test_structured_source_uses_the_shared_table_contract():
    dataset = dataset_from_rows("sales", ["tarih", "tutar"], [{"tarih": "2026-09-01", "tutar": "120"}], "workspace_1", b"fixture")

    candidate = extracted_table_candidate(dataset)

    assert candidate["state"] == "READY"
    assert candidate["columns"] == ["tarih", "tutar"]
    assert candidate["rows"] == [{"tarih": "2026-09-01", "tutar": "120"}]
    assert candidate["source_type"] == "structured"


def test_image_source_keeps_ocr_as_a_reviewable_table_candidate():
    dataset = dataset_from_rows("receipt", ["image", "text", "confidence"], [{"image": "1", "text": "urun;adet\nKalem;2", "confidence": "96"}], "workspace_1", b"fixture")

    candidate = extracted_table_candidate(dataset)

    assert candidate["state"] == "REVIEW_REQUIRED"
    assert candidate["columns"] == ["urun", "adet"]
    assert candidate["rows"] == [{"urun": "Kalem", "adet": "2"}]
    assert candidate["source_type"] == "image"
