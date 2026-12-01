"""Hypothesis planning is constrained to registered deterministic tools."""


def _step(tool: str, arguments: dict, claim: str, measure: str) -> dict:
    return {"tool": tool, "arguments": arguments, "hypothesis": {"claim": claim, "measure": measure}}


def build_plan(columns: dict[str, list]) -> list[dict]:
    """Choose a stable, inspectable tool sequence without LLM inference."""
    numeric = [
        name for name, values in columns.items()
        if values and all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values)
    ]
    if not numeric:
        return []
    plan = [
        _step("trend.v1", {"column": numeric[0]}, f"{numeric[0]} changes across the selected row scope", "trend"),
        _step("outliers.v1", {"column": numeric[0]}, f"{numeric[0]} contains exceptional values in the selected row scope", "outliers"),
    ]
    if len(numeric) > 1:
        plan.append(_step("correlation.v1", {"left_column": numeric[0], "right_column": numeric[1]}, f"{numeric[0]} and {numeric[1]} vary together in the selected row scope", "correlation"))
        plan.append(_step("lag_correlation.v1", {"left_column": numeric[0], "right_column": numeric[1], "lag": 1}, f"{numeric[0]} and later {numeric[1]} vary together in the selected row scope", "lag_correlation"))
    categorical = [
        name for name, values in columns.items()
        if values and name not in numeric and not name.lower().endswith(("id", "_id", "no", "_no"))
    ]
    if categorical:
        plan.append(_step("group_mean.v1", {"group_column": categorical[0], "value_column": numeric[0]}, f"{numeric[0]} differs by {categorical[0]} in the selected row scope", "group_mean"))
    return plan
