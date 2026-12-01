import pytest
from app.services.derived_table import approved_table_name, serialize_approved_table


def test_approved_table_name_uses_source_name_and_selected_table_index():
    assert approved_table_name("kampanya raporu", 2) == "kampanya raporu · tablo 2 (doğrulandı)"


def test_approved_table_becomes_a_utf8_csv_artifact_without_source_mutation():
    preview = {"columns": ["id", "amount"], "rows": [{"id": "1", "amount": "120"}]}
    assert serialize_approved_table(preview) == b"id,amount\r\n1,120\r\n"


def test_missing_preview_rows_cannot_create_an_artifact():
    with pytest.raises(ValueError):
        serialize_approved_table({"columns": ["id"], "rows": []})
