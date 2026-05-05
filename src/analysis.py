from __future__ import annotations

import pandas as pd

from . import config


def create_hotspot_table(
    df: pd.DataFrame,
    hotspot_type: str,
    bins: int = config.HOTSPOT_BINS,
    top_n: int = config.TOP_N_HOTSPOTS,
) -> pd.DataFrame:

    columns = [
        "hotspot_rank",
        "hotspot_type",
        "x_center",
        "y_center",
        "count",
        "normalized_x",
        "normalized_y",
    ]
    if df.empty or not {"x", "y"}.issubset(df.columns):
        return pd.DataFrame(columns=columns)

    data = df.dropna(subset=["x", "y"]).copy()
    if data.empty:
        return pd.DataFrame(columns=columns)

    x_bins = pd.cut(data["x"], bins=bins)
    y_bins = pd.cut(data["y"], bins=bins)
    counts = data.groupby([x_bins, y_bins], observed=True).size().reset_index(name="count")
    counts = counts.sort_values("count", ascending=False).head(top_n).reset_index(drop=True)

    rows = []
    for index, row in counts.iterrows():
        x_interval = row["x"]
        y_interval = row["y"]
        x_center = float(x_interval.mid)
        y_center = float(y_interval.mid)
        rows.append(
            {
                "hotspot_rank": index + 1,
                "hotspot_type": hotspot_type,
                "x_center": x_center,
                "y_center": y_center,
                "count": int(row["count"]),
                "normalized_x": (x_center - config.MAP_MIN_X) / (config.MAP_MAX_X - config.MAP_MIN_X),
                "normalized_y": (y_center - config.MAP_MIN_Y) / (config.MAP_MAX_Y - config.MAP_MIN_Y),
            }
        )

    return pd.DataFrame(rows, columns=columns)


def combine_hotspots(landings_df: pd.DataFrame, kills_df: pd.DataFrame) -> pd.DataFrame:

    landing_hotspots = create_hotspot_table(landings_df, "landing")
    kill_hotspots = create_hotspot_table(kills_df, "kill")
    return pd.concat([landing_hotspots, kill_hotspots], ignore_index=True)


def summarize_pipeline(
    events_df: pd.DataFrame,
    erangel_df: pd.DataFrame,
    positions_df: pd.DataFrame,
    landings_df: pd.DataFrame,
    kills_df: pd.DataFrame,
    load_summary: dict,
) -> dict[str, int]:

    players = set()
    for df in [positions_df, landings_df]:
        if not df.empty:
            players.update(df["account_id"].dropna().astype(str).tolist())
            players.update(df["player_name"].dropna().astype(str).tolist())

    return {
        "files_found": int(load_summary.get("files_found", 0)),
        "files_loaded": int(load_summary.get("files_loaded", 0)),
        "total_events": int(len(events_df)),
        "erangel_events": int(len(erangel_df)),
        "erangel_matches": int(erangel_df["match_id"].nunique()) if not erangel_df.empty else 0,
        "players": int(len(players)),
        "positions": int(len(positions_df)),
        "landings": int(len(landings_df)),
        "kills": int(len(kills_df)),
    }
