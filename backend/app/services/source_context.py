"""Find narrowly-defined, non-causal context shared by two project sources."""
from app.services.data_engine import Dataset, normalized_column_name
from app.services.data_understanding import safe_profile


_CONTEXT_TOKENS = {"tarih", "date", "ay", "month", "bolge", "region", "kategori", "category", "kanal", "channel", "durum", "status", "urun", "product"}


def confirmed_source_context(left: Dataset, right: Dataset) -> list[dict]:
    """Return only a high-coverage shared time/category context.

    This does not join rows or relate an outcome to a text theme. It merely
    says that two independent sources can be viewed through the same known
    time or category lens.
    """
    left_fields = {field["name"]: field for field in safe_profile(left)["fields"] if not field["pii_risk"]}
    right_fields = {field["name"]: field for field in safe_profile(right)["fields"] if not field["pii_risk"]}
    candidates = []
    for left_name, left_field in left_fields.items():
        for right_name, right_field in right_fields.items():
            normalized = normalized_column_name(left_name)
            tokens = set(normalized.split("_"))
            if normalized != normalized_column_name(right_name) or not tokens.intersection(_CONTEXT_TOKENS):
                continue
            if left_field["observed_type"] != right_field["observed_type"]:
                continue
            left_values = {str(row.get(left_name, "")).strip() for row in left.rows if str(row.get(left_name, "")).strip()}
            right_values = {str(row.get(right_name, "")).strip() for row in right.rows if str(row.get(right_name, "")).strip()}
            if not left_values or not right_values:
                continue
            overlap = left_values.intersection(right_values)
            coverage = round(100 * min(len(overlap) / len(left_values), len(overlap) / len(right_values)), 2)
            if coverage >= 85:
                candidates.append({"left_field": left_name, "right_field": right_name, "coverage": coverage})
    return candidates
