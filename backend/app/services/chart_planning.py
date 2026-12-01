"""Choose a presentational chart only from verified, project-scoped tool output."""
from typing import Optional


def build_chart_plan(job_id: str, runs: list[dict]) -> dict:
    """Return a chart plus an equivalent table, or a table-only safe fallback."""
    verified = [run for run in runs if _is_verified(run)]
    if not verified:
        raise ValueError("Doğrulanmış bir analiz sonucu bulunmadığı için grafik planı oluşturulamadı.")
    comparison = next((run for run in verified if run.get("tool_name") == "group_mean.v1"), None)
    if comparison:
        return _comparison_plan(job_id, comparison)
    return _table_only_plan(job_id, verified[0])


def _is_verified(run: dict) -> bool:
    verifier = (run.get("arguments") or {}).get("verifier") or {}
    return verifier.get("state") == "VERIFIED" and verifier.get("pii_checked") is True and verifier.get("causality") == "NOT_INFERRED" and isinstance(run.get("result"), dict)


def _comparison_plan(job_id: str, run: dict) -> dict:
    fields = run["arguments"].get("fields", [])
    group_field, measure = (fields + ["kırılım", "değer"])[0:2]
    groups = run["result"].get("groups", {})
    points = [{"label": str(label), "value": float(value)} for label, value in groups.items() if isinstance(value, (int, float)) and not isinstance(value, bool)]
    if not points:
        return _table_only_plan(job_id, run)
    return {
        "state": "READY",
        "chart_type": "BAR",
        "title": "Kırılımlar karşılaştırıldı",
        "description": "Her çubuk, {0} kırılımındaki ortalama {1} değerini gösterir.".format(group_field, measure),
        "reason": "Karşılaştırılabilir birden fazla doğrulanmış değer bulunduğu için çubuk grafik seçildi.",
        "data": points,
        "table": {"columns": [group_field, measure], "rows": [{group_field: point["label"], measure: point["value"]} for point in points]},
        "evidence": {"analysis_job_id": job_id, "tool": "group_mean.v1", "scope_row_count": run["arguments"]["verifier"]["scope_row_count"]},
    }


def _table_only_plan(job_id: str, run: dict) -> dict:
    tool, result = run.get("tool_name"), run.get("result", {})
    label, value = _summary_value(tool, result)
    return {
        "state": "TABLE_ONLY",
        "chart_type": None,
        "title": "Sonuç tabloyla gösterildi",
        "description": "Bu doğrulanmış sonuç tek bir özet değer içeriyor.",
        "reason": "Yanıltıcı bir grafik çizmek yerine aynı doğrulanmış değer tablo olarak gösterildi.",
        "data": [],
        "table": {"columns": ["ölçüm", "değer"], "rows": [{"ölçüm": label, "değer": value}]},
        "evidence": {"analysis_job_id": job_id, "tool": tool, "scope_row_count": run["arguments"]["verifier"]["scope_row_count"]},
    }


def _summary_value(tool: Optional[str], result: dict) -> tuple[str, object]:
    if tool == "trend.v1":
        return "Değişim", float(result.get("change", 0))
    if tool == "correlation.v1":
        return "Birlikte değişim katsayısı", float(result.get("coefficient", 0))
    if tool == "outliers.v1":
        return "Alışılmadık değer sayısı", len(result.get("values", []))
    if tool == "quality.review.v1":
        return "Kalite notu sayısı", int(result.get("issue_count", 0))
    if tool == "forecast.eligibility.v1":
        return "Tahmin için ilk uygunluk", "Uygun" if result.get("eligible") else "Henüz uygun değil"
    return "Doğrulanmış sonuç", "Gösterilecek sayısal karşılaştırma yok"
