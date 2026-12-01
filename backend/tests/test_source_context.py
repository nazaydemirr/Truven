from app.services.data_engine import dataset_from_rows
from app.services.source_context import confirmed_source_context


def test_confirms_only_high_coverage_shared_category_context():
    sales = dataset_from_rows("Satış", ["kategori", "gelir"], [{"kategori": "A", "gelir": "10"}, {"kategori": "B", "gelir": "20"}], "ws", b"sales")
    comments = dataset_from_rows("Yorum", ["kategori", "yorum"], [{"kategori": "A", "yorum": "iyi"}, {"kategori": "B", "yorum": "gecikti"}], "ws", b"comments")

    assert confirmed_source_context(sales, comments) == [{"left_field": "kategori", "right_field": "kategori", "coverage": 100.0}]


def test_does_not_confirm_low_coverage_or_generic_text_as_shared_context():
    sales = dataset_from_rows("Satış", ["kategori", "gelir"], [{"kategori": "A", "gelir": "10"}, {"kategori": "B", "gelir": "20"}], "ws", b"sales")
    comments = dataset_from_rows("Yorum", ["kategori", "yorum"], [{"kategori": "A", "yorum": "iyi"}, {"kategori": "C", "yorum": "gecikti"}], "ws", b"comments")

    assert confirmed_source_context(sales, comments) == []
