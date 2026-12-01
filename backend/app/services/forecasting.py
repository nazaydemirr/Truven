"""Small, auditable forecasting helpers for verified project analysis only."""
from datetime import datetime, timedelta
from math import sqrt
import re

from app.services.data_engine import parse_numeric_value


def forecast_eligibility(date_values: list, metric_values: list, row_count: int) -> dict:
    series, unusable = _series(date_values, metric_values)
    period_count = len(series)
    usable_rate = len(series) / max(1, row_count)
    if period_count < 12:
        return _not_ready(period_count, len(series), unusable, "Tahmin için en az 12 ayrı tarih dönemi gerekir; bu veride {0} dönem okunabildi.".format(period_count))
    if usable_rate < 0.8:
        return _not_ready(period_count, len(series), unusable, "Tarih veya ölçüm alanında çok sayıda okunamayan kayıt var. Önce veri kalitesini düzeltin.")
    cadence_days, irregular_count = _cadence(series)
    if irregular_count > len(series) // 5:
        return _not_ready(period_count, len(series), unusable, "Tarih aralıkları düzenli değil. Tahmin için kayıtları aynı dönem düzeninde (ör. her gün veya her ay) toplamak gerekir.", cadence_days)
    return {"eligible": True, "reason": "Tarih ve ölçüm alanında tahmin için yeterli, düzenli geçmiş bulundu.", "period_count": period_count, "usable_record_count": len(series), "unusable_record_count": unusable, "cadence_days": cadence_days}


def moving_average_forecast(date_values: list, metric_values: list, row_count: int) -> dict:
    eligibility = forecast_eligibility(date_values, metric_values, row_count)
    if not eligibility["eligible"]:
        raise ValueError(eligibility["reason"])
    series, _ = _series(date_values, metric_values)
    values = [value for _, value in series]
    window = min(3, len(values) - 1)
    prediction = sum(values[-window:]) / window
    errors = []
    for index in range(window, len(values)):
        expected = sum(values[index - window:index]) / window
        actual = values[index]
        if actual:
            errors.append(abs(actual - expected) / abs(actual))
    mape = sum(errors) / len(errors) * 100 if errors else 0.0
    residuals = [values[index] - sum(values[index - window:index]) / window for index in range(window, len(values))]
    spread = sqrt(sum(value * value for value in residuals) / len(residuals)) if residuals else 0.0
    next_date = _next_period(series)
    return {
        "prediction": round(prediction, 6),
        "lower_bound": round(max(0.0, prediction - 1.96 * spread), 6),
        "upper_bound": round(prediction + 1.96 * spread, 6),
        "next_period": next_date.isoformat(),
        "period_count": len(values),
        "validation_mape": round(mape, 2),
        "method": "Son 3 dönemin hareketli ortalaması",
    }


def selected_forecast(date_values: list, metric_values: list, row_count: int) -> dict:
    """Select only between two transparent baselines using historical error."""
    moving = moving_average_forecast(date_values, metric_values, row_count)
    naive = _last_value_forecast(date_values, metric_values, row_count)
    candidates = [moving, naive]
    series, _ = _series(date_values, metric_values)
    cadence_days, _ = _cadence(series)
    if len(series) >= 24 and 25 <= cadence_days <= 35:
        candidates.append(_seasonal_naive_forecast(series))
    chosen = min(candidates, key=lambda item: item["validation_mape"])
    candidate_mapes = {"Hareketli ortalama": moving["validation_mape"], "Son değer": naive["validation_mape"]}
    if len(candidates) == 3:
        candidate_mapes["Geçen yılın aynı dönemi"] = candidates[-1]["validation_mape"]
    return {**chosen, "candidate_mapes": candidate_mapes}


def _not_ready(period_count: int, usable: int, unusable: int, reason: str, cadence_days: int = 0) -> dict:
    return {"eligible": False, "reason": reason, "period_count": period_count, "usable_record_count": usable, "unusable_record_count": unusable, "cadence_days": cadence_days}


def _last_value_forecast(date_values: list, metric_values: list, row_count: int) -> dict:
    series, _ = _series(date_values, metric_values)
    values = [value for _, value in series]
    errors = [abs(values[index] - values[index - 1]) / abs(values[index]) for index in range(1, len(values)) if values[index]]
    residuals = [values[index] - values[index - 1] for index in range(1, len(values))]
    prediction = values[-1]
    spread = sqrt(sum(value * value for value in residuals) / len(residuals)) if residuals else 0.0
    return {"prediction": round(prediction, 6), "lower_bound": round(max(0.0, prediction - 1.96 * spread), 6), "upper_bound": round(prediction + 1.96 * spread, 6), "next_period": _next_period(series).isoformat(), "period_count": len(values), "validation_mape": round(sum(errors) / len(errors) * 100 if errors else 0.0, 2), "method": "Son dönemin değeri"}


def _seasonal_naive_forecast(series: list[tuple[datetime, float]]) -> dict:
    values = [value for _, value in series]
    errors = [abs(values[index] - values[index - 12]) / abs(values[index]) for index in range(12, len(values)) if values[index]]
    residuals = [values[index] - values[index - 12] for index in range(12, len(values))]
    prediction = values[-12]
    spread = sqrt(sum(value * value for value in residuals) / len(residuals)) if residuals else 0.0
    return {"prediction": round(prediction, 6), "lower_bound": round(max(0.0, prediction - 1.96 * spread), 6), "upper_bound": round(prediction + 1.96 * spread, 6), "next_period": _next_period(series).isoformat(), "period_count": len(values), "validation_mape": round(sum(errors) / len(errors) * 100 if errors else 0.0, 2), "method": "Geçen yılın aynı dönemi"}


def _series(date_values: list, metric_values: list) -> tuple[list[tuple[datetime, float]], int]:
    grouped: dict[datetime, list[float]] = {}
    unusable = 0
    for raw_date, raw_value in zip(date_values, metric_values):
        date, value = _date(raw_date), _number(raw_value)
        if date is None or value is None:
            unusable += 1
            continue
        grouped.setdefault(date, []).append(value)
    return sorted([(date, sum(values) / len(values)) for date, values in grouped.items()], key=lambda item: item[0]), unusable


def _date(value: object):
    text = str(value).strip()
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, pattern)
        except ValueError:
            continue
    month_match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})", text)
    if month_match:
        year, month = (int(part) for part in month_match.groups())
        if 1 <= month <= 12:
            return datetime(year, month, 1)
    reversed_month_match = re.fullmatch(r"(\d{1,2})[-/.](\d{4})", text)
    if reversed_month_match:
        month, year = (int(part) for part in reversed_month_match.groups())
        if 1 <= month <= 12:
            return datetime(year, month, 1)
    turkish_month_match = re.fullmatch(r"([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{4})", text)
    if turkish_month_match:
        month = _TURKISH_MONTHS.get(turkish_month_match.group(1).lower())
        if month:
            return datetime(int(turkish_month_match.group(2)), month, 1)
    return None


_TURKISH_MONTHS = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "mayis": 5,
    "haziran": 6, "temmuz": 7, "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}


def _number(value: object):
    return parse_numeric_value(value)


def _next_period(series: list[tuple[datetime, float]]) -> datetime:
    step, _ = _cadence(series)
    return series[-1][0] + timedelta(days=max(1, step))


def _cadence(series: list[tuple[datetime, float]]) -> tuple[int, int]:
    gaps = sorted((series[index][0] - series[index - 1][0]).days for index in range(1, len(series)))
    if not gaps:
        return 1, 0
    midpoint = len(gaps) // 2
    median = gaps[midpoint] if len(gaps) % 2 else round((gaps[midpoint - 1] + gaps[midpoint]) / 2)
    tolerance = max(2, round(median * 0.25))
    return median, sum(abs(gap - median) > tolerance for gap in gaps)
