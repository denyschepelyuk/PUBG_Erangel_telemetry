from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from . import config
from .load_data import safe_get


def is_erangel_match(map_name: str | None) -> bool:

    return map_name in config.ERANGEL_MAP_NAMES


def filter_erangel_events(events_df: pd.DataFrame) -> pd.DataFrame:

    if events_df.empty or "map_name" not in events_df:
        return events_df.copy()

    erangel_match_ids = (
        events_df.loc[events_df["map_name"].isin(config.ERANGEL_MAP_NAMES), "match_id"]
        .dropna()
        .unique()
    )
    return events_df[events_df["match_id"].isin(erangel_match_ids)].copy()


def normalize_coordinates(df: pd.DataFrame) -> pd.DataFrame:

    result = df.copy()
    result["normalized_x"] = (result["x"] - config.MAP_MIN_X) / (config.MAP_MAX_X - config.MAP_MIN_X)
    result["normalized_y"] = (result["y"] - config.MAP_MIN_Y) / (config.MAP_MAX_Y - config.MAP_MIN_Y)
    return result


def clean_coordinate_rows(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty:
        return df.copy()

    result = df.copy()
    result["x"] = pd.to_numeric(result["x"], errors="coerce")
    result["y"] = pd.to_numeric(result["y"], errors="coerce")
    result["z"] = pd.to_numeric(result["z"], errors="coerce")

    min_x = config.MAP_MIN_X - config.COORDINATE_PADDING
    max_x = config.MAP_MAX_X + config.COORDINATE_PADDING
    min_y = config.MAP_MIN_Y - config.COORDINATE_PADDING
    max_y = config.MAP_MAX_Y + config.COORDINATE_PADDING

    valid = (
        result["x"].notna()
        & result["y"].notna()
        & ~((result["x"] == 0) & (result["y"] == 0))
        & result["x"].between(min_x, max_x)
        & result["y"].between(min_y, max_y)
    )
    result = result.loc[valid].copy()
    return normalize_coordinates(result)


def add_elapsed_time(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty:
        result = df.copy()
        result["elapsed_seconds"] = pd.Series(dtype=float)
        return result

    result = df.copy()
    match_start = result.groupby("match_id")["timestamp"].transform("min")
    result["elapsed_seconds"] = (result["timestamp"] - match_start).dt.total_seconds()
    return result


def assign_phase(elapsed_seconds: float | int | None) -> str:

    if pd.isna(elapsed_seconds):
        return "unknown"
    if elapsed_seconds < config.EARLY_GAME_END:
        return "early"
    if elapsed_seconds < config.MID_GAME_END:
        return "mid"
    return "late"


def extract_player_positions(events_df: pd.DataFrame) -> pd.DataFrame:

    columns = [
        "match_id",
        "timestamp",
        "elapsed_seconds",
        "phase",
        "player_name",
        "account_id",
        "x",
        "y",
        "z",
        "normalized_x",
        "normalized_y",
    ]
    if events_df.empty:
        return pd.DataFrame(columns=columns)

    positions = events_df[events_df["event_type"] == "LogPlayerPosition"].copy()
    positions = clean_coordinate_rows(positions)
    positions = add_elapsed_time(positions)
    positions["phase"] = positions["elapsed_seconds"].apply(assign_phase)
    return positions[[col for col in columns if col in positions.columns]]


def extract_landing_spots(positions_df: pd.DataFrame) -> pd.DataFrame:

    if positions_df.empty:
        return positions_df.copy()

    positions = positions_df.copy()
    positions["player_key"] = positions["account_id"].fillna(positions["player_name"])
    positions = positions.dropna(subset=["player_key", "elapsed_seconds", "x", "y", "z"])

    in_map = (
        positions["x"].between(config.MAP_MIN_X, config.MAP_MAX_X)
        & positions["y"].between(config.MAP_MIN_Y, config.MAP_MAX_Y)
    )
    not_waiting_island = ~(
        (positions["x"] >= config.WAITING_ISLAND_MIN_X)
        & (positions["y"] <= config.WAITING_ISLAND_MAX_Y)
    )
    near_ground = positions["z"].between(-500, config.LANDING_MAX_Z)
    likely_landing_time = positions["elapsed_seconds"].between(
        config.LANDING_MIN_ELAPSED_SECONDS,
        config.LANDING_MAX_ELAPSED_SECONDS,
    )

    preferred = positions.loc[in_map & not_waiting_island & near_ground & likely_landing_time].copy()
    fallback = positions.loc[in_map & not_waiting_island & near_ground].copy()

    preferred_keys = set(zip(preferred["match_id"], preferred["player_key"]))
    fallback = fallback[
        ~fallback[["match_id", "player_key"]]
        .apply(tuple, axis=1)
        .isin(preferred_keys)
    ]

    landing_candidates = pd.concat([preferred, fallback], ignore_index=True)
    if landing_candidates.empty:
        return pd.DataFrame(columns=positions_df.columns)

    landings = (
        landing_candidates.sort_values(["match_id", "player_key", "timestamp"])
        .groupby(["match_id", "player_key"], as_index=False)
        .first()
    )
    return landings.drop(columns=["player_key"])


def _extract_kill_location(raw_event: dict[str, Any]) -> tuple[Any, Any, Any]:

    for path in [("victim", "location"), ("attacker", "location"), ("killer", "location")]:
        location = safe_get(raw_event, *path)
        if isinstance(location, dict):
            return location.get("x"), location.get("y"), location.get("z")
    return None, None, None


def extract_kills(events_df: pd.DataFrame) -> pd.DataFrame:

    kill_types = {"LogPlayerKill", "LogPlayerKillV2"}
    columns = [
        "match_id",
        "timestamp",
        "elapsed_seconds",
        "phase",
        "killer_name",
        "victim_name",
        "damage_type_category",
        "damage_causer_name",
        "x",
        "y",
        "z",
        "normalized_x",
        "normalized_y",
    ]
    if events_df.empty:
        return pd.DataFrame(columns=columns)

    rows = []
    kill_events = events_df[events_df["event_type"].isin(kill_types)].copy()
    for _, row in kill_events.iterrows():
        raw = row.get("raw_event") or {}
        x, y, z = _extract_kill_location(raw)
        rows.append(
            {
                "match_id": row.get("match_id"),
                "timestamp": row.get("timestamp"),
                "killer_name": safe_get(raw, "killer", "name") or safe_get(raw, "attacker", "name"),
                "victim_name": safe_get(raw, "victim", "name"),
                "damage_type_category": raw.get("damageTypeCategory"),
                "damage_causer_name": raw.get("damageCauserName"),
                "x": x,
                "y": y,
                "z": z,
            }
        )

    kills = clean_coordinate_rows(pd.DataFrame(rows))
    kills = add_elapsed_time(kills)
    kills["phase"] = kills["elapsed_seconds"].apply(assign_phase)
    return kills[[col for col in columns if col in kills.columns]]


def extract_game_states(events_df: pd.DataFrame) -> pd.DataFrame:

    columns = [
        "match_id",
        "timestamp",
        "elapsed_seconds",
        "elapsed_time",
        "num_alive_players",
        "safety_zone_x",
        "safety_zone_y",
        "safety_zone_radius",
        "poison_gas_warning_x",
        "poison_gas_warning_y",
        "poison_gas_warning_radius",
    ]
    if events_df.empty:
        return pd.DataFrame(columns=columns)

    rows = []
    states = events_df[events_df["event_type"] == "LogGameStatePeriodic"]
    for _, row in states.iterrows():
        raw = row.get("raw_event") or {}
        game_state = raw.get("gameState") or {}
        rows.append(
            {
                "match_id": row.get("match_id"),
                "timestamp": row.get("timestamp"),
                "elapsed_time": game_state.get("elapsedTime"),
                "num_alive_players": game_state.get("numAlivePlayers"),
                "safety_zone_x": safe_get(game_state, "safetyZonePosition", "x"),
                "safety_zone_y": safe_get(game_state, "safetyZonePosition", "y"),
                "safety_zone_radius": game_state.get("safetyZoneRadius"),
                "poison_gas_warning_x": safe_get(game_state, "poisonGasWarningPosition", "x"),
                "poison_gas_warning_y": safe_get(game_state, "poisonGasWarningPosition", "y"),
                "poison_gas_warning_radius": game_state.get("poisonGasWarningRadius"),
            }
        )

    game_states = pd.DataFrame(rows)
    game_states = add_elapsed_time(game_states)
    return game_states[[col for col in columns if col in game_states.columns]]


def extract_match_winners(events_df: pd.DataFrame) -> pd.DataFrame:

    columns = [
        "match_id",
        "timestamp",
        "player_name",
        "account_id",
        "team_id",
        "ranking",
        "individual_ranking",
        "x",
        "y",
        "z",
    ]
    if events_df.empty:
        return pd.DataFrame(columns=columns)

    rows = []
    match_end_events = events_df[events_df["event_type"] == "LogMatchEnd"]

    for _, row in match_end_events.iterrows():
        raw = row.get("raw_event") or {}
        characters = raw.get("characters") or []

        character_rows = []
        for item in characters:
            character = item.get("character") or {}
            ranking = character.get("ranking")
            if ranking is None:
                continue

            location = character.get("location") or {}
            character_rows.append(
                {
                    "match_id": row.get("match_id"),
                    "timestamp": row.get("timestamp"),
                    "player_name": character.get("name"),
                    "account_id": character.get("accountId"),
                    "team_id": character.get("teamId"),
                    "ranking": ranking,
                    "individual_ranking": character.get("individualRanking"),
                    "x": location.get("x"),
                    "y": location.get("y"),
                    "z": location.get("z"),
                }
            )

        if not character_rows:
            continue

        best_rank = min(item["ranking"] for item in character_rows)
        rows.extend(item for item in character_rows if item["ranking"] == best_rank)

    winners = pd.DataFrame(rows, columns=columns)
    if winners.empty:
        return winners

    winners = clean_coordinate_rows(winners)
    return winners[[col for col in columns + ["normalized_x", "normalized_y"] if col in winners.columns]]


def sample_movement_paths(
    positions_df: pd.DataFrame,
    sample_seconds: int = config.MOVEMENT_SAMPLE_SECONDS,
) -> pd.DataFrame:

    if positions_df.empty:
        return positions_df.copy()

    sampled_rows = []
    positions = positions_df.dropna(subset=["match_id"]).copy()
    waiting_island = (
        (positions["x"] >= config.WAITING_ISLAND_MIN_X)
        & (positions["y"] <= config.WAITING_ISLAND_MAX_Y)
    )
    positions = positions.loc[~waiting_island].copy()
    in_map = (
        positions["x"].between(config.MAP_MIN_X, config.MAP_MAX_X)
        & positions["y"].between(config.MAP_MIN_Y, config.MAP_MAX_Y)
    )
    ground_level = positions["z"].between(config.MOVEMENT_MIN_Z, config.MOVEMENT_MAX_Z)
    positions = positions.loc[in_map & ground_level].copy()
    positions["player_key"] = positions["account_id"].fillna(positions["player_name"])
    positions = positions.dropna(subset=["player_key", "elapsed_seconds"])

    for _, group in positions.sort_values("timestamp").groupby(["match_id", "player_key"]):
        group = group.copy()
        group["time_bucket"] = np.floor(group["elapsed_seconds"] / sample_seconds).astype(int)
        sampled_rows.append(group.groupby("time_bucket", as_index=False).first())

    if not sampled_rows:
        return pd.DataFrame(columns=positions_df.columns)

    sampled = pd.concat(sampled_rows, ignore_index=True)
    return sampled.drop(columns=["time_bucket"], errors="ignore")


def save_processed_tables(
    events_df: pd.DataFrame,
    positions_df: pd.DataFrame,
    landings_df: pd.DataFrame,
    kills_df: pd.DataFrame,
    game_states_df: pd.DataFrame,
    movement_df: pd.DataFrame,
    winners_df: pd.DataFrame | None = None,
) -> None:

    config.ensure_directories()
    events_df.drop(columns=["raw_event"], errors="ignore").to_csv(
        config.PROCESSED_DATA_PATH / "erangel_events.csv", index=False
    )
    positions_df.to_csv(config.PROCESSED_DATA_PATH / "player_positions.csv", index=False)
    landings_df.to_csv(config.PROCESSED_DATA_PATH / "landing_spots.csv", index=False)
    kills_df.to_csv(config.PROCESSED_DATA_PATH / "kills.csv", index=False)
    game_states_df.to_csv(config.PROCESSED_DATA_PATH / "game_states.csv", index=False)
    movement_df.to_csv(config.PROCESSED_DATA_PATH / "sampled_movement_paths.csv", index=False)
    if winners_df is not None:
        winners_df.to_csv(config.PROCESSED_DATA_PATH / "match_winners.csv", index=False)
