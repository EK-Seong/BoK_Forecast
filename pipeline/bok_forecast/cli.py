from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

from .kosis import fetch_monthly_cpi, upsert_vintages
from .pipeline import build
from .sources import (
    discover_release_pages,
    discover_pdf,
    new_summary_pages,
    download_pdf,
    extract_pdf_bytes,
    extract_release,
    write_evidence_image,
    write_review_package,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="BoK inflation forecast pipeline")
    parser.add_argument(
        "command",
        choices=["build", "extract-bok", "monitor-bok", "update-kosis", "validate-backfill"],
        nargs="?",
        default="build",
    )
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--release-id")
    parser.add_argument("--page-url")
    parser.add_argument("--start", default="202301")
    parser.add_argument("--end", default=pd.Timestamp.today().strftime("%Y%m"))
    args = parser.parse_args()
    if args.command == "build":
        print(json.dumps(build(args.root.resolve()), ensure_ascii=False, indent=2))
    elif args.command == "extract-bok":
        if not args.release_id or not args.page_url:
            parser.error("extract-bok requires --release-id and --page-url")
        package = extract_release(args.release_id, args.page_url)
        destination = args.root / "data" / "review" / f"{args.release_id}.json"
        write_review_package(package, destination)
        print(json.dumps(package.to_json(), ensure_ascii=False, indent=2))
    elif args.command == "update-kosis":
        api_key = os.environ.get("KOSIS_API_KEY")
        if not api_key:
            parser.error("KOSIS_API_KEY environment variable is required")
        observations = fetch_monthly_cpi(api_key, args.start, args.end)
        frame = upsert_vintages(args.root / "data" / "cpi_vintages.csv", observations)
        print(json.dumps({"observations": len(frame), "through": str(frame.observation_month.max()),
                          "base_year": str(frame.base_year.iloc[-1])}, ensure_ascii=False))
    elif args.command == "monitor-bok":
        path = args.root / "data" / "manual_backfill.csv"
        backfill = pd.read_csv(path, dtype={"release_id": str})
        known = set(backfill["release_id"].astype(str))
        known.update(pd.read_csv(args.root / "data" / "releases.csv", dtype=str)["release_id"])
        summaries = new_summary_pages(discover_release_pages(), set())
        if not summaries:
            raise RuntimeError("BOK RSS returned no recognised economic outlook summaries")
        candidates = [(key, url) for key, url in summaries if key not in known]
        print(json.dumps({"latest_summary": summaries[-1][0], "latest_stored": max(known)}))
        added = []
        for release_id, page_url in candidates:
            if release_id <= max(known) or release_id > pd.Timestamp.now(tz="Asia/Seoul").strftime("%Y%m"):
                raise RuntimeError("Unexpected past or future outlook; investigate before backfilling")
            pdf_url = discover_pdf(page_url)
            pdf_bytes = download_pdf(pdf_url)
            package = extract_pdf_bytes(pdf_bytes, release_id, page_url, pdf_url, automatic=True)
            if package.pdf_sha256 in set(backfill.pdf_sha256) | {row["pdf_sha256"] for row in added}:
                raise RuntimeError(f"Duplicate PDF attached to {release_id}; verify the original")
            review_dir = args.root / "data" / "review"
            write_review_package(package, review_dir / f"{release_id}.json")
            write_evidence_image(
                pdf_bytes, package.forecasts[0].source_pdf_page, review_dir / f"{release_id}.png"
            )
            for item in package.forecasts:
                added.append(
                    {
                        "release_id": release_id,
                        "target_period": item.target_period,
                        "bok_forecast": item.bok_forecast,
                        "page_url": package.page_url,
                        "pdf_url": package.pdf_url,
                        "source_pdf_page": item.source_pdf_page,
                        "source_table": item.source_table,
                        "review_status": package.status,
                        "reviewed_by": "",
                        "reviewed_at": "",
                        "pdf_sha256": package.pdf_sha256,
                    }
                )
        if added:
            combined = pd.concat([backfill, pd.DataFrame(added)], ignore_index=True)
            combined.drop_duplicates(["release_id", "target_period"], keep="last", inplace=True)
            combined.to_csv(path, index=False, encoding="utf-8")
            build(args.root.resolve())
        print(json.dumps({"new_releases": sorted({row["release_id"] for row in added}), "rows": len(added)}, ensure_ascii=False))
    elif args.command == "validate-backfill":
        backfill = pd.read_csv(args.root / "data" / "manual_backfill.csv", dtype={"release_id": str})
        results = []
        for release_id, group in backfill.groupby("release_id", sort=True):
            try:
                first = group.iloc[0]
                pdf_url = str(first.get("pdf_url", "")).strip()
                if pdf_url and pdf_url.lower() != "nan":
                    package = extract_pdf_bytes(
                        download_pdf(pdf_url), str(release_id), str(first["page_url"]), pdf_url
                    )
                else:
                    package = extract_release(str(release_id), str(first["page_url"]))
            except Exception as error:
                raise RuntimeError(f"Extraction failed for {release_id}") from error
            expected = {
                (str(row.target_period), round(float(row.bok_forecast), 1))
                for row in group.itertuples(index=False)
            }
            extracted = {(row.target_period, row.bok_forecast) for row in package.forecasts}
            if expected != extracted:
                raise RuntimeError(f"Backfill mismatch for {release_id}: {expected} != {extracted}")
            results.append(
                {
                    "release_id": str(release_id),
                    "pdf_url": package.pdf_url,
                    "pdf_sha256": package.pdf_sha256,
                    "page": package.forecasts[0].source_pdf_page,
                }
            )
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
