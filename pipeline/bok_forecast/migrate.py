from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from .schema import horizon_quarters, normalize_period, period_order, release_date

RELEASE_RE = re.compile(r"^\d{6}$")


def _number(value: object) -> float | None:
    if value is None or pd.isna(value) or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def migrate_legacy_workbook(workbook: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sheets = pd.ExcelFile(workbook).sheet_names
    sheet = "cpi" if "cpi" in sheets else "cpi_legacy"
    frame = pd.read_excel(workbook, sheet_name=sheet, header=None)
    header = frame.iloc[0]
    target_columns: dict[int, str] = {}
    for column, value in header.items():
        try:
            target_columns[column] = normalize_period(str(value))
        except ValueError:
            continue

    forecasts: list[dict[str, object]] = []
    actuals: list[dict[str, object]] = []
    release_ids: set[str] = set()

    for _, row in frame.iloc[1:].iterrows():
        marker = str(row.iloc[0]).strip()
        if marker.lower() == "realized":
            for column, target_period in target_columns.items():
                value = _number(row.iloc[column])
                if value is None:
                    continue
                actuals.append(
                    {
                        "target_period": target_period,
                        "period_order": period_order(target_period),
                        "actual_latest": round(value, 6),
                        "actual_first_release": pd.NA,
                        "vintage_type": "historical_latest",
                        "source": "legacy_workbook",
                    }
                )
            continue

        release_id = marker[:-2] if marker.endswith(".0") else marker
        if not RELEASE_RE.match(release_id):
            continue
        release_ids.add(release_id)
        for column, target_period in target_columns.items():
            value = _number(row.iloc[column])
            if value is None:
                continue
            horizon = horizon_quarters(release_id, target_period)
            forecasts.append(
                {
                    "release_id": release_id,
                    "release_date": release_date(release_id).isoformat(),
                    "target_period": target_period,
                    "period_order": period_order(target_period),
                    "issue_order": 1 if horizon % 2 else 2,
                    "horizon_quarters": horizon,
                    "bok_forecast": round(value, 6),
                    "source_page_url": "",
                    "source_pdf_url": "",
                    "source_pdf_page": pd.NA,
                    "source_table": "legacy cpi sheet",
                    "review_status": "migrated",
                }
            )

    releases = pd.DataFrame(
        [
            {
                "release_id": release_id,
                "release_date": release_date(release_id).isoformat(),
                "page_url": "",
                "pdf_url": "",
                "pdf_sha256": "",
                "extraction_status": "migrated",
                "reviewed_by": "legacy_workbook",
                "reviewed_at": "",
            }
            for release_id in sorted(release_ids)
        ]
    )
    return pd.DataFrame(forecasts), pd.DataFrame(actuals), releases


def merge_manual_backfill(forecasts: pd.DataFrame, releases: pd.DataFrame, path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not path.exists():
        return forecasts, releases
    backfill = pd.read_csv(path, dtype={"release_id": str})
    if backfill.empty:
        return forecasts, releases
    backfill["target_period"] = backfill["target_period"].map(normalize_period)
    backfill["period_order"] = backfill["target_period"].map(period_order)
    backfill["release_date"] = backfill["release_id"].map(lambda value: release_date(value).isoformat())
    backfill["horizon_quarters"] = backfill.apply(
        lambda row: horizon_quarters(row["release_id"], row["target_period"]), axis=1
    )
    backfill["issue_order"] = backfill["horizon_quarters"].map(lambda value: 1 if value % 2 else 2)
    backfill["source_pdf_page"] = backfill.get("source_pdf_page", pd.Series(pd.NA, index=backfill.index))
    backfill["source_table"] = backfill.get("source_table", "BOK inflation outlook table")
    backfill["review_status"] = backfill.get("review_status", "needs_review")
    backfill.rename(columns={"page_url": "source_page_url", "pdf_url": "source_pdf_url"}, inplace=True)
    required = list(forecasts.columns)
    for column in required:
        if column not in backfill:
            backfill[column] = pd.NA
    combined = pd.concat([forecasts, backfill[required]], ignore_index=True)
    combined.drop_duplicates(["release_id", "target_period"], keep="last", inplace=True)

    release_rows = []
    for release_id, group in backfill.groupby("release_id"):
        first = group.iloc[0]
        release_rows.append(
            {
                "release_id": release_id,
                "release_date": release_date(release_id).isoformat(),
                "page_url": first.get("source_page_url", ""),
                "pdf_url": first.get("source_pdf_url", ""),
                "pdf_sha256": first.get("pdf_sha256", ""),
                "extraction_status": first["review_status"],
                "reviewed_by": first.get("reviewed_by", ""),
                "reviewed_at": first.get("reviewed_at", ""),
            }
        )
    releases = pd.concat([releases, pd.DataFrame(release_rows)], ignore_index=True)
    releases.drop_duplicates("release_id", keep="last", inplace=True)
    return combined.sort_values(["release_id", "target_period"]), releases.sort_values("release_id")
