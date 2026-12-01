"""Create a cautious, publishable insight from a verified forecast tool run."""
from datetime import datetime


def build_forecast_insight_draft(dataset_id: str, job_id: str, runs: list[dict]) -> dict:
    """Turn an existing forecast result into explainable evidence without recalculating it."""
    forecast_run = next((run for run in runs if run.get("tool_name") in {"forecast.selection.v1", "forecast.moving_average.v1"} and _is_verified(run)), None)
    eligibility_run = next((run for run in runs if run.get("tool_name") == "forecast.eligibility.v1" and _is_verified(run)), None)
    if forecast_run is None or eligibility_run is None or not eligibility_run["result"].get("eligible"):
        raise ValueError("Bu analizde yayınlanabilecek doğrulanmış bir tahmin bulunmuyor.")

    result = forecast_run["result"]
    verifier = forecast_run["arguments"]["verifier"]
    fields = forecast_run["arguments"].get("fields", [])
    metric = fields[-1] if fields else "ölçüm"
    prediction, lower, upper = _required_numbers(result, "prediction", "lower_bound", "upper_bound")
    period_count = int(result.get("period_count", 0))
    validation_mape = float(result.get("validation_mape", 0))
    next_period = _next_period(result.get("next_period"))
    if period_count < 12 or lower > prediction or prediction > upper or validation_mape < 0:
        raise ValueError("Tahmin sonucu güvenli bir içgörü paketi oluşturmak için uygun değil.")

    confidence = max(35, min(75, round(78 - validation_mape / 2)))
    return {
        "status": "VERIFIED",
        "title": "{0} için sonraki dönem tahmini".format(metric.capitalize()),
        "summary": "{0} için {1} dönemlik geçmişe göre sonraki dönem tahmini {2}; olası aralık {3}–{4}.".format(metric, period_count, _number(prediction), _number(lower), _number(upper)),
        "plain_language": {
            "what_we_saw": "Geçmiş {0} döneme bakıldığında, {1} için sonraki dönem tahmini {2}.".format(period_count, metric, _number(prediction)),
            "why_it_matters": "Bu tahmin, planlama yaparken tek bir sayı yerine {0}–{1} aralığını dikkate almanıza yardımcı olur.".format(_number(lower), _number(upper)),
            "next_step": "Gerçekleşen sonucu bir sonraki dönemde bu tahminle karşılaştırın. Fark büyürse daha fazla geçmiş veri ve açıklayıcı alan ekleyin.",
        },
        "confidence": {"score": confidence, "label": "Orta" if confidence < 70 else "Yüksek", "components": {"sample": verifier["scope_row_count"], "validation_mape": round(validation_mape, 2), "verified_tool": forecast_run["tool_name"]}},
        "evidence": {
            "summary": {"kind": "forecast", "sample": verifier["scope_row_count"], "prediction": round(prediction, 6), "lower_bound": round(lower, 6), "upper_bound": round(upper, 6), "validation_mape": round(validation_mape, 2), "period_count": period_count},
            "limitations": ["Bu tahmin yalnız seçili proje ve veri setindeki {0} geçmiş döneme dayanır.".format(period_count), "Tahmin, dış etkenleri veya neden-sonuç ilişkisini açıklamaz; kesin sonuç değildir."],
            "trace": {"dataset_version": dataset_id, "analysis_job_id": job_id, "filters": forecast_run["arguments"].get("filters", {}), "tool": forecast_run["tool_name"], "insight_kind": "FORECAST"},
            "pii": False,
        },
    }


def _is_verified(run: dict) -> bool:
    verifier = (run.get("arguments") or {}).get("verifier") or {}
    return verifier.get("state") == "VERIFIED" and verifier.get("pii_checked") is True and verifier.get("causality") == "NOT_INFERRED" and isinstance(run.get("result"), dict)


def _required_numbers(result: dict, *keys: str) -> tuple[float, ...]:
    try:
        return tuple(float(result[key]) for key in keys)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Tahmin sonucu okunamadı.") from exc


def _next_period(value: object) -> str:
    try:
        return datetime.fromisoformat(str(value)).strftime("%d.%m.%Y")
    except ValueError as exc:
        raise ValueError("Tahmin dönemi okunamadı.") from exc


def _number(value: float) -> str:
    return ("{0:,.2f}".format(value)).replace(",", "_").replace(".", ",").replace("_", ".").rstrip("0").rstrip(",")
