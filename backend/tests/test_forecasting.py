from app.services.forecasting import forecast_eligibility, moving_average_forecast, selected_forecast


def test_forecast_requires_twelve_readable_time_periods():
    result = forecast_eligibility(["2026-01-01", "2026-01-02"], [10, 12], 2)
    assert result["eligible"] is False
    assert "12" in result["reason"]


def test_moving_average_forecast_is_measured_against_history():
    dates = ["2026-01-{0:02d}".format(day) for day in range(1, 14)]
    result = moving_average_forecast(dates, list(range(10, 23)), 13)
    assert result["prediction"] == 21.0
    assert result["validation_mape"] >= 0
    assert result["next_period"] == "2026-01-14T00:00:00"


def test_forecast_refuses_materially_irregular_time_gaps():
    dates = ["2026-01-01", "2026-01-02", "2026-01-12", "2026-01-13", "2026-01-23", "2026-01-24", "2026-02-03", "2026-02-04", "2026-02-14", "2026-02-15", "2026-02-25", "2026-02-26"]
    result = forecast_eligibility(dates, list(range(12)), 12)
    assert result["eligible"] is False
    assert "düzenli değil" in result["reason"]


def test_forecast_accepts_monthly_period_formats_common_in_turkish_reports():
    dates = ["Eylül 2025", "10/2025", "2025-11", "Aralık 2025"] + ["2026-{0:02d}".format(month) for month in range(1, 9)]
    result = forecast_eligibility(dates, list(range(12)), 12)
    assert result["eligible"] is True
    assert result["cadence_days"] in {30, 31}


def test_forecast_selection_uses_the_lower_historical_error_of_transparent_methods():
    dates = ["2026-01-{0:02d}".format(day) for day in range(1, 14)]
    result = selected_forecast(dates, list(range(10, 23)), 13)
    assert set(result["candidate_mapes"]) == {"Hareketli ortalama", "Son değer"}
    assert result["validation_mape"] == min(result["candidate_mapes"].values())


def test_monthly_forecast_adds_seasonal_candidate_only_with_two_years_of_history():
    dates = ["2024-{0:02d}".format(month) for month in range(1, 13)] + ["2025-{0:02d}".format(month) for month in range(1, 13)]
    result = selected_forecast(dates, [100 + (month % 12) * 10 for month in range(24)], 24)
    assert "Geçen yılın aynı dönemi" in result["candidate_mapes"]
