import pytest

from app.services.cleaning_execution import execute_cleaning_plan
from app.services.data_engine import parse_csv


def source_dataset():
    return parse_csv("sales.csv", b"id,tarih,tutar\n1,01.08.2026,1200\n2,02.08.2026,1200\n2,02.08.2026,1200\n3,03.08.2026,900\n4,04.08.2026,800\n5,05.08.2026,700\n6,06.08.2026,600\n7,07.08.2026,500\n8,08.08.2026,400\n9,09.08.2026,300\n10,10.08.2026,200\n", "ws_1")


def test_cleaning_execution_creates_serialized_projection_and_history_without_mutating_source():
    dataset = source_dataset()
    result = execute_cleaning_plan(dataset, {"steps": [
        {"field": "tarih", "action": "normalize_date", "approval_required": False},
        {"field": "tutar", "action": "normalize_metric", "approval_required": False},
    ]})

    assert len(result["rows"]) == 10
    assert len(dataset.rows) == 11
    assert result["history"]["raw_row_count"] == 11
    assert any(change["type"] == "duplicate_removed" for change in result["history"]["changes"])
    assert result["content"].startswith(b"id,tarih,tutar")


def test_cleaning_execution_rejects_unknown_fields_or_actions():
    with pytest.raises(ValueError, match="izin verilmeyen"):
        execute_cleaning_plan(source_dataset(), {"steps": [{"field": "email", "action": "delete_all"}]})
