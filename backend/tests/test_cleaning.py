import pytest

from app.core.errors import ErrorCode, TruvenError
from app.services.cleaning import propose_cleaning


def test_cleaning_hard_stop_preserves_raw_rows_when_projected_rows_are_too_low():
    raw_rows = [{"id": "1"}] * 99

    with pytest.raises(TruvenError) as error:
        propose_cleaning(raw_rows, duplicate_indexes=set(range(99)))

    assert error.value.code is ErrorCode.INSUFFICIENT_DATA
    assert len(raw_rows) == 99


def test_cleaning_normalizes_unambiguous_numeric_values_without_mutating_raw_rows():
    raw_rows = [{"id": "1", "amount": "1.200,50"}] * 100

    proposal = propose_cleaning(raw_rows, duplicate_indexes=set(), metric_columns={"amount"})

    assert proposal["rows"][0]["amount"] == "1200.50"
    assert raw_rows[0]["amount"] == "1.200,50"
    assert proposal["transformations"] == [{"operation_id": "normalize-metric", "affected_count": 100, "reason_code": "METRIC_NORMALIZED"}]


def test_cleaning_marks_ambiguous_metric_for_review_without_changing_value():
    raw_rows = [{"id": "1", "amount": "1,200"}] * 100

    proposal = propose_cleaning(raw_rows, duplicate_indexes=set(), metric_columns={"amount"})

    assert proposal["rows"][0]["amount"] == "1,200"
    assert proposal["review_items"] == [{"column": "amount", "reason_code": "AMBIGUOUS_METRIC_FORMAT", "affected_count": 100}]
