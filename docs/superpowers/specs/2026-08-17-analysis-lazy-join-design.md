# Deterministic Analysis Lazy Join Design

## Goal

Execute the already-audited, approved dataset join physically before deterministic analysis tools run, while preserving a reproducible query description for each tool run.

## Chosen approach

Add DuckDB as a backend dependency and introduce a narrow analysis query-builder module. It receives in-memory dataset rows, exact-match filters, and an approved connection context. It creates registered temporary relations, applies the filters to the analysed dataset, and optionally performs an inner equality join using only the candidate's recorded keys.

DuckDB is selected over Polars because the generated SQL provides a compact, inspectable representation of the filter and join scope already required by T06.2.

## Data flow

1. The API validates project, dataset, filters, and optional approved connection before creating a job.
2. The query builder registers both datasets in an isolated in-memory DuckDB connection.
3. It applies exact-match parameterised predicates to the selected dataset.
4. With a connection, it performs an inner join on the recorded left/right keys. The selected dataset remains the left relation when it is the candidate's left dataset; otherwise the relation order is reversed.
5. It returns result rows plus an audit object containing query version, row count, filters, and the recorded join context. No caller-provided SQL, identifiers, or join predicates are executed.
6. `analysis_columns` converts the resulting rows to numeric/categorical tool inputs. `execute_and_record` stores query audit with the existing hypothesis and tool arguments.

## Error handling and scope

- Unknown filter columns return HTTP 422 before job creation.
- A connection outside the project, unrelated to the selected dataset, or not approved returns 404/422 before job creation.
- A join yielding zero rows is valid: tools receive empty columns and produce no plan; the persisted audit records zero rows.
- The join is technical evidence only and never creates a causal claim.

## Testing

- Unit test: same rows, filters, and approved join produce identical rows and audit SQL/parameters.
- API test: analysing a left dataset through an approved connection uses the right dataset field for a group-mean plan and records join query audit.
- API test: a filter is applied before the join and changes the audited row count.
- Full backend regression remains the acceptance gate.

## Non-goals

- Arbitrary SQL, user-supplied join keys, outer joins, aggregation, multi-way joins, and materialising joined datasets are excluded.
