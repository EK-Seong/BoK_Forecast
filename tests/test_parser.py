import pytest

from bok_forecast.sources import ExtractionError, parse_automatic_summary, parse_summary_text, new_summary_pages


FEB = """2024 2025 2026e) 2027e)
연간 상반 하반1) 연간1)2) 상반 하반 연간2) 연간2)
소비자물가 상승률(%)3) 2.3 2.1 2.2 2.1[ - ] … 2.1 2.2 2.2[+0.1] 2.0[ - ] …"""


def test_automatic_february_layout():
    assert [(item.target_period, item.bok_forecast) for item in parse_automatic_summary(FEB, "202602", 14)] == [
        ("2026H1", 2.1), ("2026H2", 2.2)
    ]


@pytest.mark.parametrize("bad", [
    FEB.replace("2026e)", "2023e)"), FEB.replace("상반 하반", "하반 상반"),
    FEB.replace("2.2[+0.1]", "3.1[+0.1]"), FEB.replace("2.0[ - ]", ""),
    FEB.replace("소비자", "근원소비자"), FEB + "\n" + FEB.splitlines()[-1]
])
def test_automatic_parser_rejects_unknown_columns_and_ambiguous_rows(bad):
    with pytest.raises(ExtractionError):
        parse_automatic_summary(bad, "202602", 14)


@pytest.mark.parametrize(
    ("release_id", "row", "expected"),
    [
        ("202608", "소비자물가 상승률(%) 2.1 2.5 2.8 2.7 [-] 2.3 2.2 2.3 [-]", [("2026H2", 2.8), ("2027H1", 2.3), ("2027H2", 2.2)]),
        ("202611", "소비자물가 상승률(%) 2.1 2.5 2.9 2.7 [-] 2.5 2.3 2.4 [+0.1] 2.1", [("2026H2", 2.9), ("2027H1", 2.5), ("2027H2", 2.3)]),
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


def test_one_summary_per_release_including_missed_months():
    url = "https://www.bok.or.kr/portal/bbs/B0000502/view.do?nttId=11064211"
    item = {"title": "경제전망(2026년 8월)", "page_url": url}
    full = {"title": "경제전망보고서(2026년 8월)", "page_url": url.replace("B0000502", "P0002359")}
    assert new_summary_pages([item, full, item], {"202605", "202611"}) == [("202608", url)]
    assert not new_summary_pages([item], {"202608"})
    with pytest.raises(ExtractionError):
        new_summary_pages([item, dict(item, page_url=url+"0")], set())


def test_reject_inconsistent_annual_values():
    with pytest.raises(ExtractionError):
        parse_summary_text("소비자물가 상승률(%) 2.1 2.5 2.9 3.7 2.5 2.3 2.4 2.1", "202611", 11)
