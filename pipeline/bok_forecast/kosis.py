from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import time

import pandas as pd
import requests

KOSIS_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
TABLE_ID = "DT_1M25003"
SOURCE_URL = f"https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId={TABLE_ID}"
VINTAGE_COLUMNS = [
    "observation_month", "cpi_index", "base_year", "collected_at", "first_value",
    "latest_value", "is_official_first_release", "source_url", "first_base_year",
    "first_source_url", "first_collected_at",
]


def fetch_monthly_cpi(api_key: str, start: str, end: str) -> pd.DataFrame:
    params = {
        "method": "getList", "apiKey": api_key.strip(), "orgId": "101", "tblId": TABLE_ID,
        "itmId": "T", "objL1": "T10", "prdSe": "M", "startPrdDe": start,
        "endPrdDe": end, "format": "json", "jsonVD": "Y",
    }
    for attempt in range(3):
        try:
            response = requests.get(KOSIS_URL, params=params, timeout=(15, 60), allow_redirects=False)
            response.raise_for_status()
            payload = response.json()
            break
        except requests.RequestException as exc:
            # A requests exception can contain the full URL and API key.
            status = exc.response.status_code if exc.response is not None else None
            transient = isinstance(exc, (requests.Timeout, requests.ConnectionError)) or status in {
                408, 429, 500, 502, 503, 504,
            }
            reason = f"HTTP {status}" if status else type(exc).__name__
            if not transient or attempt == 2:
                raise RuntimeError(f"KOSIS request failed ({reason})") from None
            print(f"Transient KOSIS failure ({reason}); retrying", flush=True)
            time.sleep(5 * (2 ** attempt))
    if isinstance(payload, dict) and payload.get("err"):
        code = str(payload["err"])
        safe_code = code if re.fullmatch(r"[0-9]{1,3}", code) else "unknown"
        raise RuntimeError(f"KOSIS error {safe_code}; check credentials or table identifiers")
    rows = payload if isinstance(payload, list) else payload.get("data", [])
    parsed = []
    for row in rows:
        if row.get("C1_NM", "").strip() != "전국" or row.get("C1") != "T10":
            continue
        if (row.get("ITM_ID"), row.get("TBL_ID"), row.get("PRD_SE")) != ("T", TABLE_ID, "M"):
            raise RuntimeError("Unexpected KOSIS CPI series")
        # 2025-base responses may specify the index base only in ITM_NM.
        units = " ".join(str(row.get(k, "")) for k in ("UNIT_NM", "ITM_NM", "TBL_NM"))
        bases = set(re.findall(r"(\d{4})\s*년?\s*[＝=]\s*100", units))
        if bases != {"2025"}:
            raise RuntimeError("Unrecognized or inconsistent CPI base year")
        period, value = str(row.get("PRD_DE", "")), row.get("DT")
        if len(period) == 6 and value not in {None, "", "-"}:
            parsed.append({
                "observation_month": period,
                "cpi_index": float(str(value).replace(",", "")),
                "base_year": "2025",
            })
    if not parsed:
        raise RuntimeError("KOSIS returned no total-index monthly CPI observations")
    frame = pd.DataFrame(parsed).sort_values("observation_month")
    if frame.base_year.nunique() != 1 or not frame.observation_month.between(start, end).all():
        raise RuntimeError("Mixed base years or unexpected CPI observation months")
    if frame.observation_month.duplicated().any() or not frame.cpi_index.between(1, 1000).all():
        raise RuntimeError("Unexpected KOSIS series: require one valid national CPI per month")
    expected = pd.period_range(start, frame.observation_month.iloc[-1], freq="M").strftime("%Y%m")
    if frame.observation_month.tolist() != expected.tolist():
        raise RuntimeError("Missing month in national CPI history")
    if frame.cpi_index.pct_change().abs().gt(0.05).any():
        raise RuntimeError("Unusual monthly CPI movement; verify before publishing")
    return frame


def upsert_vintages(path: Path, observations: pd.DataFrame, collected_at: str | None = None) -> pd.DataFrame:
    timestamp = collected_at or datetime.now(timezone.utc).isoformat()
    if path.exists():
        existing = pd.read_csv(path, dtype={"observation_month": str, "base_year": str, "first_base_year": str})
    else:
        existing = pd.DataFrame(columns=VINTAGE_COLUMNS)
    if existing.observation_month.duplicated().any():
        raise RuntimeError("Duplicate stored CPI observation month")
    if not existing.empty and str(observations.observation_month.max()) < existing.observation_month.max():
        raise RuntimeError("KOSIS response ends before the last stored observation")
    indexed = {str(row.observation_month): row._asdict() for row in existing.itertuples(index=False)}
    for prior in indexed.values():
        if "first_base_year" not in prior:
            # Archive the observable legacy snapshot, not an inferred first publication.
            if pd.isna(prior["first_value"]):
                prior["first_value"] = prior["latest_value"]
                prior["is_official_first_release"] = False
            prior["first_base_year"] = prior["base_year"]
            prior["first_source_url"] = prior["source_url"]
            prior["first_collected_at"] = prior["collected_at"]
    for row in observations.itertuples(index=False):
        month, value = str(row.observation_month), float(row.cpi_index)
        prior = indexed.get(month)
        if prior:
            if prior["latest_value"] == value and prior["base_year"] == str(row.base_year):
                continue
            prior.update({"cpi_index": value, "latest_value": value, "base_year": str(row.base_year),
                          "collected_at": timestamp, "source_url": SOURCE_URL})
        else:
            indexed[month] = {
                "observation_month": month, "cpi_index": value, "base_year": str(row.base_year),
                "collected_at": timestamp, "first_value": value, "latest_value": value,
                "is_official_first_release": False, "source_url": SOURCE_URL,
                "first_base_year": str(row.base_year), "first_source_url": SOURCE_URL,
                "first_collected_at": timestamp,
            }
    result = pd.DataFrame(indexed.values(), columns=VINTAGE_COLUMNS).sort_values("observation_month")
    if result.base_year.nunique() != 1:
        raise RuntimeError("Rebase requires a complete replacement series; old file left unchanged")
    path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(path, index=False, encoding="utf-8")
    return result


def halfyear_actuals(vintages: pd.DataFrame, value_column: str = "latest_value") -> pd.DataFrame:
    frame = vintages.copy()
    if value_column == "first_value":
        confirmed = frame["is_official_first_release"].astype(str).str.lower().eq("true")
        frame = frame[confirmed].copy()
    if frame.observation_month.duplicated().any():
        raise ValueError("Duplicate CPI observation month")
    basis = "first_base_year" if value_column == "first_value" and "first_base_year" in frame else "base_year"
    if basis in frame:
        frame["basis"] = frame[basis].astype(str)
    else:
        frame["basis"] = "unspecified"
    frame["date"] = pd.to_datetime(frame["observation_month"], format="%Y%m")
    frame["year"], frame["half"] = frame["date"].dt.year, frame["date"].dt.month.map(lambda month: 1 if month <= 6 else 2)
    sums = frame.groupby(["year", "half"])[value_column].agg(["sum", "count"]).reset_index()
    lookup = {(int(row.year), int(row.half)): row for row in sums.itertuples()}
    rows = []
    for (year, half), current in lookup.items():
        previous = lookup.get((year - 1, half))
        if current.count == 6 and previous is not None and previous.count == 6:
            pair = frame[(frame.half == half) & frame.year.isin([year - 1, year])]
            if pair.basis.nunique() != 1:
                continue
            rows.append({"target_period": f"{year}H{half}", "actual": 100.0 * (float(current.sum) / float(previous.sum) - 1.0)})
    return pd.DataFrame(rows, columns=["target_period", "actual"])
