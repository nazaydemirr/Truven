from app.parsers.csv_parser import parse_csv_candidate
from app.parsers.source_adapter import parse_structured_sources
from app.parsers.pdf_parser import extract_pdf_text
from app.parsers.image_parser import extract_image_text
from app.parsers.xlsx_parser import discover_sheets
from io import BytesIO
from openpyxl import Workbook
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw


def test_shift_jis_csv_is_decoded_and_delimiter_is_discovered():
    content = "顧客ID;売上\nA-1;120\n".encode("shift_jis")

    parsed = parse_csv_candidate("sales.csv", content)

    assert parsed.encoding == "shift_jis"
    assert parsed.delimiter == ";"
    assert parsed.headers == ["顧客ID", "売上"]
    assert parsed.rows == [{"顧客ID": "A-1", "売上": "120"}]


def test_xlsx_sheet_discovery_reports_user_selectable_sheet_candidates():
    workbook = Workbook()
    sales = workbook.active
    sales.title = "Sales"
    sales.append(["id", "sales"])
    sales.append(["A-1", 120])
    workbook.create_sheet("Notes").append(["note"])
    content = BytesIO()
    workbook.save(content)

    sheets = discover_sheets(content.getvalue())

    assert [(sheet.name, sheet.row_count, sheet.column_count) for sheet in sheets] == [("Sales", 2, 2), ("Notes", 1, 1)]


def test_structured_adapter_turns_each_non_empty_xlsx_sheet_into_a_project_dataset():
    workbook = Workbook()
    sales = workbook.active
    sales.title = "Satışlar"
    sales.append(["id", "sales"])
    sales.append(["A-1", 120])
    campaigns = workbook.create_sheet("Kampanyalar")
    campaigns.append(["campaign", "spend"])
    campaigns.append(["Yaz", 45])
    workbook.create_sheet("Boş")
    content = BytesIO()
    workbook.save(content)

    datasets = parse_structured_sources("agustos.xlsx", content.getvalue(), "workspace_1")

    assert [(dataset.name, dataset.columns, dataset.rows) for dataset in datasets] == [
        ("agustos · Satışlar", ["id", "sales"], [{"id": "A-1", "sales": "120"}]),
        ("agustos · Kampanyalar", ["campaign", "spend"], [{"campaign": "Yaz", "spend": "45"}]),
    ]


def test_structured_adapter_turns_a_json_array_into_a_dataset():
    datasets = parse_structured_sources("satışlar.json", b'[{"day": 1, "sales": 120}, {"day": 2, "sales": 140}]', "workspace_1")

    assert len(datasets) == 1
    assert datasets[0].name == "satışlar"
    assert datasets[0].columns == ["day", "sales"]
    assert datasets[0].rows == [{"day": "1", "sales": "120"}, {"day": "2", "sales": "140"}]


def test_pdf_parser_extracts_local_text_with_its_page_number():
    content = BytesIO()
    document = canvas.Canvas(content)
    document.drawString(72, 720, "August sales summary")
    document.save()

    assert extract_pdf_text(content.getvalue()) == [{"page": "1", "text": "August sales summary"}]


def test_pdf_parser_uses_local_ocr_only_for_pages_without_a_text_layer(monkeypatch):
    content = BytesIO()
    document = canvas.Canvas(content)
    document.showPage()
    document.save()
    monkeypatch.setattr("app.parsers.pdf_parser._ocr_empty_pages", lambda _content, pages: {page: "Taranmış müşteri yorumu" for page in pages})

    assert extract_pdf_text(content.getvalue()) == [{"page": "1", "text": "Taranmış müşteri yorumu"}]


def test_image_parser_returns_local_ocr_text_and_image_dimensions(monkeypatch):
    image = Image.new("RGB", (240, 80), "white")
    ImageDraw.Draw(image).text((8, 8), "Sales 120", fill="black")
    content = BytesIO()
    image.save(content, format="PNG")
    monkeypatch.setattr("app.parsers.image_parser.pytesseract.image_to_data", lambda *_args, **_kwargs: {"text": ["Sales", "120"], "conf": [95, 90]})

    extracted = extract_image_text(content.getvalue())

    assert extracted == {"text": "Sales\n120", "lines": ["Sales", "120"], "confidence": 92.5, "width": 240, "height": 80}


def test_image_parser_preserves_wide_visual_gaps_as_table_columns(monkeypatch):
    image = Image.new("RGB", (320, 120), "white")
    content = BytesIO(); image.save(content, format="PNG")
    monkeypatch.setattr("app.parsers.image_parser.pytesseract.image_to_data", lambda *_args, **_kwargs: {
        "text": ["Ürün", "Tutar", "Kalem", "120"], "conf": [96, 96, 95, 95],
        "block_num": [1, 1, 1, 1], "par_num": [1, 1, 1, 1], "line_num": [1, 1, 2, 2],
        "left": [10, 180, 10, 180], "width": [40, 40, 40, 25],
    })

    extracted = extract_image_text(content.getvalue())

    assert extracted["lines"] == ["Ürün\tTutar", "Kalem\t120"]


def test_image_parser_keeps_compact_spreadsheet_columns_separate(monkeypatch):
    """Compact exported screenshots have narrower gaps than presentation tables."""
    image = Image.new("RGB", (240, 100), "white")
    content = BytesIO(); image.save(content, format="PNG")
    monkeypatch.setattr("app.parsers.image_parser.pytesseract.image_to_data", lambda *_args, **_kwargs: {
        "text": ["Tarih", "Gelir", "Eylül", "1200"], "conf": [96, 96, 95, 95],
        "block_num": [1, 1, 1, 1], "par_num": [1, 1, 1, 1], "line_num": [1, 1, 2, 2],
        "left": [10, 75, 10, 75], "width": [38, 30, 38, 28],
    })

    extracted = extract_image_text(content.getvalue())

    assert extracted["lines"] == ["Tarih\tGelir", "Eylül\t1200"]
