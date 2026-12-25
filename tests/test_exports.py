from openpyxl import load_workbook


def test_public_contract_and_workbook_sheets_exist(root):
    for relative in [
        "public/data/latest.json", "public/data/forecasts.csv",
        "public/data/performance.csv", "public/downloads/bokForecast.xlsx",
    ]:
        assert (root / relative).is_file()
    workbook = load_workbook(root / "public" / "downloads" / "bokForecast.xlsx", read_only=True)
    assert {"README", "cpi_forecasts", "cpi_actuals", "corrections", "performance", "sources"} <= set(workbook.sheetnames)
