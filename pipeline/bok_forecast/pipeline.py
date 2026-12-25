from __future__ import annotations

from pathlib import Path

import pandas as pd

from .exports import copy_workbook_to_downloads, sync_processed, write_excel, write_site_data
from .kosis import halfyear_actuals
from .migrate import merge_manual_backfill, migrate_legacy_workbook
from .models import compute_corrections, compute_performance
from .schema import period_order


def corrections_by_basis(forecasts, latest_actuals, historical_actuals, monthly):
    """Use the pre-rebase information set for releases before December 2026."""
    if monthly is None or "first_base_year" not in monthly or not monthly.base_year.astype(str).eq("2025").any():
        return compute_corrections(forecasts, latest_actuals)
    old = monthly[monthly.first_base_year.astype(str) == "2020"].copy()
    old["latest_value"] = old["first_value"]
    old["base_year"] = old["first_base_year"]
    pre = halfyear_actuals(old).rename(columns={"actual": "actual_latest"})
    # Legacy half-years remain exactly as originally used. In the transition
    # PR, the published 2020-base monthly snapshot also covers 2026H1.
    training = historical_actuals[["target_period", "actual_latest"]]
    if not pre.empty:
        training = pd.concat([training, pre], ignore_index=True).drop_duplicates("target_period", keep="first")
    before = forecasts.release_id.astype(str) < "202612"
    if before.any() and forecasts.loc[before, "release_id"].astype(str).max() >= "202608":
        if "2026H1" not in set(training.target_period):
            raise ValueError("Missing pre-rebase 2026H1 CPI for the Aug/Nov 2026 outlooks")
    prior = compute_corrections(forecasts[before], training) if before.any() else None
    if before.all():
        return prior
    current = compute_corrections(forecasts, latest_actuals)
    if prior is None:
        return current
    return pd.concat([prior, current[current.release_id >= "202612"]], ignore_index=True)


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
    historical_actuals = actuals.copy()
    monthly = None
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
    corrections = corrections_by_basis(forecasts, actuals, historical_actuals, monthly)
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
    write_site_data(public_dir, forecasts, actuals, corrections, performance, releases, monthly)
    copy_workbook_to_downloads(workbook, public_dir)
    return {
        "forecasts": len(forecasts),
        "actuals": len(actuals),
        "releases": len(releases),
        "corrections": len(corrections),
        "performance": len(performance),
    }
