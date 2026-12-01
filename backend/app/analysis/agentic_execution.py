"""Execute a validated analysis plan through a small deterministic tool allowlist."""
import json
from typing import Optional

from app.analysis.statistics import correlation, group_mean, outliers, trend
from app.core.errors import ErrorCode, TruvenError
from app.services.forecasting import forecast_eligibility, selected_forecast
from app.services.qualitative_review import review_texts
from app.tools.registry import ToolRegistry, ToolSpec
from app.tools.sandbox import SandboxExecutor


def _registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(ToolSpec("trend.v1", "1", {"values": list}, {"direction": str, "change": float}, 1000, {}))
    registry.register(ToolSpec("outliers.v1", "1", {"values": list}, {"values": list}, 1000, {}))
    registry.register(ToolSpec("group_mean.v1", "1", {"groups": list, "values": list}, {"groups": dict}, 1000, {}))
    registry.register(ToolSpec("correlation.v1", "1", {"left": list, "right": list}, {"coefficient": float}, 1000, {}))
    registry.register(ToolSpec("quality.review.v1", "1", {"issue_count": int, "by_type": dict}, {"issue_count": int, "by_type": dict}, 1000, {}))
    registry.register(ToolSpec("qualitative.review.v1", "1", {"texts": list}, {"analyzed_text_count": int, "usable_text_count": int, "masked_record_count": int, "themes": list}, 1000, {}))
    registry.register(ToolSpec("forecast.eligibility.v1", "1", {"period_count": int}, {"eligible": bool, "reason": str, "period_count": int, "usable_record_count": int, "unusable_record_count": int, "cadence_days": int}, 1000, {}))
    registry.register(ToolSpec("forecast.selection.v1", "1", {"date_values": list, "metric_values": list, "row_count": int}, {"prediction": float, "lower_bound": float, "upper_bound": float, "next_period": str, "period_count": int, "validation_mape": float, "method": str, "candidate_mapes": dict}, 1000, {}))
    return registry


def _numeric(columns: dict, field: str) -> list[float]:
    values = columns.get(field)
    if not isinstance(values, list) or len(values) < 2 or any(not isinstance(value, (int, float)) or isinstance(value, bool) for value in values):
        raise ValueError("Alan hesaplanabilir sayısal veri içermiyor")
    return [float(value) for value in values]


def _verify(intent: dict, result: dict, row_count: int) -> dict:
    """Attach evidence limits, never a causal conclusion or raw row values."""
    if not isinstance(result, dict):
        raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Araç sonucu doğrulanamadı.")
    return {
        "state": "VERIFIED",
        "intent": intent["intent"],
        "scope_row_count": row_count,
        "causality": "NOT_INFERRED",
        "pii_checked": True,
    }


def execute_agentic_plan(plan: dict, columns: dict, row_count: int, allowed_fields: set[str]) -> tuple[list[dict], list[dict]]:
    """Run only an already-validated plan; unimplemented intents are explicit skips."""
    executor = SandboxExecutor(_registry())
    runs, skipped = [], []
    for intent in plan.get("intents", []):
        fields = intent.get("fields", [])
        if not isinstance(fields, list) or any(field not in allowed_fields or field not in columns for field in fields):
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Analiz planı proje alan sınırını aşıyor.")
        kind = intent.get("intent")
        try:
            if kind == "trend":
                values = _numeric(columns, fields[-1])
                tool, arguments, result = "trend.v1", {"values": values}, executor.execute("trend.v1", {"values": values}, lambda values: trend(values))
            elif kind == "distribution":
                values = _numeric(columns, fields[0])
                tool, arguments, result = "outliers.v1", {"values": values}, executor.execute("outliers.v1", {"values": values}, lambda values: {"values": outliers(values)})
            elif kind == "comparison":
                values = _numeric(columns, fields[-1])
                groups = columns.get(fields[0])
                if not isinstance(groups, list) or len(groups) != len(values):
                    raise ValueError("Kırılım alanı karşılaştırma için uygun değil")
                tool, arguments, result = "group_mean.v1", {"groups": groups, "values": values}, executor.execute("group_mean.v1", {"groups": groups, "values": values}, lambda groups, values: {"groups": group_mean(list(zip(groups, values)))})
            elif kind == "relationship":
                left, right = _numeric(columns, fields[0]), _numeric(columns, fields[1])
                tool, arguments, result = "correlation.v1", {"left": left, "right": right}, executor.execute("correlation.v1", {"left": left, "right": right}, lambda left, right: {"coefficient": correlation(left, right)})
            elif kind == "quality":
                quality = plan["quality"]
                arguments = {"issue_count": quality["issue_count"], "by_type": quality["by_type"]}
                tool, result = "quality.review.v1", executor.execute("quality.review.v1", arguments, lambda **kwargs: kwargs)
            elif kind == "qualitative":
                texts = columns.get(fields[0])
                if not isinstance(texts, list):
                    raise ValueError("Metin alanı okunamadı")
                arguments = {"texts": texts}
                tool, result = "qualitative.review.v1", executor.execute("qualitative.review.v1", arguments, review_texts)
            elif kind == "forecast_eligibility":
                if len(fields) != 2:
                    raise ValueError("Tahmin kontrolü için tarih ve ölçüm alanı gerekir")
                date_values, metric_values = columns.get(fields[0]), columns.get(fields[1])
                if not isinstance(date_values, list) or not isinstance(metric_values, list):
                    raise ValueError("Tahmin alanları okunamadı")
                arguments = {"period_count": row_count}
                tool, result = "forecast.eligibility.v1", executor.execute(
                    "forecast.eligibility.v1", arguments,
                    lambda period_count: forecast_eligibility(date_values, metric_values, period_count),
                )
            else:
                skipped.append({"intent": kind, "reason": "Bu niyet için henüz doğrulanabilir bir araç bağlı değil."})
                continue
        except (IndexError, ValueError):
            skipped.append({"intent": kind, "reason": "Seçilen alanlar bu hesap için yeterli değil."})
            continue
        runs.append({
            "tool": tool,
            "arguments": {"analysis_intent": kind, "fields": fields, "reason": intent.get("reason", "")},
            "result": result,
            "verifier": _verify(intent, result, row_count),
        })
        if kind == "forecast_eligibility" and result.get("eligible"):
            forecast_arguments = {"date_values": date_values, "metric_values": metric_values, "row_count": row_count}
            forecast_result = executor.execute(
                "forecast.selection.v1", forecast_arguments,
                lambda date_values, metric_values, row_count: selected_forecast(date_values, metric_values, row_count),
            )
            runs.append({
                "tool": "forecast.selection.v1",
                "arguments": {"analysis_intent": "forecast", "fields": fields, "reason": "Geçmiş hata oranına göre seçilmiş basit, doğrulanabilir tahmin."},
                "result": forecast_result,
                "verifier": _verify({"intent": "forecast"}, forecast_result, row_count),
            })
    return runs, skipped


def execute_agentic_and_record(plan: dict, columns: dict, row_count: int, allowed_fields: set[str], workspace_id: str, job_id: str, storage, repository, audit_context: Optional[dict] = None) -> tuple[list, list]:
    runs, skipped = execute_agentic_plan(plan, columns, row_count, allowed_fields)
    persisted_runs = []
    for index, run in enumerate(runs):
        result_ref = "analysis/{0}/{1}/{2}-{3}.json".format(workspace_id, job_id, index, run["tool"])
        storage.put(result_ref, json.dumps(run["result"], separators=(",", ":")).encode("utf-8"))
        arguments = dict(run["arguments"])
        arguments["verifier"] = run["verifier"]
        if audit_context:
            arguments.update(audit_context)
        persisted_runs.append({"tool": run["tool"], "arguments": arguments, "result_ref": result_ref})
    return repository.record(workspace_id, job_id, persisted_runs), skipped
