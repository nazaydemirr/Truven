from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import Workbook
from PIL import Image
from reportlab.pdfgen import canvas

from app.main import app
from app.services.data_engine import Dataset
from app.services.source_inventory import source_inventory_item


def make_xlsx() -> bytes:
    workbook = Workbook()
    workbook.active.title = "Satışlar"
    workbook.active.append(["day", "sales"])
    workbook.active.append([1, 120])
    content = BytesIO()
    workbook.save(content)
    return content.getvalue()


def make_pdf() -> bytes:
    content = BytesIO()
    document = canvas.Canvas(content)
    document.drawString(72, 720, "Ağustos satış özeti")
    document.save()
    return content.getvalue()


def make_image() -> bytes:
    content = BytesIO()
    Image.new("RGB", (120, 60), "white").save(content, format="PNG")
    return content.getvalue()


def test_each_supported_source_stays_in_its_project_and_has_a_safe_preview(monkeypatch):
    monkeypatch.setattr(
        "app.parsers.image_parser.pytesseract.image_to_data",
        lambda *_args, **_kwargs: {"text": ["Sales", "120"], "conf": [96, 94]},
    )
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    active_project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Ağustos analizi"},
    ).json()
    empty_project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Eylül analizi"},
    ).json()

    sources = [
        ("sales.csv", b"day,sales\n1,120\n", "text/csv"),
        ("sales.xlsx", make_xlsx(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("sales.json", b'[{"day": 1, "sales": 120}]', "application/json"),
        ("summary.pdf", make_pdf(), "application/pdf"),
        ("store.png", make_image(), "image/png"),
    ]
    imported = []
    for filename, content, media_type in sources:
        response = client.post(
            f"/api/imports?workspace_id={workspace_id}&project_id={active_project['id']}",
            files={"file": (filename, content, media_type)},
        )
        assert response.status_code == 200
        imported.extend(response.json()["datasets"])

    active_items = client.get(f"/api/workspaces/{workspace_id}/projects/{active_project['id']}/datasets").json()["items"]
    empty_items = client.get(f"/api/workspaces/{workspace_id}/projects/{empty_project['id']}/datasets").json()["items"]
    assert len(active_items) == 5
    assert empty_items == []

    previews = {
        item["name"]: client.get(
            f"/api/workspaces/{workspace_id}/projects/{active_project['id']}/datasets/{item['id']}/preview"
        ).json()
        for item in imported
    }
    assert previews["summary"]["columns"] == ["page", "text"]
    assert previews["store"]["columns"] == ["image", "text", "confidence"]
    assert previews["store"]["rows"][0]["text"] == "Sales\n120"

    foreign_preview = client.get(
        f"/api/workspaces/{workspace_id}/projects/{empty_project['id']}/datasets/{imported[0]['id']}/preview"
    )
    assert foreign_preview.status_code == 404


def test_source_inventory_is_project_scoped_and_never_leaks_extracted_text(monkeypatch):
    monkeypatch.setattr(
        "app.parsers.image_parser.pytesseract.image_to_data",
        lambda *_args, **_kwargs: {"text": ["Confidential", "120"], "conf": [96, 94]},
    )
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    active = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()
    other = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    for filename, content, media_type in [
        ("sales.csv", b"day,sales\n1,120\n", "text/csv"),
        ("store.png", make_image(), "image/png"),
    ]:
        response = client.post(
            f"/api/imports?workspace_id={workspace_id}&project_id={active['id']}",
            files={"file": (filename, content, media_type)},
        )
        assert response.status_code == 200

    inventory = client.get(f"/api/workspaces/{workspace_id}/projects/{active['id']}/source-inventory")
    assert inventory.status_code == 200
    assert len(inventory.json()["items"]) == 2
    table = next(item for item in inventory.json()["items"] if item["source_type"] == "TABLE")
    image = next(item for item in inventory.json()["items"] if item["source_type"] == "IMAGE")
    assert table["readiness"] == "READY"
    assert table["summary"] == {"item_count": 1, "field_count": 2, "quality_issue_count": 0}
    assert image["source_kind"] == "FEEDBACK_IMAGE"
    assert image["readiness"] == "READY"
    assert image["analysis_participation"] == "ELIGIBLE"
    assert image["next_action"] == "Tüm kaynakları analiz ettiğinizde yorum temaları da değerlendirilir."
    assert image["ocr_confidence"] == 95.0
    assert "text" not in image
    assert "Confidential" not in str(inventory.json())
    assert client.get(f"/api/workspaces/{workspace_id}/projects/{other['id']}/source-inventory").json()["items"] == []


def test_image_source_cannot_be_auto_joined_with_a_tabular_source(monkeypatch):
    monkeypatch.setattr("app.parsers.image_parser.pytesseract.image_to_data", lambda *_args, **_kwargs: {"text": ["Sales"], "conf": [95]})
    client = TestClient(app); workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Test"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "P"}).json()
    table = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("table.csv", b"id,sales\n1,10\n", "text/csv")}).json()["dataset"]
    image = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("image.png", make_image(), "image/png")}).json()["dataset"]
    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections", json={"left_dataset_id": table["id"], "right_dataset_id": image["id"]})
    assert response.status_code == 409


def test_source_inventory_explains_every_source_participation_without_exposing_content():
    def source(name, columns, rows):
        return Dataset(id=name, name=name, workspace_id="workspace", columns=columns, rows=rows, source_hash="hash", created_at="now", quality_issues=[], changes=[])

    items = [
        source_inventory_item(source("sales", ["month", "sales"], [{"month": "Eylül", "sales": "120"}])),
        source_inventory_item(source("comments", ["image", "text", "confidence"], [{"image": "1", "text": "Servis çok yavaş", "confidence": "96"}])),
        source_inventory_item(source("table-image", ["image", "text", "confidence"], [{"image": "1", "text": "month,sales\nEylül,120", "confidence": "96"}])),
        source_inventory_item(source("notes", ["page", "text"], [{"page": "1", "text": "Müşteriler teslimatı yavaş buluyor."}])),
        source_inventory_item(source("table-pdf", ["page", "text"], [{"page": "1", "text": "month,sales\nEylül,120"}])),
        source_inventory_item(source("unreadable", ["image", "text", "confidence"], [{"image": "1", "text": "", "confidence": "20"}])),
    ]

    assert [(item["source_kind"], item["analysis_participation"]) for item in items] == [
        ("TABLE", "ELIGIBLE"),
        ("FEEDBACK_IMAGE", "ELIGIBLE"),
        ("IMAGE_TABLE", "VALIDATION_REQUIRED"),
        ("DOCUMENT_TEXT", "ELIGIBLE"),
        ("DOCUMENT_TABLE", "VALIDATION_REQUIRED"),
        ("UNREADABLE", "UNAVAILABLE"),
    ]
    assert all("text" not in item for item in items)
    assert all(item["next_action"] for item in items)


def test_review_screenshot_overrides_a_false_ocr_table_candidate():
    source = Dataset(
        id="reviews", name="reviews", workspace_id="workspace", columns=["image", "text", "confidence"],
        rows=[{"image": "1", "text": "Ayça P. ★★★★★ 3Agustos 2026\nKahve çok iyiydi.\nEmre C. ★★★★ 1 Ağustos 2026\nTatlı tazeydi.", "confidence": "70"}],
        source_hash="hash", created_at="now", quality_issues=[], changes=[],
    )

    item = source_inventory_item(source)

    assert item["source_kind"] == "FEEDBACK_IMAGE"
    assert item["analysis_participation"] == "ELIGIBLE"


def test_feedback_image_clean_output_can_be_exported_and_downloaded(monkeypatch):
    monkeypatch.setattr(
        "app.parsers.image_parser.pytesseract.image_to_data",
        lambda *_args, **_kwargs: {"text": ["Teslimat", "yavaştı", "Destek", "iyiydi"], "conf": [96, 96, 94, 94]},
    )
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Demo"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Yorum analizi"}).json()
    source = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("yorumlar.png", make_image(), "image/png")},
    ).json()["dataset"]

    preview = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{source['id']}/source-clean-output")
    assert preview.status_code == 200
    assert preview.json()["output_kind"] == "FEEDBACK_TEXT"
    assert preview.json()["columns"][-1] == "ocr_güveni"
    assert preview.json()["row_count"] == 4

    created = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{source['id']}/source-clean-output/exports/XLSX",
        json={"name": "Müşteri yorumları temiz çıktı"},
    )
    assert created.status_code == 201
    artifact = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{created.json()['id']}/download")
    assert artifact.status_code == 200
    assert artifact.content.startswith(b"PK")

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{source['id']}/source-clean-output/exports/CSV/jobs",
        json={"name": "Müşteri yorumları temiz CSV"},
    )
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{source['id']}/source-clean-output/exports/CSV/jobs/{started.json()['id']}")
    assert started.status_code == 202
    assert started.json()["current_step"] == "source-output-export-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "source-output-export-complete"
    csv_artifact = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{current.json()['result']['id']}/download")
    assert csv_artifact.status_code == 200
    assert b"Teslimat" in csv_artifact.content
