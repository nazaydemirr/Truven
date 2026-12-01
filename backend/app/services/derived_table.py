"""Creates an immutable derived CSV artifact from a user-approved table preview."""
import csv
import io


def approved_table_name(source_name: str, candidate_index: int = 1) -> str:
    """Give a derived table a human-readable name without exposing IDs."""
    normalized = source_name.strip() or "Kaynak"
    suffix = "tablo" if candidate_index == 1 else "tablo {0}".format(candidate_index)
    return "{0} · {1} (doğrulandı)".format(normalized, suffix)


def serialize_approved_table(preview: dict) -> bytes:
    columns = preview.get("columns")
    rows = preview.get("rows")
    if not isinstance(columns, list) or not columns or not all(isinstance(column, str) and column.strip() for column in columns):
        raise ValueError("Approved table preview needs columns")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Approved table preview needs rows")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows([{column: row.get(column, "") for column in columns} for row in rows if isinstance(row, dict)])
    return output.getvalue().encode("utf-8")
