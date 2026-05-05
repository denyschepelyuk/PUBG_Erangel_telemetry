from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

from . import config
from .analysis import combine_hotspots, summarize_pipeline
from .download_telemetry import download_match_requests, read_match_requests
from .load_data import load_all_telemetry
from .preprocess import (
    extract_game_states,
    extract_kills,
    extract_landing_spots,
    extract_match_winners,
    extract_player_positions,
    filter_erangel_events,
    sample_movement_paths,
    save_processed_tables,
)
from .visualize import save_all_figures


def build_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(description="Analyze PUBG Erangel telemetry.")
    parser.add_argument("--download", action="store_true", help="Download telemetry before running analysis.")
    parser.add_argument("--match-id", help="One PUBG match id to download before analysis.")
    parser.add_argument("--match-ids-file", help="Text file containing one match id per line.")
    parser.add_argument("--match-ids-csv", help="CSV file containing a match_id column and optional platform column.")
    parser.add_argument("--platform", default=None, help="PUBG platform shard, such as steam, kakao, psn, xbox, console, or tournament.")
    parser.add_argument("--output-dir", default=config.RAW_DATA_DIR, help="Folder where downloaded telemetry files are saved.")
    parser.add_argument("--force", action="store_true", help="Re-download telemetry files even if they already exist.")
    return parser


def print_summary(summary: dict[str, int], warnings: list[str]) -> None:

    print("\nPUBG Erangel Telemetry Analysis Summary")
    print("=" * 44)
    for key, value in summary.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    if warnings:
        print("\nWarnings")
        print("-" * 44)
        for warning in warnings:
            print(f"- {warning}")


def run_analysis_pipeline() -> None:

    config.ensure_directories()

    events_df, load_summary = load_all_telemetry()
    erangel_df = filter_erangel_events(events_df)

    positions_df = extract_player_positions(erangel_df)
    landings_df = extract_landing_spots(positions_df)
    kills_df = extract_kills(erangel_df)
    game_states_df = extract_game_states(erangel_df)
    winners_df = extract_match_winners(erangel_df)
    movement_df = sample_movement_paths(positions_df)

    hotspots_df = combine_hotspots(landings_df, kills_df)

    save_processed_tables(
        erangel_df,
        positions_df,
        landings_df,
        kills_df,
        game_states_df,
        movement_df,
        winners_df,
    )
    hotspots_df.to_csv(config.TABLES_DIR / "top_hotspots.csv", index=False)
    save_all_figures(landings_df, kills_df, positions_df, movement_df, hotspots_df, winners_df, game_states_df)

    summary = summarize_pipeline(
        events_df,
        erangel_df,
        positions_df,
        landings_df,
        kills_df,
        load_summary,
    )
    print_summary(summary, load_summary.get("warnings", []))

    print("\nGenerated outputs:")
    print(f"- Processed tables: {config.PROCESSED_DATA_PATH}")
    print(f"- Figures: {config.FIGURES_PATH}")
    print(f"- Hotspot CSV: {config.TABLES_DIR / 'top_hotspots.csv'}")


def main() -> None:

    load_dotenv()
    parser = build_parser()
    args = parser.parse_args()

    if args.download:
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
            parser.error("--download requires --match-id, --match-ids-file, or --match-ids-csv.")

        download_summary = download_match_requests(
            match_requests=match_requests,
            output_dir=args.output_dir,
            api_key=api_key,
            force=args.force,
            input_stats=input_stats,
        )
        print("\nDownload step finished:")
        for key, value in download_summary.items():
            print(f"- {key}: {value}")

    run_analysis_pipeline()


if __name__ == "__main__":
    main()
