import json

from openpyxl import load_workbook


def test_published_series_and_corrections_are_complete(root):
    folder = root / "public/data"
    site = json.loads((folder / "site.json").read_text("utf-8"))
    latest = json.loads((folder / "latest.json").read_text("utf-8"))
    assert site["build_hash"] == latest["build_hash"]
    months = [row["observation_month"] for row in site["monthly_cpi"]]
    assert months and months == sorted(set(months))
    assert latest["release_id"] == max(item["release_id"] for item in site["forecasts"])
    methods = {"ar1", "me", "sd_ar1", "sd_me"}
    for item in latest["forecasts"]:
        estimates = [row for row in latest["corrections"] if row["target_period"] == item["target_period"]]
        expected = methods if item["horizon_quarters"] in range(4) else set()
        assert {row["method"] for row in estimates} == expected
        assert len(estimates) == len(expected)
        assert all(row["corrected_forecast"] is not None for row in estimates)


def test_public_contract_and_workbook_sheets_exist(root):
    for relative in [
        "public/data/latest.json", "public/data/forecasts.csv",
        "public/data/performance.csv", "public/downloads/bokForecast.xlsx",
    ]:
        assert (root / relative).is_file()
    workbook = load_workbook(root / "public" / "downloads" / "bokForecast.xlsx", read_only=True)
    assert {"README", "cpi_forecasts", "cpi_actuals", "corrections", "performance", "sources"} <= set(workbook.sheetnames)
