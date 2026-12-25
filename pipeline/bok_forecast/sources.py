from __future__ import annotations

import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs

import pdfplumber
import requests
from bs4 import BeautifulSoup

RSS_URLS = (
    "https://www.bok.or.kr/portal/bbs/B0000502/news.rss?menuNo=201265",
    "https://www.bok.or.kr/portal/bbs/P0002359/news.rss?menuNo=200066",
)
USER_AGENT = "BoK-Inflation-Monitor/1.0 (+https://github.com/EK-Seong/BoK_Forecast)"
NUMBER_RE = re.compile(r"(?<![\d.])-?\d+(?:\.\d+)?")
RELEASE_TITLE_RE = re.compile(r"(?P<year>20\d{2})\s*[년.]\s*(?P<month>\d{1,2})\s*월?")


class ExtractionError(RuntimeError):
    """Raised when a release cannot be verified without human review."""


@dataclass(frozen=True)
class ExtractedForecast:
    release_id: str
    target_period: str
    bok_forecast: float
    source_pdf_page: int
    source_table: str = "경제전망 요약표 / Economic Outlook Summary"


@dataclass(frozen=True)
class ExtractionPackage:
    release_id: str
    page_url: str
    pdf_url: str
    pdf_sha256: str
    status: str
    forecasts: tuple[ExtractedForecast, ...]
    evidence_text: str

    def to_json(self) -> dict[str, object]:
        payload = asdict(self)
        payload["forecasts"] = [asdict(item) for item in self.forecasts]
        return payload


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def discover_release_pages() -> list[dict[str, str]]:
    """Return recent economic-outlook page URLs from the official BOK feeds."""
    seen: set[str] = set()
    items: list[dict[str, str]] = []
    session = _session()
    for url in RSS_URLS:
        response = session.get(url, timeout=30)
        response.raise_for_status()
        root = ET.fromstring(response.content)
        for item in root.findall(".//item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if "경제전망" not in title or not link or link in seen:
                continue
            seen.add(link)
            items.append({"title": title, "page_url": link})
    return items


def release_id_from_title(title: str) -> str:
    match = RELEASE_TITLE_RE.search(title)
    if not match:
        raise ExtractionError(f"Release month not found in title: {title}")
    return f"{match.group('year')}{int(match.group('month')):02d}"


def new_summary_pages(items: list[dict[str, str]], known: set[str]) -> list[tuple[str, str]]:
    """One official summary per missing release. Never substitute a full report."""
    pending: dict[str, tuple[str, str]] = {}
    for item in items:
        url = urlparse(item["page_url"])
        if url.scheme != "https" or url.hostname != "www.bok.or.kr":
            continue
        if url.path != "/portal/bbs/B0000502/view.do":
            continue
        if not re.fullmatch(r"경제전망\s*\(\s*20\d\d\s*[년.]\s*\d{1,2}\s*월?\s*\)", item["title"]):
            continue
        release = release_id_from_title(item["title"])
        if release in known or release < "202408" or release[4:] not in {"02", "05", "08", "11"}:
            continue
        post = parse_qs(url.query).get("nttId", [""])[0]
        if not post.isdigit() or (release in pending and pending[release][0] != post):
            raise ExtractionError(f"Missing or ambiguous BOK post for {release}")
        pending[release] = post, item["page_url"]
    return [(release, pending[release][1]) for release in sorted(pending)]


def discover_pdf(page_url: str) -> str:
    response = _session().get(page_url, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    candidates: list[tuple[int, str]] = []
    for anchor in soup.find_all("a", href=True):
        href = urljoin(page_url, str(anchor["href"]))
        text = " ".join(anchor.get_text(" ", strip=True).split())
        if urlparse(href).hostname != "www.bok.or.kr" or not href.startswith("https://") or ".pdf" not in href.lower():
            continue
        score = 3 if "filesrc" in href.lower() else 0
        score += 2 if "보도자료" in text or "경제전망" in text else 0
        score += 2 if "요약" in text else 0
        score -= 1 if text.startswith("[보도자료]") else 0
        score -= 4 if "box" in text.lower() or "핵심" in text else 0
        candidates.append((score, href))
    if not candidates:
        raise ExtractionError(f"No PDF attachment found on {page_url}")
    return max(candidates, key=lambda item: item[0])[1]


def download_pdf(pdf_url: str) -> bytes:
    response = _session().get(pdf_url, timeout=60)
    response.raise_for_status()
    if not response.content.startswith(b"%PDF"):
        raise ExtractionError(f"Attachment is not a PDF: {pdf_url}")
    return response.content


def _line_numbers(line: str) -> list[float]:
    clean = re.sub(r"\[[^\]]*\]", "", line)
    clean = re.sub(r"\([^)]*[+―-][^)]*\)", "", clean)
    suffix = re.split(r"소비자\s*물가(?:\s*상승률)?(?:\(%\))?", clean, maxsplit=1)[-1]
    suffix = re.sub(r"^\s*\d+\)\s*", "", suffix)
    return [float(value) for value in NUMBER_RE.findall(suffix)]


def parse_summary_text(text: str, release_id: str, page_number: int) -> tuple[ExtractedForecast, ...]:
    year, month = int(release_id[:4]), int(release_id[4:])
    if month not in {2, 5, 8, 11}:
        raise ExtractionError(f"Unsupported outlook month: {release_id}")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    row = next(
        (line for line in lines if re.search(r"소비자\s*물가(?:\s*상승률)?", line) and len(_line_numbers(line)) >= 7),
        None,
    )
    if row is None:
        raise ExtractionError("CPI half-year row not found in summary table")
    values = _line_numbers(row)
    if any(value < -5 or value > 15 for value in values):
        raise ExtractionError(f"CPI value outside validation range: {values}")
    # The 2026 summer and autumn summary tables contain the previous
    # annual rate, two half-year/annual groups, and optionally a third year.
    if release_id >= "202608":
        if len(values) not in {7, 8}:
            raise ExtractionError("Unexpected number of cells in the CPI row")
        if month != 2:
            for i in (1, 4):
                if abs((values[i] + values[i + 1]) / 2 - values[i + 2]) > 0.151:
                    raise ExtractionError("Annual and half-year CPI values disagree")

    if month == 2:
        selected = [(f"{year}H1", values[-4]), (f"{year}H2", values[-3])]
    else:
        selected = [
            (f"{year}H1", values[1]),
            (f"{year}H2", values[2]),
            (f"{year + 1}H1", values[4]),
            (f"{year + 1}H2", values[5]),
        ]
        if month in {8, 11}:
            selected = selected[1:]
    return tuple(
        ExtractedForecast(release_id, period, round(value, 1), page_number)
        for period, value in selected
    )


def _parse_legacy_summary_tables(
    page: pdfplumber.page.Page, release_id: str, page_number: int
) -> tuple[ExtractedForecast, ...]:
    """Read a known legacy layout whose Korean row labels are stored as outlines.

    In late-2025 summary PDFs pdfplumber can recover the header and numeric cells,
    but not the row-label glyphs.  The CPI row is the fifth ruled table following
    the header in that layout.  This deliberately narrow fallback is only accepted
    when the expected header and a complete numeric row are both present; every
    resulting package remains ``needs_review``.
    """
    tables = page.extract_tables() or []
    if len(tables) < 5:
        raise ExtractionError("Legacy summary table structure not found")
    header = " ".join(str(cell or "") for row in tables[0] for cell in row)
    if not all(label in header for label in ("연간", "상반", "하반")):
        raise ExtractionError("Legacy summary table header is incomplete")
    row = " ".join(str(cell or "") for row in tables[4] for cell in row)
    synthetic = f"소비자물가 상승률(%) {row}"
    return parse_summary_text(synthetic, release_id, page_number)


def parse_automatic_summary(text: str, release_id: str, page_number: int) -> tuple[ExtractedForecast, ...]:
    """Only accept directly labelled CPI cells in a recognised year/half-year layout."""
    year, month = int(release_id[:4]), int(release_id[4:])
    start = year - (2 if month == 2 else 1)
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    rows = [i for i, line in enumerate(lines)
            if re.match(r"^소비자\s*물가\s*상승률\s*\(%\)", line)]
    if len(rows) != 1:
        raise ExtractionError("Expected exactly one labelled CPI inflation row")
    i = rows[0]
    values = _line_numbers(lines[i])
    expected_count = 8 if month in {2, 11} else 7
    if len(values) != expected_count:
        raise ExtractionError("Unrecognised CPI column count")
    years = [str(start + j) for j in range(4 if expected_count == 8 else 3)]
    expected = ["연간", "상반", "하반", "연간", "상반", "하반", "연간", "연간"][:expected_count]
    headers = [j for j, line in enumerate(lines[:i]) if re.findall("상반|하반|연간", line) == expected]
    if len(headers) != 1 or not any(
        re.findall(r"20\d{2}", line) == years for line in lines[max(0, headers[0]-3):headers[0]]
    ):
        raise ExtractionError("Unexpected outlook years or half-year column order")
    for j in (1, 4):
        if abs((values[j] + values[j+1]) / 2 - values[j+2]) > 0.151:
            raise ExtractionError("Annual and half-year CPI values disagree")
    return parse_summary_text(lines[i], release_id, page_number)


def extract_pdf_bytes(pdf_bytes: bytes, release_id: str, page_url: str, pdf_url: str,
                      *, automatic: bool = False) -> ExtractionPackage:
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for index, page in enumerate(pdf.pages):
            layout_text = page.extract_text(layout=True) or ""
            plain_text = page.extract_text(layout=False) or ""
            text = layout_text if "소비자" in layout_text else plain_text
            if (
                "연간" not in text
                or "상반" not in text
                or "하반" not in text
            ):
                continue
            if automatic:
                if not re.search(r"소비자\s*물가\s*상승률\s*\(%\)", text):
                    continue
                forecasts = parse_automatic_summary(text, release_id, index + 1)
            else:
                try:
                    forecasts = parse_summary_text(text, release_id, index + 1)
                except ExtractionError:
                    try:
                        forecasts = _parse_legacy_summary_tables(page, release_id, index + 1)
                    except ExtractionError:
                        continue
            evidence = "\n".join(
                line for line in text.splitlines() if "소비자" in line or re.search(r"20\d{2}", line)
            )[:5000]
            return ExtractionPackage(
                release_id=release_id,
                page_url=page_url,
                pdf_url=pdf_url,
                pdf_sha256=hashlib.sha256(pdf_bytes).hexdigest(),
                status="auto_validated" if automatic else "needs_review",
                forecasts=forecasts,
                evidence_text=evidence,
            )
    raise ExtractionError("No internally consistent CPI summary table was found")


def extract_release(release_id: str, page_url: str) -> ExtractionPackage:
    pdf_url = discover_pdf(page_url)
    return extract_pdf_bytes(download_pdf(pdf_url), release_id, page_url, pdf_url)


def write_review_package(package: ExtractionPackage, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(package.to_json(), ensure_ascii=False, indent=2), encoding="utf-8")


def write_evidence_image(pdf_bytes: bytes, page_number: int, destination: Path) -> None:
    """Render the cited PDF page for review; the image is never published."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        pdf.pages[page_number - 1].to_image(resolution=150).save(destination, format="PNG")
