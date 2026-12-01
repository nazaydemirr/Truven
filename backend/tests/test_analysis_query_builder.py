from app.analysis.query_builder import run_analysis_query
from app.services.data_engine import parse_csv


def test_query_builder_applies_filter_then_approved_inner_join():
    sales = parse_csv("sales.csv", b"customer_id,sales\n1,10\n2,20\n", "ws_1")
    customers = parse_csv("customers.csv", b"customer_id,segment\n1,A\n2,B\n", "ws_1")

    rows, audit = run_analysis_query(
        dataset=sales,
        related_dataset=customers,
        filters={"customer_id": "2"},
        join={"connection_id": "con_1", "left_dataset_id": sales.id, "right_dataset_id": customers.id, "left_key": "customer_id", "right_key": "customer_id"},
    )

    assert rows == [{"customer_id": "2", "sales": "20", "segment": "B"}]
    assert audit == {
        "query_version": "1",
        "row_count": 1,
        "filters": {"customer_id": "2"},
        "join": {"connection_id": "con_1", "left_dataset_id": sales.id, "right_dataset_id": customers.id, "left_key": "customer_id", "right_key": "customer_id"},
    }
