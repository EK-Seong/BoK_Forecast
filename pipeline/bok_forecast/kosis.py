from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re

import pandas as pd
import requests

KOSIS_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
TABLE_ID = "DT_1J22003"
SOURCE_URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1J22003"
VINTAGE_COLUMNS = [
    "observation_month", "cpi_index", "base_year", "collected_at", "first_value",
    "latest_value", "is_official_first_release", "source_url",
]


def fetch_monthly_cpi(api_key: str, start: str, end: str) -> pd.DataFrame:
    params = {
        "method": "getList", "apiKey": api_key, "orgId": "101", "tblId": TABLE_ID,
        "itmId": "T", "objL1": "ALL", "prdSe": "M", "startPrdDe": start,
        "endPrdDe": end, "format": "json", "jsonVD": "Y",
    }
    try:
        response = requests.get(KOSIS_URL, params=params, timeout=60, allow_redirects=False)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException:
        # Do not print a request URL containing the API key in public CI logs.
        raise RuntimeError("KOSIS request failed; check service availability and credentials") from None
    if isinstance(payload, dict) and payload.get("err"):
        raise RuntimeError("KOSIS API rejected this request; check credentials and table identifiers")
    rows = payload if isinstance(payload, list) else payload.get("data", [])
    parsed = []
    for row in rows:
        if row.get("C1_NM", "").strip() != "전국":
            continue
        if (row.get("ITM_ID"), row.get("TBL_ID"), row.get("PRD_SE")) != ("T", TABLE_ID, "M"):
            raise RuntimeError("Unexpected KOSIS CPI series")
        unit = re.search(r"(\d{4})\s*[＝=]\s*100", str(row.get("UNIT_NM", "")))
        if not unit:
            raise RuntimeError("Unrecognized CPI base year")
        period, value = str(row.get("PRD_DE", "")), row.get("DT")
        if len(period) == 6 and value not in {None, "", "-"}:
            parsed.append({
                "observation_month": period,
                "cpi_index": float(str(value).replace(",", "")),
                "base_year": unit.group(1),
            })
    if not parsed:
        raise RuntimeError("KOSIS returned no total-index monthly CPI observations")
    frame = pd.DataFrame(parsed).sort_values("observation_month")
    if frame.base_year.nunique() != 1 or not frame.observation_month.between(start, end).all():
        raise RuntimeError("Mixed base years or unexpected CPI observation months")
    if frame.observation_month.duplicated().any() or not frame.cpi_index.between(1, 1000).all():
        raise RuntimeError("Unexpected KOSIS series: require one valid national CPI per month")
    return frame


def upsert_vintages(path: Path, observations: pd.DataFrame, collected_at: str | None = None) -> pd.DataFrame:
    timestamp = collected_at or datetime.now(timezone.utc).isoformat()
    if path.exists():
        existing = pd.read_csv(path, dtype={"observation_month": str, "base_year": str})
    else:
        existing = pd.DataFrame(columns=VINTAGE_COLUMNS)
    indexed = {str(row.observation_month): row._asdict() for row in existing.itertuples(index=False)}
    for row in observations.itertuples(index=False):
        month, value = str(row.observation_month), float(row.cpi_index)
        prior = indexed.get(month)
        if prior:
            if prior["latest_value"] == value and prior["base_year"] == str(row.base_year):
                continue
            prior.update({"cpi_index": value, "latest_value": value, "base_year": str(row.base_year), "collected_at": timestamp})
        else:
            indexed[month] = {
                "observation_month": month, "cpi_index": value, "base_year": str(row.base_year),
                "collected_at": timestamp, "first_value": value, "latest_value": value,
                "is_official_first_release": False, "source_url": SOURCE_URL,
            }
    result = pd.DataFrame(indexed.values(), columns=VINTAGE_COLUMNS).sort_values("observation_month")
    path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(path, index=False, encoding="utf-8-sig")
    return result


def halfyear_actuals(vintages: pd.DataFrame, value_column: str = "latest_value") -> pd.DataFrame:
    frame = vintages.copy()
    if value_column == "first_value":
        confirmed = frame["is_official_first_release"].astype(str).str.lower().eq("true")
        frame = frame[confirmed].copy()
    frame["date"] = pd.to_datetime(frame["observation_month"], format="%Y%m")
    frame["year"], frame["half"] = frame["date"].dt.year, frame["date"].dt.month.map(lambda month: 1 if month <= 6 else 2)
    sums = frame.groupby(["year", "half"])[value_column].agg(["sum", "count"]).reset_index()
    lookup = {(int(row.year), int(row.half)): row for row in sums.itertuples()}
    rows = []
    for (year, half), current in lookup.items():
        previous = lookup.get((year - 1, half))
        if current.count == 6 and previous is not None and previous.count == 6:
            rows.append({"target_period": f"{year}H{half}", "actual": 100.0 * (float(current.sum) / float(previous.sum) - 1.0)})
    return pd.DataFrame(rows, columns=["target_period", "actual"])
