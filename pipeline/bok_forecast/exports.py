from __future__ import annotations

import json
import shutil
import hashlib
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .schema import legacy_period, period_order


def _records(frame: pd.DataFrame) -> list[dict[str, object]]:
    clean = frame.astype(object).where(pd.notna(frame), None)
    return clean.to_dict(orient="records")


def _autosize(workbook_path: Path) -> None:
    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path)
    fill = PatternFill("solid", fgColor="102B3F")
    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = fill
            cell.alignment = Alignment(vertical="center")
        for column in sheet.columns:
            values = [str(cell.value or "") for cell in column[:200]]
            width = min(48, max(10, max(map(len, values), default=10) + 2))
            sheet.column_dimensions[get_column_letter(column[0].column)].width = width
    workbook.save(workbook_path)


def write_excel(
    path: Path,
    forecasts: pd.DataFrame,
    actuals: pd.DataFrame,
    corrections: pd.DataFrame,
    performance: pd.DataFrame,
    releases: pd.DataFrame,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    readme = pd.DataFrame(
        [
            ["Dataset", "Bank of Korea inflation forecasts and Seong-Lee (2025) bias corrections"],
            ["Generated", pd.Timestamp.utcnow().isoformat()],
            ["Forecast error", "actual minus BOK forecast"],
            ["Official correction scope", "h = 0, 1, 2, 3"],
            ["Historical actual vintage", "latest official / paper-comparable"],
            ["Notice", "Independent research output; not an official Bank of Korea forecast."],
        ],
        columns=["field", "value"],
    )
    legacy = forecasts.pivot_table(index="release_id", columns="target_period", values="bok_forecast", aggfunc="last")
    legacy = legacy.reindex(sorted(legacy.columns, key=period_order), axis=1)
    legacy.columns = [legacy_period(column) for column in legacy.columns]
    realized = actuals.set_index("target_period")["actual_latest"]
    realized.index = [legacy_period(period) for period in realized.index]
    legacy.loc["realized"] = realized
    legacy.reset_index(inplace=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        readme.to_excel(writer, sheet_name="README", index=False)
        forecasts.to_excel(writer, sheet_name="cpi_forecasts", index=False)
        actuals.to_excel(writer, sheet_name="cpi_actuals", index=False)
        corrections.to_excel(writer, sheet_name="corrections", index=False)
        performance.to_excel(writer, sheet_name="performance", index=False)
        releases.to_excel(writer, sheet_name="sources", index=False)
        legacy.to_excel(writer, sheet_name="cpi_legacy", index=False)
    _autosize(path)


def write_site_data(
    public_dir: Path,
    forecasts: pd.DataFrame,
    actuals: pd.DataFrame,
    corrections: pd.DataFrame,
    performance: pd.DataFrame,
    releases: pd.DataFrame,
    monthly: pd.DataFrame | None = None,
) -> None:
    data_dir = public_dir / "data"
    download_dir = public_dir / "downloads"
    data_dir.mkdir(parents=True, exist_ok=True)
    download_dir.mkdir(parents=True, exist_ok=True)
    forecasts.to_csv(data_dir / "forecasts.csv", index=False, encoding="utf-8-sig")
    performance.to_csv(data_dir / "performance.csv", index=False, encoding="utf-8-sig")
    corrections.to_csv(data_dir / "corrections.csv", index=False, encoding="utf-8-sig")
    actuals.to_csv(data_dir / "actuals.csv", index=False, encoding="utf-8-sig")
    releases.to_csv(data_dir / "releases.csv", index=False, encoding="utf-8-sig")

    latest_release = str(forecasts["release_id"].max()) if not forecasts.empty else None
    latest_forecasts = forecasts[forecasts["release_id"] == latest_release] if latest_release else forecasts.iloc[0:0]
    latest_corrections = corrections[corrections["release_id"] == latest_release] if latest_release else corrections.iloc[0:0]
    digest_payload = {
        "forecasts": _records(forecasts),
        "actuals": _records(actuals),
        "corrections": _records(corrections),
        "performance": _records(performance),
        "releases": _records(releases),
    }
    if monthly is not None and not monthly.empty:
        fields = ["observation_month", "latest_value", "base_year", "source_url"]
        digest_payload["monthly_cpi"] = _records(monthly.sort_values("observation_month")[fields])
    build_hash = hashlib.sha256(
        json.dumps(digest_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()[:12]
    now = pd.Timestamp.utcnow()
    next_candidates = [
        pd.Timestamp(year=year, month=month, day=1, tz="UTC")
        for year in (now.year, now.year + 1)
        for month in (2, 5, 8, 11)
        if pd.Timestamp(year=year, month=month, day=1, tz="UTC") > now
    ]
    next_release_month = min(next_candidates).strftime("%Y-%m")
    latest = {
        "release_id": latest_release,
        "generated_at": now.isoformat(),
        "build_hash": build_hash,
        "review_status": latest_forecasts["review_status"].iloc[0] if not latest_forecasts.empty else None,
        "forecasts": _records(latest_forecasts),
        "corrections": _records(latest_corrections),
    }
    (data_dir / "latest.json").write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")
    full = {
        "generated_at": latest["generated_at"],
        "build_hash": build_hash,
        "status": {
            "last_success": latest["generated_at"],
            "next_expected_release_month": next_release_month,
            "failures": [],
        },
        **digest_payload,
    }
    (data_dir / "site.json").write_text(json.dumps(full, ensure_ascii=False), encoding="utf-8")


def sync_processed(processed_dir: Path, **frames: pd.DataFrame) -> None:
    processed_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frame.to_csv(processed_dir / f"{name}.csv", index=False, encoding="utf-8-sig")


def copy_workbook_to_downloads(workbook: Path, public_dir: Path) -> None:
    destination = public_dir / "downloads" / "bokForecast.xlsx"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(workbook, destination)
