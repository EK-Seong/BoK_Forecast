import pandas as pd
import pytest
import requests

from bok_forecast.kosis import fetch_monthly_cpi, halfyear_actuals, upsert_vintages


def test_kosis_retries_only_transient_failures_without_leaking_keys(monkeypatch, capsys):
    from unittest.mock import Mock

    wait = Mock()
    get = Mock(side_effect=[requests.Timeout("private_key"), requests.ConnectionError("private_key"),
                            requests.HTTPError("private_key", response=Mock(status_code=403))])
    monkeypatch.setattr("bok_forecast.kosis.requests.get", get)
    monkeypatch.setattr("bok_forecast.kosis.time.sleep", wait)
    with pytest.raises(RuntimeError, match="HTTP 403") as error:
        fetch_monthly_cpi("private_key", "202606", "202606")
    assert get.call_count == 3 and wait.call_count == 2
    assert "private_key" not in str(error.value) + capsys.readouterr().out
    get.reset_mock()
    get.side_effect = requests.HTTPError(response=Mock(status_code=401))
    with pytest.raises(RuntimeError, match="HTTP 401"):
        fetch_monthly_cpi("private_key", "202606", "202606")
    assert get.call_count == 1


def test_kosis_selects_only_national_monthly_total(monkeypatch):
    from unittest.mock import Mock
    series = dict(TBL_ID="DT_1M25003", ITM_ID="T", PRD_SE="M", PRD_DE="202606", UNIT_NM="", ITM_NM="소비자물가지수(2025＝100)")
    response = Mock()
    response.json.return_value = [dict(series, C1="T11", C1_NM="서울특별시", DT="101.11"), dict(series, C1="T10", C1_NM="전국", DT="102.95")]
    get = Mock(return_value=response)
    monkeypatch.setattr("bok_forecast.kosis.requests.get", get)
    frame = fetch_monthly_cpi("dummy", "202606", "202606")
    assert get.call_args.kwargs["params"]["itmId"] == "T"
    assert get.call_args.kwargs["params"]["objL1"] == "T10"
    assert frame.to_dict("records") == [dict(observation_month="202606", cpi_index=102.95, base_year="2025")]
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
    assert str(result.iloc[0].first_base_year) == "2020"
    assert result.iloc[0].first_collected_at == "2025-02-01T00:00:00Z"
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


def test_rebasing_never_divides_incompatible_index_levels():
    rows = [{"observation_month": f"{y}{m:02d}", "base_year": base, "latest_value": 100.0}
            for y, base in [(2025, "2020"), (2026, "2025")] for m in range(1, 7)]
    assert halfyear_actuals(pd.DataFrame(rows)).empty


def test_incomplete_rebase_leaves_old_file_untouched(tmp_path):
    path = tmp_path / "vintages.csv"
    data = pd.DataFrame([dict(observation_month=m, base_year="2020", cpi_index=116.) for m in ["202501", "202502"]])
    upsert_vintages(path, data)
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match="ends before"):
        upsert_vintages(path, data.iloc[:1].assign(base_year="2025"))
    with pytest.raises(RuntimeError, match="complete replacement"):
        upsert_vintages(path, data.iloc[1:].assign(base_year="2025"))
    assert path.read_bytes() == before
