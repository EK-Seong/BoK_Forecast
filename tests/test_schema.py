from bok_forecast.schema import horizon_quarters, normalize_period, period_order


def test_period_normalization_and_order():
    assert normalize_period("2024f") == "2024H1"
    assert normalize_period("2024s") == "2024H2"
    assert period_order("2024H2") == period_order("2024H1") + 1


def test_paper_horizon_schedule():
    assert horizon_quarters("202605", "2026H1") == 0
    assert horizon_quarters("202602", "2026H1") == 1
    assert horizon_quarters("202605", "2026H2") == 2
    assert horizon_quarters("202602", "2026H2") == 3
    assert horizon_quarters("200112", "2002H1") == 2
