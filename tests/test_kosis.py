import pandas as pd
import pytest

from bok_forecast.kosis import fetch_monthly_cpi, halfyear_actuals, upsert_vintages


def test_kosis_selects_only_national_monthly_total(monkeypatch):
    from unittest.mock import Mock
    series = dict(TBL_ID="DT_1J22003", ITM_ID="T", PRD_SE="M", PRD_DE="202606", UNIT_NM="2020＝100")
    response = Mock()
    response.json.return_value = [dict(series, C1_NM="서울특별시", DT="117.11"), dict(series, C1_NM="전국", DT="119.99")]
    get = Mock(return_value=response)
    monkeypatch.setattr("bok_forecast.kosis.requests.get", get)
    frame = fetch_monthly_cpi("dummy", "202606", "202606")
    assert get.call_args.kwargs["params"]["itmId"] == "T"
    assert frame.to_dict("records") == [dict(observation_month="202606", cpi_index=119.99, base_year="2020")]
    response.json.return_value *= 2
    with pytest.raises(RuntimeError):
        fetch_monthly_cpi("dummy", "202606", "202606")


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
