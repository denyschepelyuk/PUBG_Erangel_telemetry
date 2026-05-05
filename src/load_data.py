from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pandas as pd
from tqdm import tqdm

from . import config


EVENT_TABLE_COLUMNS = [
    "source_file",
    "event_type",
    "timestamp",
    "map_name",
    "match_id",
    "player_name",
    "account_id",
    "x",
    "y",
    "z",
    "raw_event",
]


def safe_get(data: dict[str, Any] | None, *keys: str, default: Any = None) -> Any:

    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key)
    return default if current is None else current


def find_telemetry_files(raw_dir: Path | str = config.RAW_DATA_PATH) -> list[Path]:

    raw_dir = Path(raw_dir)
    files = sorted(raw_dir.glob("*.json")) + sorted(raw_dir.glob("*.json.gz"))
    return files


def read_telemetry_file(file_path: Path) -> list[dict[str, Any]]:

    opener = gzip.open if file_path.suffix == ".gz" else open
    mode = "rt" if file_path.suffix == ".gz" else "r"

    with opener(file_path, mode, encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError("Telemetry JSON must be a list of event objects.")

    return [event for event in data if isinstance(event, dict)]


def extract_location(event: dict[str, Any]) -> tuple[float | None, float | None, float | None]:

    location_paths = [
        ("character", "location"),
        ("victim", "location"),
        ("killer", "location"),
        ("attacker", "location"),
        ("common", "character", "location"),
        ("vehicle", "location"),
    ]

    for path in location_paths:
        location = safe_get(event, *path)
        if isinstance(location, dict):
            return (
                safe_get(location, "x"),
                safe_get(location, "y"),
                safe_get(location, "z"),
            )

    return None, None, None


def extract_player_identity(event: dict[str, Any]) -> tuple[str | None, str | None]:

    player_paths = [
        ("character",),
        ("victim",),
        ("killer",),
        ("attacker",),
        ("common", "character"),
    ]

    for path in player_paths:
        player = safe_get(event, *path)
        if isinstance(player, dict):
            name = safe_get(player, "name")
            account_id = safe_get(player, "accountId")
            if name or account_id:
                return name, account_id

    return None, None


def event_to_row(
    event: dict[str, Any],
    source_file: str,
    inferred_match_id: str,
    inferred_map_name: str | None,
) -> dict[str, Any]:

    x, y, z = extract_location(event)
    player_name, account_id = extract_player_identity(event)

    return {
        "source_file": source_file,
        "event_type": event.get("_T"),
        "timestamp": event.get("_D"),
        "map_name": event.get("mapName") or inferred_map_name,
        "match_id": event.get("matchId") or inferred_match_id,
        "player_name": player_name,
        "account_id": account_id,
        "x": x,
        "y": y,
        "z": z,
        "raw_event": event,
    }


def infer_match_metadata(events: list[dict[str, Any]], file_path: Path) -> tuple[str, str | None]:

    match_id = file_path.stem.replace(".json", "")
    map_name = None

    for event in events:
        if event.get("_T") == "LogMatchStart":
            match_id = event.get("matchId") or match_id
            map_name = event.get("mapName") or map_name
            break

    if map_name is None:
        for event in events:
            if event.get("mapName"):
                map_name = event.get("mapName")
                break

    return match_id, map_name


def load_all_telemetry(raw_dir: Path | str = config.RAW_DATA_PATH) -> tuple[pd.DataFrame, dict[str, Any]]:

    files = find_telemetry_files(raw_dir)
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []

    for file_path in tqdm(files, desc="Loading telemetry files"):
        try:
            events = read_telemetry_file(file_path)
            match_id, map_name = infer_match_metadata(events, file_path)
            for event in events:
                rows.append(event_to_row(event, file_path.name, match_id, map_name))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            warnings.append(f"Skipped {file_path.name}: {exc}")

    events_df = pd.DataFrame(rows, columns=EVENT_TABLE_COLUMNS)
    if not events_df.empty:
        events_df["timestamp"] = pd.to_datetime(events_df["timestamp"], errors="coerce", utc=True)

    summary = {
        "files_found": len(files),
        "files_loaded": len({row["source_file"] for row in rows}) if rows else 0,
        "warnings": warnings,
    }

    return events_df, summary
