import pandas as pd

from bok_forecast.migrate import merge_manual_backfill, migrate_legacy_workbook
from bok_forecast.models import compute_corrections


def _frames(root):
    forecasts = pd.read_csv(root / "data" / "forecasts.csv", dtype={"release_id": str})
    actuals = pd.read_csv(root / "data" / "actuals.csv")
    releases = pd.read_csv(root / "data" / "releases.csv", dtype={"release_id": str})
    forecasts, releases = merge_manual_backfill(forecasts, releases, root / "data" / "manual_backfill.csv")
    return forecasts, actuals, releases


def test_future_actual_cannot_change_past_release_corrections(root):
    forecasts, actuals, _ = _frames(root)
    baseline = compute_corrections(forecasts, actuals)
    changed = actuals.copy()
    changed.loc[changed.target_period == "2023H2", "actual_latest"] = 99.0
    counterfactual = compute_corrections(forecasts, changed)
    keys = ["release_id", "target_period", "horizon_quarters", "method"]
    left = baseline[baseline.release_id.astype(str) <= "202311"].sort_values(keys).reset_index(drop=True)
    right = counterfactual[counterfactual.release_id.astype(str) <= "202311"].sort_values(keys).reset_index(drop=True)
    pd.testing.assert_series_equal(left.corrected_forecast, right.corrected_forecast)


def test_only_paper_horizons_are_corrected(root):
    forecasts, actuals, _ = _frames(root)
    corrections = compute_corrections(forecasts, actuals)
    assert set(corrections.horizon_quarters.unique()) <= {0, 1, 2, 3}
    assert not corrections.empty


def test_generated_legacy_sheet_roundtrips(root):
    original = pd.read_csv(root / "data" / "processed" / "forecasts.csv", dtype={"release_id": str})
    restored, _, _ = migrate_legacy_workbook(root / "data" / "processed" / "bokForecast.xlsx")
    keys = ["release_id", "target_period", "bok_forecast"]
    expected = original[keys].sort_values(keys[:2]).reset_index(drop=True)
    actual = restored[keys].sort_values(keys[:2]).reset_index(drop=True)
    pd.testing.assert_frame_equal(expected, actual, check_dtype=False)
