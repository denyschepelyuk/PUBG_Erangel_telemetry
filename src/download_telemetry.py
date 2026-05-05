from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

from dotenv import load_dotenv

from . import config
from .api_client import PUBGApiClient


def _clean_text(value: str | None) -> str:

    return (value or "").strip()


def read_match_requests(
    match_id: str | None,
    match_ids_file: str | None,
    match_ids_csv: str | None,
    default_platform: str,
) -> tuple[list[dict[str, str]], dict[str, int]]:

    requests_to_download: list[dict[str, str]] = []
    total_rows_read = 0
    skipped_empty = 0
    skipped_duplicates = 0
    seen_match_ids: set[str] = set()

    def add_request(platform_value: str | None, match_id_value: str | None) -> None:
        nonlocal skipped_empty, skipped_duplicates

        platform = _clean_text(platform_value) or default_platform
        current_match_id = _clean_text(match_id_value)

        if not current_match_id:
            skipped_empty += 1
            return

        if current_match_id in seen_match_ids:
            skipped_duplicates += 1
            return

        seen_match_ids.add(current_match_id)
        requests_to_download.append({"platform": platform, "match_id": current_match_id})

    if match_id:
        total_rows_read += 1
        add_request(default_platform, match_id)

    if match_ids_file:
        path = Path(match_ids_file)
        with path.open("r", encoding="utf-8") as file:
            for line in file:
                total_rows_read += 1
                add_request(default_platform, line)

    if match_ids_csv:
        path = Path(match_ids_csv)
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            if not reader.fieldnames or "match_id" not in reader.fieldnames:
                raise ValueError(f"CSV must contain a match_id column: {path}")

            has_platform_column = "platform" in reader.fieldnames
            for row in reader:
                total_rows_read += 1
                row_platform = row.get("platform") if has_platform_column else default_platform
                add_request(row_platform, row.get("match_id"))

    stats = {
        "total_rows_read": total_rows_read,
        "unique_match_ids_found": len(requests_to_download),
        "skipped_empty_match_ids": skipped_empty,
        "skipped_duplicate_match_ids": skipped_duplicates,
    }
    return requests_to_download, stats


def read_match_ids(match_id: str | None, match_ids_file: str | None) -> list[str]:

    requests_to_download, _stats = read_match_requests(
        match_id=match_id,
        match_ids_file=match_ids_file,
        match_ids_csv=None,
        default_platform=config.DEFAULT_PLATFORM,
    )
    return [request["match_id"] for request in requests_to_download]


def download_matches(
    match_ids: list[str],
    platform: str,
    output_dir: Path | str,
    api_key: str | None = None,
    force: bool = False,
) -> dict[str, int]:

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    client = PUBGApiClient(platform=platform, api_key=api_key)
    summary = {"requested": len(match_ids), "downloaded": 0, "skipped": 0, "failed": 0}

    for match_id in match_ids:
        output_path = output_dir / f"{platform}_{match_id}_telemetry.json.gz"

        if output_path.exists() and not force:
            print(f"Skipping existing file: {output_path}")
            summary["skipped"] += 1
            continue

        try:
            client.download_match_telemetry(match_id, output_dir=output_dir)
            print(f"Success: {match_id}")
            summary["downloaded"] += 1
        except Exception as exc:
            print(f"Failed: {match_id}")
            print(f"Reason: {exc}")
            summary["failed"] += 1

    return summary


def download_match_requests(
    match_requests: list[dict[str, str]],
    output_dir: Path | str,
    api_key: str | None = None,
    force: bool = False,
    input_stats: dict[str, int] | None = None,
) -> dict[str, int]:

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = {
        "total_rows_read": 0,
        "unique_match_ids_found": len(match_requests),
        "files_downloaded": 0,
        "files_skipped": 0,
        "failed_downloads": 0,
    }

    if input_stats:
        summary["total_rows_read"] = input_stats.get("total_rows_read", 0)
        summary["unique_match_ids_found"] = input_stats.get("unique_match_ids_found", len(match_requests))
        summary["files_skipped"] += input_stats.get("skipped_empty_match_ids", 0)
        summary["files_skipped"] += input_stats.get("skipped_duplicate_match_ids", 0)

    clients: dict[str, PUBGApiClient] = {}

    for request in match_requests:
        platform = request["platform"]
        match_id = request["match_id"]
        output_path = output_dir / f"{platform}_{match_id}_telemetry.json.gz"

        if output_path.exists() and not force:
            print(f"Skipping existing file: {output_path}")
            summary["files_skipped"] += 1
            continue

        client = clients.setdefault(platform, PUBGApiClient(platform=platform, api_key=api_key))

        try:
            client.download_match_telemetry(match_id, output_dir=output_dir)
            print(f"Success: {platform}/{match_id}")
            summary["files_downloaded"] += 1
        except Exception as exc:
            message = str(exc)
            if "No telemetry asset URL" in message:
                print(f"Warning: no telemetry asset found for {platform}/{match_id}")
            else:
                print(f"Failed: {platform}/{match_id}")
            print(f"Reason: {exc}")
            summary["failed_downloads"] += 1

    return summary


def build_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(description="Download PUBG telemetry files by match id.")
    parser.add_argument("--match-id", help="One PUBG match id to download.")
    parser.add_argument("--match-ids-file", help="Text file containing one match id per line.")
    parser.add_argument("--match-ids-csv", help="CSV file containing a match_id column and optional platform column.")
    parser.add_argument("--platform", default=None, help="PUBG platform shard, such as steam, kakao, psn, xbox, console, or tournament.")
    parser.add_argument("--output-dir", default=config.RAW_DATA_DIR, help="Folder where telemetry files will be saved.")
    parser.add_argument("--force", action="store_true", help="Re-download files even if they already exist.")
    return parser


def main() -> None:

    load_dotenv()
    parser = build_parser()
    args = parser.parse_args()

    platform = args.platform or os.getenv("PUBG_PLATFORM", config.DEFAULT_PLATFORM)
    api_key = os.getenv("PUBG_API_KEY") or None
    try:
        match_requests, input_stats = read_match_requests(
            match_id=args.match_id,
            match_ids_file=args.match_ids_file,
            match_ids_csv=args.match_ids_csv,
            default_platform=platform,
        )
    except ValueError as exc:
        parser.error(str(exc))

    if not match_requests:
        parser.error("Provide --match-id, --match-ids-file, or --match-ids-csv.")

    summary = download_match_requests(
        match_requests=match_requests,
        output_dir=args.output_dir,
        api_key=api_key,
        force=args.force,
        input_stats=input_stats,
    )

    print("\nDownload Summary")
    print("=" * 32)
    for key, value in summary.items():
        print(f"{key.title()}: {value}")


if __name__ == "__main__":
    main()
