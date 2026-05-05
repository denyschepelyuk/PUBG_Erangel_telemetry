# PUBG Erangel Telemetry Analysis

## 1. What this project is about

For this project I worked with PUBG telemetry data from matches played on Erangel. The idea was to turn the raw event logs into something easier to understand visually.

The main things I wanted to look at were:

- where players usually land
- where kills happen most often
- which areas are busy during the whole match
- how movement changes from early game to late game
- what some winner rotation paths look like

I used the PUBG telemetry files as the data source and then processed them with Python.

## 2. Data source

The raw data is made of PUBG telemetry JSON files. They are stored in:

```text
data/raw/
```

Most of these files are compressed as `.json.gz` because the raw telemetry is pretty large.

The match telemetry can be downloaded through the PUBG API if match IDs are already known. The project also supports using the existing data directly, so it is not necessary to download everything again.

If the data is provided as an archive, it can be unpacked from the project root:

```bash
tar -xzf data_archive.tar.gz
```

Then the analysis can be run normally:

```bash
python -m src.main
```

## 3. Dataset used

After filtering the data to Erangel-compatible maps, the final dataset contains:

| Table | Rows |
|---|---:|
| `erangel_events.csv` | 2,069,493 |
| `player_positions.csv` | 488,366 |
| `landing_spots.csv` | 5,883 |
| `kills.csv` | 6,167 |
| `game_states.csv` | 9,769 |
| `sampled_movement_paths.csv` | 147,298 |
| `top_hotspots.csv` | 20 |

The filtered data includes:

```text
65 Erangel matches
2,770 unique player accounts in the position data
2,572 unique player accounts in the landing data
```

In the files I used, Erangel mostly appears as `Baltic_Main`, which is the remastered Erangel map name.

## 4. Event types used

The raw telemetry has many different event types. The most useful ones for this project were:

| Event | Used for |
|---|---|
| `LogMatchStart` | map and match information |
| `LogPlayerPosition` | player movement and heatmaps |
| `LogPlayerKill` / `LogPlayerKillV2` | kill locations |
| `LogGameStatePeriodic` | safe zone and alive player information |
| `LogMatchEnd` | finding match winners |

Not every event type was needed, so the code mainly extracts the fields that help answer the map questions.

## 5. Preprocessing

The preprocessing step does most of the cleanup work.

The code:

- reads `.json` and `.json.gz` telemetry files
- flattens nested event objects into tables
- keeps only `Erangel_Main` and `Baltic_Main`
- extracts player coordinates
- removes missing and impossible coordinates
- removes waiting-island positions for landing and movement logic
- adds match time in seconds
- splits the match into early, mid, and late phases
- writes cleaned CSV files to `data/processed/`

The phase split I used was:

| Phase | Time |
|---|---|
| Early | 0-10 minutes |
| Mid | 10-20 minutes |
| Late | 20+ minutes |

Position rows by phase:

| Phase | Rows |
|---|---:|
| Early | 303,051 |
| Mid | 155,066 |
| Late | 30,249 |

This makes sense because there are many more players alive early, and fewer players later in the match.

## 6. Landing spots

![Landing heatmap](outputs/figures/landing_heatmap.png)

For landing spots, I did not just take the first player coordinate. That can be wrong because players may still be in the plane or parachuting.

Instead, the code looks for early low-altitude positions inside the map. This gives a better estimate of where the player actually landed.

Top landing hotspot bins:

| Rank | Count | Approximate interpretation |
|---:|---:|---|
| 1 | 469 | east / southeast mainland area |
| 2 | 467 | southern mainland / military-side route |
| 3 | 416 | northern mainland |
| 4 | 409 | central-west mainland |
| 5 | 291 | western mainland |

The main thing I noticed is that landings are not evenly spread across the map. Players cluster around useful loot areas, roads, and places that make later rotations easier.

## 7. Kill locations

![Kill heatmap](outputs/figures/kill_heatmap.png)

Kill locations were taken from the kill events. When possible, the victim location is used because it best represents where the fight ended.

Top kill hotspot bins:

| Rank | Count | Approximate interpretation |
|---:|---:|---|
| 1 | 161 | central-west / Pochinki side |
| 2 | 153 | School / Rozhok area |
| 3 | 141 | central river and road area |
| 4 | 134 | western mainland |
| 5 | 129 | central fields / Pochinki area |

The kill map is different from the landing map. Some places are not the biggest landing spots, but they become dangerous because people rotate through them later.

## 8. Overall player activity

![Player position heatmap](outputs/figures/player_position_heatmap.png)

This heatmap uses all player position records, not just landing or death points.

The busiest areas are mostly around:

- central Erangel
- Pochinki, School, and Rozhok routes
- western and eastern roads
- bridge and rotation areas

This is useful because it shows player traffic instead of only single events.

## 9. Early, mid, and late game

![Early mid late heatmaps](outputs/figures/early_mid_late_position_heatmaps.png)

Breaking the map into phases makes the match flow easier to see.

In early game, players are spread out because everyone is landing and looting. In mid game, movement starts to pull players toward roads, compounds, and safe-zone routes. In late game, there are fewer players left, so the activity becomes much more concentrated.

This matched what I expected from PUBG: the map starts wide, then the circle and player fights force everyone into smaller areas.

## 10. Deaths over time

![Deaths over time](outputs/figures/deaths_over_time_histogram.png)

This plot shows when deaths happen during the match.

The early part of the game has a lot of fighting because players land near each other and contest loot. Later on, the number of players is lower, but fights become more tied to rotations and safe-zone pressure.

## 11. Winner movement paths

![Sample rotation paths](outputs/figures/sample_rotation_paths.png)

For this part, I extracted winners from `LogMatchEnd` and then plotted sampled movement paths.

The paths are sampled instead of plotting every single position, because the raw position data is too dense and would make the chart messy.

This figure is not meant to prove one perfect winning strategy. It is more of a visual example of how winners move across the map after landing.

## 12. Hotspot table

![Hotspot table](outputs/figures/top_hotspot_table.png)

The hotspot table was made by splitting the map into grid cells and counting how many landing or kill events happened in each cell.

This is a simple method, but it is easy to explain and works well for comparing busy areas.

## 13. Main findings

My main findings were:

- Landing spots are clustered instead of random.
- Kill hotspots are often near central routes and rotation areas.
- Central Erangel stays important through most of the match.
- Early game has the most position records because most players are still alive.
- Late game movement is much more concentrated.
- Winner paths vary, so the sample paths are better treated as examples than as a fixed strategy.

## 14. Limitations

There are a few limitations in this project.

First, landing spots are estimated from position data, so they are not perfect. A real landing event would be cleaner, but it is not always available or consistent.

Second, the hotspot method uses grid bins. If the bin size changes, the exact hotspot counts can also change.

Third, this is only a sample of matches. More matches would make the results more reliable.

Finally, the map coordinates are treated as an approximate 2D map. That is enough for this project, but it does simplify the real game world.

## 15. How to run it

Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the analysis using the existing raw data:

```bash
python -m src.main
```

Download and analyze one match:

```bash
python -m src.main --download --match-id MATCH_ID --platform steam
```

Download and analyze matches from a CSV:

```bash
python -m src.main --download --match-ids-csv matches.csv
```

## 16. Conclusion

The project shows how PUBG telemetry can be turned into useful map-level information. The clearest pattern is that Erangel has strong activity around central areas and common rotation routes. Landings, kills, and movement do not happen randomly. They follow the structure of the map, loot areas, roads, and the pressure from the shrinking safe zone.

Overall, this was a useful way to connect raw event logs with actual gameplay behavior.
