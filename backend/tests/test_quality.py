from app.services.quality import assess_quality_issues


def test_quality_issues_include_reason_code_and_review_proposal_for_duplicates():
    issues = assess_quality_issues(
        [{"id": "A-1", "amount": "120"}, {"id": "A-1", "amount": "120"}, {"id": "B-2", "amount": ""}],
        ["id", "amount"],
    )

    duplicate = next(issue for issue in issues if issue["reason_code"] == "DUPLICATE_RECORD")
    missing = next(issue for issue in issues if issue["reason_code"] == "MISSING_VALUE")

    assert duplicate["proposed_action"] == "review"
    assert duplicate["row"] == 2
    assert missing["proposed_action"] == "keep_as_is"


def test_invalid_metric_value_requires_review_instead_of_silent_coercion():
    issues = assess_quality_issues(
        [{"id": "A-1", "amount": "one hundred"}],
        ["id", "amount"],
        expected_types={"amount": "metric"},
    )

    assert issues == [{"row": 1, "column": "amount", "reason_code": "INVALID_METRIC", "proposed_action": "review"}]
