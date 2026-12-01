"""Analysis tool adapters are registered through app.tools.ToolRegistry."""

import json
from typing import Optional

from app.analysis.planner import build_plan
from app.analysis.statistics import correlation, group_mean, lag_correlation, outliers, trend
from app.tools.registry import ToolRegistry, ToolSpec
from app.tools.sandbox import SandboxExecutor


def _registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(ToolSpec("trend.v1", "1", {"values": list}, {"direction": str, "change": float}, 1000, {}))
    registry.register(ToolSpec("correlation.v1", "1", {"left": list, "right": list}, {"coefficient": float}, 1000, {}))
    registry.register(ToolSpec("outliers.v1", "1", {"values": list}, {"values": list}, 1000, {}))
    registry.register(ToolSpec("group_mean.v1", "1", {"groups": list, "values": list}, {"groups": dict}, 1000, {}))
    registry.register(ToolSpec("lag_correlation.v1", "1", {"left": list, "right": list, "lag": int}, {"coefficient": float}, 1000, {}))
    return registry


def execute_plan(columns: dict[str, list]) -> list[dict]:
    """Execute a deterministic plan through the tool allowlist and return its audit rows."""
    executor = SandboxExecutor(_registry())
    runs = []
    for step in build_plan(columns):
        if step["tool"] == "trend.v1":
            arguments = {"values": columns[step["arguments"]["column"]]}
            result = executor.execute("trend.v1", arguments, lambda values: trend(values))
        elif step["tool"] == "correlation.v1":
            arguments = {"left": columns[step["arguments"]["left_column"]], "right": columns[step["arguments"]["right_column"]]}
            result = executor.execute("correlation.v1", arguments, lambda left, right: {"coefficient": correlation(left, right)})
        elif step["tool"] == "lag_correlation.v1":
            arguments = {"left": columns[step["arguments"]["left_column"]], "right": columns[step["arguments"]["right_column"]], "lag": step["arguments"]["lag"]}
            result = executor.execute("lag_correlation.v1", arguments, lambda left, right, lag: {"coefficient": lag_correlation(left, right, lag)})
        elif step["tool"] == "outliers.v1":
            arguments = {"values": columns[step["arguments"]["column"]]}
            result = executor.execute("outliers.v1", arguments, lambda values: {"values": outliers(values)})
        else:
            arguments = {"groups": columns[step["arguments"]["group_column"]], "values": columns[step["arguments"]["value_column"]]}
            result = executor.execute("group_mean.v1", arguments, lambda groups, values: {"groups": group_mean(list(zip(groups, values)))})
        runs.append({"tool": step["tool"], "arguments": step["arguments"], "hypothesis": step["hypothesis"], "result": result})
    return runs


def execute_and_record(columns: dict[str, list], workspace_id: str, job_id: str, storage, repository, audit_context: Optional[dict] = None):
    """Persist deterministic results separately, then record their versioned references."""
    persisted_runs = []
    for index, run in enumerate(execute_plan(columns)):
        result_ref = "analysis/{0}/{1}/{2}-{3}.json".format(workspace_id, job_id, index, run["tool"])
        storage.put(result_ref, json.dumps(run["result"], separators=(",", ":")).encode("utf-8"))
        arguments = dict(run["arguments"])
        arguments["hypothesis"] = run["hypothesis"]
        if audit_context:
            arguments.update(audit_context)
        persisted_runs.append({"tool": run["tool"], "arguments": arguments, "result_ref": result_ref})
    return repository.record(workspace_id, job_id, persisted_runs)
