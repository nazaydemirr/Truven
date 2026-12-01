from app.services.data_engine import parse_csv, parse_numeric_value, profile_dataset
from app.services.insights import build_insight


def test_numeric_parser_handles_turkish_currency_percent_and_international_values():
    assert parse_numeric_value("1.250,50 TL") == 1250.5
    assert parse_numeric_value("%12,4") == 12.4
    assert parse_numeric_value("1,250.50") == 1250.5
    assert parse_numeric_value("2026-08-21") is None


def test_profile_detects_turkish_formatted_business_numbers_as_metrics():
    dataset = parse_csv(
        "agustos.csv",
        "bolge;satis_tl;iade_orani_yuzde\nMarmara;1.250,50 TL;%4,5\nEge;950,00 TL;%3,2\n".encode(),
        "workspace_1",
    )

    profile = profile_dataset(dataset)

    assert {column["name"]: column["semantic_type"] for column in profile["columns"]} == {
        "bolge": "text", "satis_tl": "metric", "iade_orani_yuzde": "metric"
    }


def test_insight_uses_turkish_sales_metric_and_a_real_category_breakdown():
    dataset = parse_csv(
        "agustos.csv",
        (
            "bolge;satis_tl\n"
            "Marmara;1.250,00 TL\nMarmara;750,00 TL\n"
            "Ege;500,00 TL\nEge;500,00 TL\n"
            "Akdeniz;250,00 TL\nAkdeniz;250,00 TL\n"
            "Marmara;1.000,00 TL\nEge;500,00 TL\n"
            "Marmara;750,00 TL\nAkdeniz;250,00 TL\n"
        ).encode(),
        "workspace_1",
    )

    result = build_insight(dataset)

    assert result["status"] == "VERIFIED"
    assert result["evidence"]["summary"]["metric"] == "satis_tl"
    assert result["evidence"]["summary"]["total"] == 6000.0
    assert result["evidence"]["summary"]["top_segment"] == {"column": "bolge", "value": "Marmara", "total": 3750.0, "share": 62.5}
    assert "Marmara" in result["summary"]
    assert result["evidence"]["trace"]["tool"] == "metric_breakdown.v2"


def test_qualitative_source_publishes_a_distribution_not_a_scope_only_summary():
    dataset = parse_csv(
        "notes.csv",
        "konu;durum\nTeslimat;Gecikme\nTeslimat;Gecikme\nDestek;Tamamlandı\n".encode(),
        "workspace_1",
    )

    result = build_insight(dataset)

    assert result["status"] == "VERIFIED"
    assert result["evidence"]["summary"]["kind"] == "qualitative_distribution"
    assert "kapsam özeti" not in result["title"].lower()


def test_sales_and_profit_data_selects_profitability_instead_of_a_generic_sales_template():
    dataset = parse_csv(
        "profit.csv",
        ("bolge;satis_tl;net_kar_tl\n" + "\n".join(f"{['Marmara', 'Ege'][index % 2]};1000;{120 if index % 2 else 260}" for index in range(12))).encode(),
        "workspace_1",
    )

    result = build_insight(dataset)

    assert result["title"] == "Kârlılık performansı"
    assert result["evidence"]["summary"]["kind"] == "profitability"
    assert result["evidence"]["summary"]["weakest_segment"]["value"] == "Ege"
