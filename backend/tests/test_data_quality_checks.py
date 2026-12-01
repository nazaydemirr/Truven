from app.services.data_engine import assess_quality, parse_csv


def test_quality_checks_find_duplicates_missing_type_mismatches_and_outliers():
    content = b"amount,region\n10,A\n11,B\n12,C\n13,D\n999,Z\nbroken,Y\n,\n13,D\n"
    dataset = parse_csv("quality.csv", content, "workspace_1")

    issues = assess_quality(dataset)

    assert any(issue["reason_code"] == "DUPLICATE_RECORD" for issue in issues)
    assert any(issue["reason_code"] == "MISSING_VALUE" for issue in issues)
    assert any(issue["reason_code"] == "TYPE_MISMATCH" and issue["column"] == "amount" for issue in issues)
    assert any(issue["reason_code"] == "OUTLIER_VALUE" and issue["column"] == "amount" for issue in issues)


def test_quality_checks_do_not_treat_free_text_as_a_type_mismatch():
    dataset = parse_csv("notes.csv", b"note\nmerhaba\ngorusme bekliyor\nyeni kampanya\n", "workspace_1")

    assert not assess_quality(dataset)
