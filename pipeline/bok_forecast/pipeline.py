from __future__ import annotations

from pathlib import Path

import pandas as pd

from .exports import copy_workbook_to_downloads, sync_processed, write_excel, write_site_data
from .kosis import halfyear_actuals
from .migrate import merge_manual_backfill, migrate_legacy_workbook
from .models import compute_corrections, compute_performance
from .schema import period_order


def build(root: Path) -> dict[str, int]:
    source_workbook = root / "bokForecast.xlsx"
    data_dir = root / "data"
    processed_dir = data_dir / "processed"
    public_dir = root / "public"
    canonical = {
        "forecasts": data_dir / "forecasts.csv",
        "actuals": data_dir / "actuals.csv",
        "releases": data_dir / "releases.csv",
    }
    if all(path.exists() for path in canonical.values()):
        forecasts = pd.read_csv(canonical["forecasts"], dtype={"release_id": str})
        actuals = pd.read_csv(canonical["actuals"])
        releases = pd.read_csv(canonical["releases"], dtype={"release_id": str})
    else:
        forecasts, actuals, releases = migrate_legacy_workbook(source_workbook)
    forecasts, releases = merge_manual_backfill(forecasts, releases, data_dir / "manual_backfill.csv")
    vintages_path = data_dir / "cpi_vintages.csv"
    if vintages_path.exists():
        monthly = pd.read_csv(vintages_path, dtype={"observation_month": str})
        latest = halfyear_actuals(monthly, "latest_value")
        first = halfyear_actuals(monthly, "first_value").rename(columns={"actual": "actual_first_release"})
        derived = latest.merge(first, on="target_period", how="left").rename(columns={"actual": "actual_latest"})
        derived["period_order"] = derived["target_period"].map(period_order)
        derived["vintage_type"] = "live_vintage"
        derived["source"] = "National CPI · data/cpi_vintages.csv"
        actuals = pd.concat([actuals, derived[actuals.columns]], ignore_index=True)
        actuals.drop_duplicates("target_period", keep="last", inplace=True)
    forecasts = forecasts.sort_values(["release_id", "target_period"]).reset_index(drop=True)
    actuals = actuals.sort_values("period_order").reset_index(drop=True)
    releases = releases.sort_values("release_id").reset_index(drop=True)
    corrections = compute_corrections(forecasts, actuals)
    performance = compute_performance(forecasts, corrections, actuals)
    sync_processed(
        processed_dir,
        forecasts=forecasts,
        actuals=actuals,
        releases=releases,
        corrections=corrections,
        performance=performance,
    )
    workbook = processed_dir / "bokForecast.xlsx"
    write_excel(workbook, forecasts, actuals, corrections, performance, releases)
    write_site_data(public_dir, forecasts, actuals, corrections, performance, releases)
    copy_workbook_to_downloads(workbook, public_dir)
    return {
        "forecasts": len(forecasts),
        "actuals": len(actuals),
        "releases": len(releases),
        "corrections": len(corrections),
        "performance": len(performance),
    }
