from app.services.table_reconstruction import preview_reconstructed_table, preview_reconstructed_tables, table_reconstruction_candidate
from fastapi.testclient import TestClient
from app.main import app
from uuid import uuid4


def test_table_candidate_requires_review_even_with_consistent_rows():
    result = table_reconstruction_candidate("id;amount\n1;120\n2;150", 96)
    assert result == {"state": "REVIEW_REQUIRED", "reason": "Tablo yapısı olası; kaynakla karşılaştırarak kullanıcı doğrulaması gerekir.", "column_count": 2, "row_count": 3}


def test_non_tabular_text_is_never_presented_as_a_table():
    assert table_reconstruction_candidate("Kampanya notları ve satış özeti", 96)["state"] == "NOT_TABULAR"


def test_reconstructed_preview_is_bounded_and_preserves_columns_for_review():
    preview = preview_reconstructed_table("id;amount\n1;120\n2;150")
    assert preview == {"state": "REVIEW_REQUIRED", "columns": ["id", "amount"], "rows": [{"id": "1", "amount": "120"}, {"id": "2", "amount": "150"}]}


def test_pdf_text_keeps_separate_table_blocks_separate():
    tables = preview_reconstructed_tables("Özet\nid;tutar\n1;120\n2;150\nNotlar\nkod;kategori\nP-1;Elektronik\nP-2;Ev")

    assert [(table["columns"], table["row_count"]) for table in tables] == [(["id", "tutar"], 3), (["kod", "kategori"], 3)]
    assert tables[1]["rows"][0] == {"kod": "P-1", "kategori": "Elektronik"}


def test_table_candidate_preview_is_scoped_to_the_selected_project():
    client = TestClient(app); workspace = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace}/companies", json={"name": "C"}).json()
    project = client.post(f"/api/workspaces/{workspace}/companies/{company['id']}/projects", json={"name": "P"}).json()
    # A structured source is explicitly refused: it is not treated as OCR/PDF candidate.
    dataset = client.post(f"/api/imports?workspace_id={workspace}&project_id={project['id']}", files={"file": ("x.csv", b"id,a\n1,2\n", "text/csv")}).json()["dataset"]
    assert client.get(f"/api/workspaces/{workspace}/projects/{project['id']}/datasets/{dataset['id']}/table-candidate/preview").status_code == 409
