"""Restricted DuckDB execution for deterministic analysis row scopes."""

import duckdb


def _quote(identifier: str) -> str:
    return '"{0}"'.format(identifier.replace('"', '""'))


def _register(connection, name: str, dataset) -> None:
    definitions = ["{0} VARCHAR".format(_quote(column)) for column in dataset.columns]
    connection.execute("CREATE TABLE {0} ({1})".format(_quote(name), ", ".join(definitions)))
    if dataset.rows:
        statement = "INSERT INTO {0} VALUES ({1})".format(_quote(name), ", ".join("?" for _ in dataset.columns))
        connection.executemany(statement, [tuple(str(row.get(column, "")) for column in dataset.columns) for row in dataset.rows])


def run_analysis_query(dataset, related_dataset=None, filters=None, join=None):
    """Return exact-filtered, optionally joined rows and an inspectable scope audit."""
    filters = filters or {}
    if set(filters) - set(dataset.columns):
        raise ValueError("Unknown filter columns")
    connection = duckdb.connect(":memory:")
    try:
        _register(connection, "base", dataset)
        predicates = ["base.{0} = ?".format(_quote(column)) for column in sorted(filters)]
        parameters = [filters[column] for column in sorted(filters)]
        output_columns = list(dataset.columns)
        select = ["base.{0} AS {0}".format(_quote(column)) for column in output_columns]
        from_clause = "base"
        if join:
            _register(connection, "related", related_dataset)
            related_columns = [column for column in related_dataset.columns if column not in output_columns]
            select.extend("related.{0} AS {0}".format(_quote(column)) for column in related_columns)
            output_columns.extend(related_columns)
            base_key, related_key = (join["left_key"], join["right_key"]) if dataset.id == join["left_dataset_id"] else (join["right_key"], join["left_key"])
            from_clause += " INNER JOIN related ON base.{0} = related.{1}".format(_quote(base_key), _quote(related_key))
        query = "SELECT {0} FROM {1}".format(", ".join(select), from_clause)
        if predicates:
            query += " WHERE " + " AND ".join(predicates)
        query += " ORDER BY " + ", ".join("base.{0}".format(_quote(column)) for column in dataset.columns)
        rows = [dict(zip(output_columns, values)) for values in connection.execute(query, parameters).fetchall()]
    finally:
        connection.close()
    return rows, {"query_version": "1", "row_count": len(rows), "filters": dict(filters), "join": join}
