# Deterministic Analysis Lazy Join Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run approved project connection joins in DuckDB before deterministic analysis and retain a reproducible query audit with every tool run.

**Architecture:** A focused `query_builder` owns parameterised filtering and approved inner joins in an isolated in-memory DuckDB connection. The API validates request scope, invokes the builder before job creation, converts returned rows into existing analysis columns, and adds the builder audit to the existing tool-run arguments.

**Tech Stack:** Python 3.11+, DuckDB, FastAPI, pytest.

## Global Constraints

- Use only exact-match filters and recorded connection keys; never execute caller-provided SQL.
- Permit only approved, project-scoped connection candidates that contain the analysed dataset.
- Preserve deterministic row ordering and audit metadata for identical input.
- Empty join output is valid and creates zero tool runs; it is not an exception.

---

### Task 1: Deterministic DuckDB query builder

**Files:**
- Modify: `backend/pyproject.toml`
- Create: `backend/app/analysis/query_builder.py`
- Test: `backend/tests/test_analysis_query_builder.py`

**Interfaces:**
- Produces: `run_analysis_query(dataset, related_dataset=None, filters=None, join=None) -> tuple[list[dict], dict]`.
- `join` uses `{left_dataset_id, right_dataset_id, left_key, right_key, connection_id}`.

- [ ] **Step 1: Write the failing test**

```python
def test_query_builder_applies_parameterised_filter_then_approved_inner_join():
    rows, audit = run_analysis_query(
        dataset=Dataset("sales", ["customer_id", "sales"], [{"customer_id": "1", "sales": "10"}, {"customer_id": "2", "sales": "20"}]),
        related_dataset=Dataset("customers", ["customer_id", "segment"], [{"customer_id": "1", "segment": "A"}, {"customer_id": "2", "segment": "B"}]),
        filters={"customer_id": "2"},
        join={"connection_id": "con_1", "left_dataset_id": "sales", "right_dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id"},
    )
    assert rows == [{"customer_id": "2", "sales": "20", "segment": "B"}]
    assert audit == {"query_version": "1", "row_count": 1, "filters": {"customer_id": "2"}, "join": {"connection_id": "con_1", "left_dataset_id": "sales", "right_dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id"}}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_analysis_query_builder.py -q`

Expected: FAIL because `app.analysis.query_builder` does not exist.

- [ ] **Step 3: Write minimal implementation**

Add `duckdb>=1.1,<2` to dependencies. Register dataset rows as DuckDB relations, use generated quoted identifiers plus `?` values for filters, execute only an inner equality join based on `join`, and return ordered dictionaries plus audit fields above.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_analysis_query_builder.py -q`

Expected: PASS.

### Task 2: Integrate query audit with project analysis

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_company_projects.py`

**Interfaces:**
- Consumes: `run_analysis_query` from Task 1.
- Produces: tool-run `arguments["query"]` with query version, row count, filters, and optional join.

- [ ] **Step 1: Write the failing test**

```python
def test_project_analysis_uses_approved_join_rows_and_records_query_audit():
    response = client.post(analysis_url, json={"connection_id": approved_connection_id})
    assert response.json()["tool_runs"][-1]["tool_name"] == "group_mean.v1"
    assert response.json()["tool_runs"][0]["arguments"]["query"]["row_count"] == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_company_projects.py::test_project_analysis_uses_approved_join_rows_and_records_query_audit -q`

Expected: FAIL because joined fields are absent from analysis columns and no `query` audit exists.

- [ ] **Step 3: Write minimal implementation**

Resolve the related dataset from the approved candidate, call `run_analysis_query` after scope validation and before job creation, convert returned rows through `analysis_columns`, and pass `query` audit into `execute_and_record`. Keep current no-connection requests on the same builder path with no join.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_analysis_query_builder.py backend/tests/test_company_projects.py -q`

Expected: PASS.

### Task 3: Regression and documentation

**Files:**
- Modify: `PLAN.md`
- Modify: `PROGRESS.md`

- [ ] **Step 1: Run the full backend suite**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests -q`

Expected: zero failures; environment-gated PostgreSQL tests may remain skipped.

- [ ] **Step 2: Update progress records**

Record the DuckDB query version, approved-only join restriction, empty-result handling, and actual test count in T06.2 progress notes.
