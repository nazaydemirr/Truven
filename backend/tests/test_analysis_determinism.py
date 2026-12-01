from app.analysis.statistics import correlation, group_mean, lag_correlation, outliers, trend
from app.analysis.planner import build_plan
from app.analysis.tools import execute_plan
from app.analysis.tools import execute_and_record
from app.models.analysis import ToolRunRepository
from app.services.storage import InMemoryObjectStorage
import json


def test_deterministic_analysis_tools_return_same_result_for_same_input():
    values = [10, 12, 14, 16]

    assert trend(values) == {"direction": "UP", "change": 6.0}
    assert correlation(values, [1, 2, 3, 4]) == 1.0
    assert lag_correlation([1, 2, 3, 4], [2, 3, 4, 5], 1) == 1.0
    assert group_mean([("A", 10), ("A", 20), ("B", 40)]) == {"A": 15.0, "B": 40.0}
    assert outliers([10, 10, 10, 100]) == [100]


def test_analysis_plan_selects_registered_deterministic_steps_from_numeric_columns():
    plan = build_plan({"sales": [10, 12, 14], "spend": [2, 3, 4], "campaign_id": ["a", "b", "c"]})

    assert [{"tool": step["tool"], "arguments": step["arguments"]} for step in plan] == [
        {"tool": "trend.v1", "arguments": {"column": "sales"}},
        {"tool": "outliers.v1", "arguments": {"column": "sales"}},
        {"tool": "correlation.v1", "arguments": {"left_column": "sales", "right_column": "spend"}},
        {"tool": "lag_correlation.v1", "arguments": {"left_column": "sales", "right_column": "spend", "lag": 1}},
    ]


def test_analysis_plan_includes_a_registered_outlier_check_for_its_primary_metric():
    plan = build_plan({"sales": [10, 10, 10, 100]})

    assert [{"tool": step["tool"], "arguments": step["arguments"]} for step in plan] == [
        {"tool": "trend.v1", "arguments": {"column": "sales"}},
        {"tool": "outliers.v1", "arguments": {"column": "sales"}},
    ]


def test_analysis_plan_adds_group_comparison_for_a_categorical_column():
    plan = build_plan({"sales": [10, 20, 40], "segment": ["A", "A", "B"]})

    assert {"tool": plan[-1]["tool"], "arguments": plan[-1]["arguments"]} == {"tool": "group_mean.v1", "arguments": {"group_column": "segment", "value_column": "sales"}}


def test_analysis_plan_attaches_a_deterministic_hypothesis_to_each_step():
    plan = build_plan({"sales": [10, 12, 14], "spend": [2, 3, 4], "segment": ["A", "A", "B"]})

    assert [step["hypothesis"] for step in plan] == [
        {"claim": "sales changes across the selected row scope", "measure": "trend"},
        {"claim": "sales contains exceptional values in the selected row scope", "measure": "outliers"},
        {"claim": "sales and spend vary together in the selected row scope", "measure": "correlation"},
        {"claim": "sales and later spend vary together in the selected row scope", "measure": "lag_correlation"},
        {"claim": "sales differs by segment in the selected row scope", "measure": "group_mean"},
    ]


def test_analysis_plan_executes_only_registered_tools_and_retains_step_inputs_and_results():
    runs = execute_plan({"sales": [10, 12, 14], "spend": [2, 3, 4]})

    assert [{"tool": run["tool"], "arguments": run["arguments"], "result": run["result"]} for run in runs] == [
        {"tool": "trend.v1", "arguments": {"column": "sales"}, "result": {"direction": "UP", "change": 4.0}},
        {"tool": "outliers.v1", "arguments": {"column": "sales"}, "result": {"values": []}},
        {"tool": "correlation.v1", "arguments": {"left_column": "sales", "right_column": "spend"}, "result": {"coefficient": 1.0}},
        {"tool": "lag_correlation.v1", "arguments": {"left_column": "sales", "right_column": "spend", "lag": 1}, "result": {"coefficient": 1.0}},
    ]


def test_tool_run_repository_records_versioned_arguments_and_result_references():
    repository = ToolRunRepository()
    records = repository.record("ws_1", "job_1", [{"tool": "trend.v1", "arguments": {"column": "sales"}, "result_ref": "analysis/ws_1/job_1/trend.v1.json"}])

    assert records[0].tool_name == "trend.v1"
    assert records[0].tool_version == "1"
    assert records[0].arguments == {"column": "sales"}
    assert records[0].result_ref == "analysis/ws_1/job_1/trend.v1.json"


def test_analysis_execution_persists_each_result_and_records_its_storage_reference():
    storage, repository = InMemoryObjectStorage(), ToolRunRepository()

    records = execute_and_record({"sales": [10, 12, 14]}, "ws_1", "job_1", storage, repository)

    assert records[0].result_ref == "analysis/ws_1/job_1/0-trend.v1.json"
    assert records[0].arguments["hypothesis"] == {"claim": "sales changes across the selected row scope", "measure": "trend"}
    assert json.loads(storage.get(records[0].result_ref)) == {"direction": "UP", "change": 4.0}
    assert repository.list_for_job("ws_1", "job_1") == records
