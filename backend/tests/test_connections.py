from app.services.connections import discover_connection


def test_connection_auto_approves_high_coverage_identifier_join_with_explained_measures():
    result = discover_connection(
        {"customer_id": ["c1", "c2", "c3"], "sale": [10, 20, 30]},
        {"customer_id": ["c1", "c2", "c3"], "segment": ["A", "B", "A"]},
    )

    assert result["status"] == "AUTO_APPROVED"
    assert result["coverage"] == 100.0
    assert result["cardinality"] == "ONE_TO_ONE"
    assert result["explanation"]


def test_connection_requires_review_for_same_named_column_with_low_coverage():
    result = discover_connection(
        {"campaign_id": ["a", "b", "c", "d"]},
        {"campaign_id": ["a", "z", "y", "x"]},
    )

    assert result["status"] == "REVIEW_REQUIRED"
    assert result["coverage"] == 25.0
    assert "nedensellik" not in result["explanation"].lower()


def test_connection_matches_semantic_identifier_names_and_explains_its_measures():
    result = discover_connection(
        {"customer_id": ["c1", "c2"], "event_date": ["2026-01-01", "2026-01-02"]},
        {"customer_no": ["c1", "c2"], "event_date": ["2026-01-01", "2026-01-02"]},
    )

    assert result["status"] == "AUTO_APPROVED"
    assert result["key"] == "customer_id"
    assert result["right_key"] == "customer_no"
    assert result["measures"]["semantic"]["score"] == 100.0
    assert result["measures"]["type"]["compatible"] is True
    assert result["measures"]["time_granularity"]["status"] == "MATCHED"


def test_connection_requires_review_when_temporal_granularity_mismatches():
    result = discover_connection(
        {"campaign_id": ["a", "b"], "event_date": ["2026-01-01", "2026-01-02"]},
        {"campaign_id": ["a", "b"], "event_month": ["2026-01", "2026-01"]},
    )

    assert result["coverage"] == 100.0
    assert result["measures"]["time_granularity"]["status"] == "MISMATCH"
    assert result["status"] == "REVIEW_REQUIRED"


def test_connection_selects_the_highest_coverage_candidate_deterministically():
    result = discover_connection(
        {"legacy_id": ["a", "b", "c"], "customer_id": ["c1", "c2", "c3"]},
        {"legacy_id": ["a", "x", "y"], "customer_no": ["c1", "c2", "c3"]},
    )

    assert result["key"] == "customer_id"
    assert result["right_key"] == "customer_no"
    assert result["coverage"] == 100.0
    assert result["status"] == "AUTO_APPROVED"
