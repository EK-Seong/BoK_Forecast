import pytest

from bok_forecast.sources import ExtractionError, parse_summary_text


@pytest.mark.parametrize(
    ("release_id", "row", "expected"),
    [
        ("202408", "소비자물가 상승률(%) 2.4 2.3 2.2 2.3 2.2 2.1 2.2", [("2024H2", 2.2), ("2025H1", 2.2), ("2025H2", 2.1)]),
        ("202511", "소비자물가 상승률(%) 2.3 2.1 2.1 2.1 2.0 2.1 2.1 2.0", [("2025H2", 2.1), ("2026H1", 2.0), ("2026H2", 2.1)]),
        ("202605", "소비자물가 상승률(%) 2.3 2.5 3.0 2.8 2.4 2.1 2.3", [("2026H1", 2.5), ("2026H2", 3.0), ("2027H1", 2.4), ("2027H2", 2.1)]),
        ("202602", "소비자물가 상승률(%) 2.3 2.0 2.0 2.1 2.2 2.1 2.0", [("2026H1", 2.1), ("2026H2", 2.2)]),
    ],
)
def test_summary_layout_fixtures(release_id, row, expected):
    parsed = parse_summary_text(row, release_id, 10)
    assert [(item.target_period, item.bok_forecast) for item in parsed] == expected


def test_parser_fails_closed_when_row_missing():
    with pytest.raises(ExtractionError):
        parse_summary_text("경제전망 요약 2026", "202605", 1)
