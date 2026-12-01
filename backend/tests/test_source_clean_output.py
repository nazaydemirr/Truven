from app.services.data_engine import Dataset
from app.services.exports import export_source_clean_csv, export_source_clean_xlsx
from app.services.source_clean_output import build_source_clean_output


def dataset(columns, rows):
    return Dataset(id="source_1", name="Müşteri yorumları", workspace_id="workspace_1", columns=columns, rows=rows, source_hash="hash", created_at="now", quality_issues=[], changes=[])


def test_image_feedback_becomes_a_source_traceable_clean_text_output():
    output = build_source_clean_output(dataset(
        ["image", "text", "confidence"],
        [{"image": "1", "text": "  Teslimat yavaştı. \n Destek yardımcıydı. ", "confidence": "91.5"}],
    ))

    assert output["name"] == "Müşteri yorumları — okunan metin"
    assert output["columns"] == ["kaynak_dosyası", "kaynak_sırası", "metin_sırası", "metin", "ocr_güveni"]
    assert output["rows"] == [
        {"kaynak_dosyası": "Müşteri yorumları", "kaynak_sırası": "1", "metin_sırası": "1", "metin": "Teslimat yavaştı.", "ocr_güveni": "91.5"},
        {"kaynak_dosyası": "Müşteri yorumları", "kaynak_sırası": "1", "metin_sırası": "2", "metin": "Destek yardımcıydı.", "ocr_güveni": "91.5"},
    ]
    assert output["history"]["changes"] == [{"type": "whitespace_normalized", "count": 2, "reason_code": "WHITESPACE_NORMALIZED"}]
    assert b"Teslimat yava" in export_source_clean_csv(output["columns"], output["rows"])
    assert export_source_clean_xlsx(output["columns"], output["rows"], output["history"]).startswith(b"PK")


def test_probable_table_is_not_silently_converted_to_text_output():
    table_image = dataset(["image", "text", "confidence"], [{"image": "1", "text": "ay,satış\nEylül,120", "confidence": "95"}])
    try:
        build_source_clean_output(table_image)
    except ValueError as error:
        assert "tablo" in str(error).lower()
    else:
        raise AssertionError("Tablo adayı doğrulama olmadan metin çıktısına dönüşmemelidir")


def test_review_screenshot_becomes_structured_records_when_dates_and_comments_are_readable():
    output = build_source_clean_output(dataset(
        ["image", "text", "confidence"],
        [{"image": "1", "text": "Müşteri Yorumları (1.248)\nAyça P. ★★★★★ 3Agustos 2026\nAmericano çok iyiydi.\nTatlı ezilmeden gelmiş.\nEmre C. ★★★★ 1 Ağustos 2026\nMocha lezzetliydi, brownie de tazeydi.", "confidence": "88.4"}],
    ))

    assert output["output_kind"] == "FEEDBACK_RECORDS"
    assert output["columns"] == ["kaynak_dosyası", "kaynak_sırası", "kayıt_sırası", "yorum_sahibi", "yorum_tarihi", "yorum", "ocr_güveni"]
    assert output["rows"] == [
        {"kaynak_dosyası": "Müşteri yorumları", "kaynak_sırası": "1", "kayıt_sırası": "1", "yorum_sahibi": "Ayça P.", "yorum_tarihi": "3 Ağustos 2026", "yorum": "Americano çok iyiydi. Tatlı ezilmeden gelmiş.", "ocr_güveni": "88.4"},
        {"kaynak_dosyası": "Müşteri yorumları", "kaynak_sırası": "1", "kayıt_sırası": "2", "yorum_sahibi": "Emre C.", "yorum_tarihi": "1 Ağustos 2026", "yorum": "Mocha lezzetliydi, brownie de tazeydi.", "ocr_güveni": "88.4"},
    ]


def test_two_ocr_lines_of_comments_are_not_mistaken_for_a_table():
    output = build_source_clean_output(dataset(
        ["image", "text", "confidence"],
        [{"image": "1", "text": "Soğuk kahve tam kıvamındaydı\tcheesecake de çok tazeydi\nPaketleme özenliydi\ttekrar söylerim.", "confidence": "71"}],
    ))

    assert output["output_kind"] == "FEEDBACK_TEXT"
    assert len(output["rows"]) == 2
