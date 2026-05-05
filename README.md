# PUBG Erangel Telemetry Analysis

Small Python pipeline for PUBG Erangel telemetry. It loads local telemetry files, filters Erangel matches, creates CSV tables, and writes figures to `outputs/`.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Use Existing Data

The repository keeps the current `data/` and `outputs/` folders. If you receive `data_archive.tar.gz` instead of the expanded data folder, unpack it from the project root:

```bash
tar -xzf data_archive.tar.gz
```

Then run:

```bash
python -m src.main
```

## Download Data

One match:

```bash
python -m src.main --download --match-id MATCH_ID --platform steam
```

Many matches from a CSV with a `match_id` column:

```bash
python -m src.main --download --match-ids-csv matches.csv
```

Optional environment variables:

```bash
PUBG_API_KEY=
PUBG_PLATFORM=steam
```

## Outputs

- `data/processed/`
- `outputs/figures/`
- `outputs/tables/top_hotspots.csv`

Main entry point:

```bash
python -m src.main
```
