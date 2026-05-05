from __future__ import annotations

import os

from . import config



MPL_CACHE_DIR = config.OUTPUTS_DIR / ".matplotlib"
MPL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ["MPLCONFIGDIR"] = str(MPL_CACHE_DIR)
os.environ["XDG_CACHE_HOME"] = str(MPL_CACHE_DIR)

import matplotlib

matplotlib.use("Agg")

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, Polygon, Rectangle
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.ndimage import gaussian_filter


ERANGEL_LABELS = [
    ("Zharki", 130000, 705000),
    ("Georgopol", 185000, 575000),
    ("Severny", 405000, 700000),
    ("Shooting Range", 365000, 625000),
    ("Rozhok", 380000, 500000),
    ("School", 430000, 455000),
    ("Pochinki", 360000, 365000),
    ("Gatka", 260000, 330000),
    ("Ruins", 285000, 470000),
    ("Yasnaya", 575000, 575000),
    ("Mansion", 565000, 455000),
    ("Shelter", 580000, 360000),
    ("Prison", 610000, 315000),
    ("Mylta", 660000, 285000),
    ("Mylta Power", 725000, 260000),
    ("Farm", 520000, 300000),
    ("Ferry Pier", 320000, 180000),
    ("Primorsk", 205000, 180000),
    ("Quarry", 310000, 250000),
    ("Military Base", 430000, 85000),
    ("Novorepnoye", 620000, 95000),
]


def _setup_axis(ax: plt.Axes, title: str) -> None:

    ax.set_title(title)
    ax.set_xlabel("X coordinate")
    ax.set_ylabel("Map Y coordinate")
    ax.set_xlim(config.MAP_MIN_X, config.MAP_MAX_X)
    ax.set_ylim(config.MAP_MIN_Y, config.MAP_MAX_Y)
    ax.set_aspect("equal", adjustable="box")


def _prepare_plot_coordinates(df: pd.DataFrame) -> pd.DataFrame:

    data = df.dropna(subset=["x", "y"]).copy()
    data = data[
        data["x"].between(config.MAP_MIN_X, config.MAP_MAX_X)
        & data["y"].between(config.MAP_MIN_Y, config.MAP_MAX_Y)
    ]
    data["plot_y"] = config.MAP_MAX_Y - data["y"]
    return data


def _remove_waiting_island_rows(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty or not {"x", "y"}.issubset(df.columns):
        return df.copy()

    waiting_island = (
        (df["x"] >= config.WAITING_ISLAND_MIN_X)
        & (df["y"] <= config.WAITING_ISLAND_MAX_Y)
    )
    return df.loc[~waiting_island].copy()


def _keep_ground_movement_rows(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty or "z" not in df.columns:
        return df.copy()

    return df.loc[df["z"].between(config.MOVEMENT_MIN_Z, config.MOVEMENT_MAX_Z)].copy()


def _draw_schematic_erangel(ax: plt.Axes) -> None:

    ax.set_facecolor("#bfd8e6")

    mainland = Polygon(
        [
            (65000, 170000),
            (90000, 665000),
            (190000, 755000),
            (395000, 785000),
            (620000, 720000),
            (745000, 590000),
            (760000, 330000),
            (690000, 235000),
            (520000, 205000),
            (365000, 165000),
            (210000, 135000),
        ],
        closed=True,
        facecolor="#d7d1ad",
        edgecolor="#6f7f67",
        linewidth=1.2,
        alpha=0.72,
        zorder=0,
    )
    military_island = Polygon(
        [
            (265000, 50000),
            (385000, 25000),
            (545000, 36000),
            (685000, 98000),
            (650000, 170000),
            (500000, 190000),
            (345000, 160000),
            (230000, 115000),
        ],
        closed=True,
        facecolor="#d7d1ad",
        edgecolor="#6f7f67",
        linewidth=1.2,
        alpha=0.72,
        zorder=0,
    )
    ax.add_patch(mainland)
    ax.add_patch(military_island)


    road_color = "#706b55"
    road_alpha = 0.35
    roads = [
        [(170000, 570000), (320000, 500000), (430000, 455000), (575000, 455000), (675000, 285000)],
        [(210000, 180000), (320000, 250000), (360000, 365000), (380000, 500000), (405000, 700000)],
        [(360000, 365000), (520000, 300000), (660000, 285000), (725000, 260000)],
        [(320000, 180000), (430000, 85000), (620000, 95000)],
    ]
    for road in roads:
        xs, ys = zip(*road)
        ax.plot(xs, ys, color=road_color, linewidth=1.0, alpha=road_alpha, zorder=1)

    ax.add_patch(Rectangle((380000, 155000), 90000, 22000, facecolor="#bfd8e6", edgecolor="none", alpha=0.9, zorder=1))
    ax.add_patch(Ellipse((490000, 525000), 70000, 105000, angle=-25, facecolor="#bfd8e6", edgecolor="none", alpha=0.55, zorder=1))

    for label, x, y in ERANGEL_LABELS:
        ax.add_patch(Circle((x, y), 8500, facecolor="#2f3a2f", edgecolor="white", linewidth=0.4, alpha=0.85, zorder=2))
        ax.text(
            x + 9000,
            y + 7000,
            label,
            fontsize=6.5,
            color="#263026",
            ha="left",
            va="center",
            alpha=0.82,
            zorder=2,
        )


def _draw_map_background(ax: plt.Axes) -> None:

    if not config.ERANGEL_MAP_IMAGE.exists():
        _draw_schematic_erangel(ax)
        return

    try:
        image = mpimg.imread(config.ERANGEL_MAP_IMAGE)
    except (OSError, SyntaxError, ValueError) as exc:
        print(f"Warning: could not read {config.ERANGEL_MAP_IMAGE}: {exc}")
        print("Using the built-in schematic Erangel background instead.")
        _draw_schematic_erangel(ax)
        return

    ax.imshow(
        image,
        extent=[config.MAP_MIN_X, config.MAP_MAX_X, config.MAP_MIN_Y, config.MAP_MAX_Y],
        origin="upper",
        alpha=0.75,
    )


def save_heatmap(
    df: pd.DataFrame,
    output_path,
    title: str,
    cmap: str = "mako",
    bins: int = config.HEATMAP_BINS,
    max_color_percentile: float = 99.0,
    min_count: int = 1,
    alpha: float = 0.62,
    smooth_sigma: float = 1.0,
) -> None:

    plt.figure(figsize=(9, 8))
    ax = plt.gca()
    _draw_map_background(ax)

    if df.empty or not {"x", "y"}.issubset(df.columns):
        ax.text(0.5, 0.5, "No data available", ha="center", va="center", transform=ax.transAxes)
    else:
        data = _prepare_plot_coordinates(df)

        if data.empty:
            ax.text(0.5, 0.5, "No in-map data available", ha="center", va="center", transform=ax.transAxes)
        else:
            counts, x_edges, y_edges = np.histogram2d(
                data["x"],
                data["plot_y"],
                bins=bins,
                range=[
                    [config.MAP_MIN_X, config.MAP_MAX_X],
                    [config.MAP_MIN_Y, config.MAP_MAX_Y],
                ],
            )
            smoothed_counts = gaussian_filter(counts.T, sigma=smooth_sigma) if smooth_sigma > 0 else counts.T
            masked_counts = np.ma.masked_less(smoothed_counts, min_count)
            nonzero_counts = smoothed_counts[smoothed_counts >= min_count]
            vmax = np.percentile(nonzero_counts, max_color_percentile) if len(nonzero_counts) else 1
            vmax = max(vmax, min_count)

            mesh = ax.imshow(
                masked_counts,
                extent=[config.MAP_MIN_X, config.MAP_MAX_X, config.MAP_MIN_Y, config.MAP_MAX_Y],
                origin="lower",
                cmap=cmap,
                vmin=min_count,
                vmax=vmax,
                alpha=alpha,
                interpolation="bilinear",
            )
            cbar = plt.colorbar(mesh, ax=ax, fraction=0.046, pad=0.04)
            cbar.set_label("Events per map cell")
            ax.text(
                0.01,
                0.01,
                f"{len(data):,} points | {bins}x{bins} bins | smoothed | color capped at p{max_color_percentile:g}"
                + (f" | min {min_count}" if min_count > 1 else ""),
                transform=ax.transAxes,
                fontsize=7,
                color="white",
                bbox={"facecolor": "black", "alpha": 0.45, "edgecolor": "none", "pad": 3},
                ha="left",
                va="bottom",
            )

    _setup_axis(ax, title)
    plt.tight_layout()
    plt.savefig(output_path, dpi=200)
    plt.close()


def save_phase_heatmaps(positions_df: pd.DataFrame, output_path) -> None:

    phases = [("early", "Early game: 0-10 min"), ("mid", "Mid game: 10-20 min"), ("late", "Late game: 20+ min")]
    fig, axes = plt.subplots(1, 3, figsize=(18, 6), sharex=True, sharey=True)
    bins = 85

    for ax, (phase, title) in zip(axes, phases):
        _draw_map_background(ax)
        phase_df = positions_df[positions_df.get("phase") == phase] if not positions_df.empty else pd.DataFrame()
        if phase_df.empty:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        else:
            phase_df = _prepare_plot_coordinates(phase_df)

            if phase_df.empty:
                ax.text(0.5, 0.5, "No in-map data", ha="center", va="center", transform=ax.transAxes)
            else:
                counts, x_edges, y_edges = np.histogram2d(
                    phase_df["x"],
                    phase_df["plot_y"],
                    bins=bins,
                    range=[
                        [config.MAP_MIN_X, config.MAP_MAX_X],
                        [config.MAP_MIN_Y, config.MAP_MAX_Y],
                    ],
                )
                smoothed_counts = gaussian_filter(counts.T, sigma=1.2)
                masked_counts = np.ma.masked_less(smoothed_counts, 3)
                nonzero_counts = smoothed_counts[smoothed_counts >= 3]
                vmax = np.percentile(nonzero_counts, 99.0) if len(nonzero_counts) else 1
                vmax = max(vmax, 3)
                ax.imshow(
                    masked_counts,
                    extent=[config.MAP_MIN_X, config.MAP_MAX_X, config.MAP_MIN_Y, config.MAP_MAX_Y],
                    origin="lower",
                    cmap="viridis",
                    vmin=3,
                    vmax=vmax,
                    alpha=0.58,
                    interpolation="bilinear",
                )
                ax.text(
                    0.01,
                    0.01,
                    f"{len(phase_df):,} points",
                    transform=ax.transAxes,
                    fontsize=7,
                    color="white",
                    bbox={"facecolor": "black", "alpha": 0.45, "edgecolor": "none", "pad": 3},
                    ha="left",
                    va="bottom",
                )
        _setup_axis(ax, title)

    plt.tight_layout()
    plt.savefig(output_path, dpi=200)
    plt.close()


def save_sample_rotation_paths(
    movement_df: pd.DataFrame,
    output_path,
    winners_df: pd.DataFrame | None = None,
) -> None:

    plt.figure(figsize=(10, 9))
    ax = plt.gca()
    _draw_map_background(ax)

    if movement_df.empty:
        ax.text(0.5, 0.5, "No movement data available", ha="center", va="center", transform=ax.transAxes)
    else:
        data = _keep_ground_movement_rows(_remove_waiting_island_rows(movement_df))
        if winners_df is not None and not winners_df.empty and "account_id" in winners_df.columns:
            winner_accounts = set(winners_df["account_id"].dropna().astype(str))
            data = data[data["account_id"].astype(str).isin(winner_accounts)].copy()

        data = _remove_shooting_range_display_rows(_prepare_plot_coordinates(data))
        if data.empty:
            ax.text(0.5, 0.5, "No winner movement data available", ha="center", va="center", transform=ax.transAxes)
        else:
            data["player_key"] = data["account_id"].fillna(data["player_name"])
            groups = _select_dispersed_winner_paths(data)

            palette = sns.color_palette("tab10", n_colors=max(1, min(len(groups), 10)))
            for index, ((_match_id, player_key), group) in enumerate(groups):
                if len(group) < 2:
                    continue
                color = palette[index % len(palette)]

                group = group.sort_values("elapsed_seconds").copy()
                dx = group["x"].diff()
                dy = group["plot_y"].diff()
                segment_distance = np.sqrt((dx * dx) + (dy * dy))
                break_segment = segment_distance > config.MAX_ROTATION_SEGMENT_DISTANCE
                plot_x = group["x"].mask(break_segment)
                plot_y = group["plot_y"].mask(break_segment)

                label = str(group["player_name"].dropna().iloc[0]) if group["player_name"].notna().any() else str(player_key)
                ax.plot(
                    plot_x,
                    plot_y,
                    marker="o",
                    markersize=1.6,
                    markevery=3,
                    linewidth=1.05,
                    alpha=0.74,
                    color=color,
                    label=label[:18],
                )
                ax.scatter(group["x"].iloc[0], group["plot_y"].iloc[0], s=28, color=color, edgecolor="black", linewidth=0.3)

            if groups:
                ax.legend(loc="upper right", fontsize=7, framealpha=0.75)

    _setup_axis(ax, "Dispersed sample rotation paths of match winners")
    plt.tight_layout()
    plt.savefig(output_path, dpi=200)
    plt.close()


def _select_dispersed_winner_paths(data: pd.DataFrame) -> list[tuple[tuple[str, str], pd.DataFrame]]:

    candidates = []
    for (match_id, player_key), group in data.sort_values("timestamp").groupby(["match_id", "player_key"]):
        group = group.sort_values("elapsed_seconds").copy()
        if len(group) < 6:
            continue

        x_span = group["x"].max() - group["x"].min()
        y_span = group["plot_y"].max() - group["plot_y"].min()
        path_span = float(np.sqrt((x_span * x_span) + (y_span * y_span)))
        if path_span < 60000:
            continue




        center_x = float(group["x"].median())
        center_y = float(group["plot_y"].median())
        if 260000 <= center_x <= 420000 and 585000 <= center_y <= 710000:
            continue

        candidate = {
            "key": (match_id, player_key),
            "group": group,
            "match_id": match_id,
            "path_span": path_span,
            "center_x": center_x,
            "center_y": center_y,
        }
        candidates.append(candidate)

    if not candidates:
        fallback_groups = list(data.sort_values("timestamp").groupby(["match_id", "player_key"]))
        return fallback_groups[: config.MAX_PATH_PLAYERS_PER_PLOT]



    best_by_match = {}
    for candidate in candidates:
        match_id = candidate["match_id"]
        current = best_by_match.get(match_id)
        if current is None or candidate["path_span"] > current["path_span"]:
            best_by_match[match_id] = candidate

    candidates = list(best_by_match.values())
    candidates.sort(key=lambda item: item["path_span"], reverse=True)

    selected = [candidates.pop(0)]
    while candidates and len(selected) < config.MAX_PATH_PLAYERS_PER_PLOT:
        best_index = 0
        best_distance = -1.0
        for index, candidate in enumerate(candidates):
            nearest_selected = min(
                np.sqrt(
                    (candidate["center_x"] - selected_candidate["center_x"]) ** 2
                    + (candidate["center_y"] - selected_candidate["center_y"]) ** 2
                )
                for selected_candidate in selected
            )
            if nearest_selected > best_distance:
                best_distance = nearest_selected
                best_index = index
        selected.append(candidates.pop(best_index))

    return [(candidate["key"], candidate["group"]) for candidate in selected]


def _remove_shooting_range_display_rows(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty or "plot_y" not in df.columns:
        return df

    in_shooting_range = df["x"].between(260000, 420000) & df["plot_y"].between(585000, 710000)
    return df[~in_shooting_range].copy()


def save_hotspot_table_image(hotspots_df: pd.DataFrame, output_path) -> None:

    if hotspots_df.empty:
        display_df = pd.DataFrame({"message": ["No hotspot data available"]})
    else:
        display_df = hotspots_df.copy()
        for column in ["x_center", "y_center", "normalized_x", "normalized_y"]:
            display_df[column] = display_df[column].map(lambda value: f"{value:.3f}")

    rows = max(2, len(display_df))
    fig_height = min(12, 1.0 + rows * 0.35)
    fig, ax = plt.subplots(figsize=(12, fig_height))
    ax.axis("off")
    table = ax.table(
        cellText=display_df.values,
        colLabels=display_df.columns,
        loc="center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1, 1.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=200)
    plt.close()


def save_deaths_over_time_histogram(
    kills_df: pd.DataFrame,
    output_path,
    game_states_df: pd.DataFrame | None = None,
) -> None:

    plt.figure(figsize=(10, 5.5))
    ax = plt.gca()

    if kills_df.empty or "elapsed_seconds" not in kills_df.columns:
        ax.text(0.5, 0.5, "No kill/death data available", ha="center", va="center", transform=ax.transAxes)
    else:
        deaths = kills_df.dropna(subset=["elapsed_seconds"]).copy()
        deaths = deaths[deaths["elapsed_seconds"] >= 0]

        if deaths.empty:
            ax.text(0.5, 0.5, "No valid death times available", ha="center", va="center", transform=ax.transAxes)
        else:
            deaths["elapsed_minutes"] = deaths["elapsed_seconds"] / 60
            max_minute = max(1, int(np.ceil(deaths["elapsed_minutes"].max())))
            bins = np.arange(0, max_minute + 2, 1)
            match_count = max(1, deaths["match_id"].nunique())

            counts, edges = np.histogram(
                deaths["elapsed_minutes"],
                bins=bins,
            )
            average_counts = counts / match_count

            ax.bar(
                edges[:-1],
                average_counts,
                width=np.diff(edges),
                align="edge",
                color="#d95f02",
                edgecolor="white",
                linewidth=0.8,
                alpha=0.82,
                label="Average deaths per minute",
            )

            cumulative = np.cumsum(average_counts)
            centers = (edges[:-1] + edges[1:]) / 2
            ax2 = ax.twinx()
            ax2.plot(
                centers,
                cumulative,
                color="#1b4f72",
                linewidth=2.0,
                marker="o",
                markersize=3,
                label="Average cumulative deaths",
            )
            ax2.set_ylabel("Average cumulative deaths per match")
            ax2.grid(False)

            ax.axvspan(0, 10, color="#8dd3c7", alpha=0.14, label="Early")
            ax.axvspan(10, 20, color="#ffffb3", alpha=0.16, label="Mid")
            ax.axvspan(20, max_minute + 1, color="#bebada", alpha=0.14, label="Late")
            _draw_zone_close_lines(ax, max_minute)

            lines, labels = ax.get_legend_handles_labels()
            lines2, labels2 = ax2.get_legend_handles_labels()
            ax.legend(
                lines + lines2,
                labels + labels2,
                loc="upper left",
                bbox_to_anchor=(1.08, 1.0),
                fontsize=8,
                borderaxespad=0,
            )

            ax.text(
                0.01,
                0.96,
                f"{len(deaths):,} total deaths across {match_count:,} matches",
                transform=ax.transAxes,
                fontsize=9,
                color="#222222",
                bbox={"facecolor": "white", "alpha": 0.72, "edgecolor": "none", "pad": 4},
                ha="left",
                va="top",
            )

    ax.set_title("Average player deaths over match time")
    ax.set_xlabel("Elapsed match time (minutes)")
    ax.set_ylabel("Average deaths per match per minute")
    ax.set_xlim(left=0)
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout()
    plt.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close()


def _draw_zone_close_lines(
    ax: plt.Axes,
    max_minute: int,
) -> None:

    zone_close_minutes = [
        (1, 12.0),
        (2, 17 + 40 / 60),
        (3, 21 + 40 / 60),
        (4, 24 + 40 / 60),
        (5, 27 + 20 / 60),
        (6, 29 + 20 / 60),
        (7, 31 + 20 / 60),
        (8, 32 + 50 / 60),
    ]

    y_top = ax.get_ylim()[1]
    for zone_number, minute in zone_close_minutes:
        if minute > max_minute + 1:
            continue
        ax.axvline(minute, color="#333333", linestyle="--", linewidth=1.0, alpha=0.55)
        label_height = y_top * (0.92 if zone_number % 2 else 0.82)
        ax.text(
            minute,
            label_height,
            f"Zone {zone_number}",
            rotation=90,
            ha="right",
            va="top",
            fontsize=8,
            color="#333333",
            bbox={"facecolor": "white", "alpha": 0.62, "edgecolor": "none", "pad": 1.5},
        )


def save_all_figures(
    landings_df: pd.DataFrame,
    kills_df: pd.DataFrame,
    positions_df: pd.DataFrame,
    movement_df: pd.DataFrame,
    hotspots_df: pd.DataFrame,
    winners_df: pd.DataFrame | None = None,
    game_states_df: pd.DataFrame | None = None,
) -> None:

    config.ensure_directories()
    sns.set_theme(style="whitegrid")

    save_heatmap(
        landings_df,
        config.FIGURES_DIR / "landing_heatmap.png",
        "Landing heatmap on Erangel",
        cmap="rocket_r",
        bins=120,
        max_color_percentile=98.5,
        min_count=0.8,
        alpha=0.70,
        smooth_sigma=1.2,
    )
    save_heatmap(
        kills_df,
        config.FIGURES_DIR / "kill_heatmap.png",
        "Kill heatmap on Erangel",
        cmap="flare",
    )
    save_heatmap(
        positions_df,
        config.FIGURES_DIR / "player_position_heatmap.png",
        "Overall player position heatmap on Erangel",
        cmap="YlOrRd",
        bins=180,
        max_color_percentile=99.0,
        min_count=28,
        alpha=0.62,
        smooth_sigma=1.5,
    )
    save_phase_heatmaps(
        positions_df,
        config.FIGURES_DIR / "early_mid_late_position_heatmaps.png",
    )
    save_sample_rotation_paths(
        movement_df,
        config.FIGURES_DIR / "sample_rotation_paths.png",
        winners_df,
    )
    save_hotspot_table_image(
        hotspots_df,
        config.FIGURES_DIR / "top_hotspot_table.png",
    )
    save_deaths_over_time_histogram(
        kills_df,
        config.FIGURES_DIR / "deaths_over_time_histogram.png",
        game_states_df,
    )
