from __future__ import annotations

import re
from datetime import date

PERIOD_RE = re.compile(r"^(?P<year>\d{4})H(?P<half>[12])$")
LEGACY_PERIOD_RE = re.compile(r"^(?P<year>\d{4})(?P<half>[fs])$")


def normalize_period(value: str) -> str:
    text = str(value).strip()
    if PERIOD_RE.match(text):
        return text
    match = LEGACY_PERIOD_RE.match(text.lower())
    if not match:
        raise ValueError(f"Invalid half-year period: {value!r}")
    half = "1" if match.group("half") == "f" else "2"
    return f"{match.group('year')}H{half}"


def legacy_period(value: str) -> str:
    period = normalize_period(value)
    match = PERIOD_RE.match(period)
    assert match
    suffix = "f" if match.group("half") == "1" else "s"
    return f"{match.group('year')}{suffix}"


def period_order(value: str) -> int:
    match = PERIOD_RE.match(normalize_period(value))
    assert match
    return int(match.group("year")) * 2 + int(match.group("half")) - 1


def actual_available_date(value: str) -> date:
    match = PERIOD_RE.match(normalize_period(value))
    assert match
    year = int(match.group("year"))
    if match.group("half") == "1":
        return date(year, 7, 1)
    return date(year + 1, 1, 1)


def release_date(release_id: str) -> date:
    text = str(release_id).strip().replace("-", "")
    if not re.fullmatch(r"\d{6}", text):
        raise ValueError(f"Invalid release id: {release_id!r}")
    return date(int(text[:4]), int(text[4:]), 1)


def horizon_quarters(release_id: str, target_period: str) -> int:
    """Map release month and target half-year to the paper's quarter horizon.

    The realization date is July 1 for H1 and January 1 for H2. A release
    within three months of that date is h=0, three-to-six months is h=1, etc.
    """

    origin = release_date(release_id)
    realization = actual_available_date(target_period)
    months = (realization.year - origin.year) * 12 + realization.month - origin.month
    if months < 0:
        return -1
    # The paper numbers the April/May and October/November nowcasts h=0.
    # This boundary also maps the earlier semi-annual December releases to h=2
    # (rather than h=1), matching the archived evaluation matrices.
    return max(0, (months - 1) // 3)


def inflation_target(target_period: str) -> float:
    """Inflation-target midpoint used by the replication code."""

    period = normalize_period(target_period)
    year = int(period[:4])
    if year == 2000:
        return 2.5
    if year < 2016:
        return 3.0
    return 2.0
