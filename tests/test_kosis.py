import pandas as pd
import pytest

from bok_forecast.kosis import halfyear_actuals, upsert_vintages


def test_vintage_upsert_preserves_first_release(tmp_path):
    path = tmp_path / "vintages.csv"
    first = pd.DataFrame([{"observation_month": "202501", "cpi_index": 101.0, "base_year": "2020"}])
    revised = pd.DataFrame([{"observation_month": "202501", "cpi_index": 102.0, "base_year": "2025"}])
    upsert_vintages(path, first, "2025-02-01T00:00:00Z")
    result = upsert_vintages(path, revised, "2026-12-01T00:00:00Z")
    assert result.iloc[0].first_value == 101.0
    assert result.iloc[0].latest_value == 102.0
    assert str(result.iloc[0].base_year) == "2025"
    assert not result.iloc[0].is_official_first_release
    before = path.read_bytes()
    upsert_vintages(path, revised, "2026-12-02T00:00:00Z")
    assert path.read_bytes() == before


def test_halfyear_actual_uses_six_month_sums():
    rows = []
    for year, value in [(2024, 100.0), (2025, 102.0)]:
        for month in range(1, 7):
            rows.append({"observation_month": f"{year}{month:02d}", "latest_value": value})
    result = halfyear_actuals(pd.DataFrame(rows))
    assert result.iloc[0].target_period == "2025H1"
    assert result.iloc[0].actual == pytest.approx(2.0)
