# GeoPulse : [deployed here](https://geopulse-cx.streamlit.app)

End-to-end seismic and atmospheric telemetry pipeline. Ingests live USGS earthquake GeoJSON feeds, enriches each epicentre with current Open-Meteo weather context, deduplicates revisions through Bronze/Silver/Gold layers (local SQLite + Databricks Delta notebooks), and serves an interactive dark-mode dashboard.

[![Python](https://img.shields.io/badge/Python-3.12+-38BDF8?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Live_App-F59E0B?style=for-the-badge&logo=streamlit&logoColor=white)](https://geopulse-cx.streamlit.app)
[![Databricks](https://img.shields.io/badge/Databricks-Medallion-FF3B6B?style=for-the-badge&logo=databricks&logoColor=white)](https://www.databricks.com/)
[![SQLite](https://img.shields.io/badge/Storage-SQLite_%2B_Delta-00E5FF?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![PyDeck](https://img.shields.io/badge/Maps-PyDeck-10E8A6?style=for-the-badge)](https://deckgl.readthedocs.io/)

---

## Contents

- [Preview](#preview)
- [Problem & Approach](#problem--approach)
- [Architecture](#architecture)
- [Data Sources](#data-sources)
- [Dashboard Tabs](#dashboard-tabs)
- [Data Model](#data-model)
- [Databricks Pipeline](#databricks-pipeline)
- [Reliability & Deduplication](#reliability--deduplication)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Testing](#testing)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)

---

## Preview

![GeoPulse Dashboard](docs/screenshots/dashboard_overview.png)

---

## Problem & Approach

Public geophysical feeds are noisy: earthquakes arrive as nested GeoJSON, overlapping feeds duplicate events, USGS revises magnitudes after initial detection, and raw payloads carry no atmospheric context.

**GeoPulse** turns those raw feeds into a clean, auditable analytical platform:
1. **Ingest** raw USGS GeoJSON + Open-Meteo weather JSON into `landing_zone/` with retries, jittered backoff, and atomic writes.
2. **Normalize & Deduplicate** into 3NF Silver tables (`earthquake`, `weather_observation`, lookups, `ingestion_file`, `rejected_record`) where newer revisions win.
3. **Model** a Gold star schema (`fact_earthquake` + 5 dimensions) ready for BI and dashboard queries.
4. **Visualize** events on an interactive dark-matter epicentre map with magnitude/region/weather analytics and one-click live refresh.

No API keys are required anywhere.

---

## Architecture

```mermaid
flowchart LR
    A["USGS GeoJSON Feeds<br/>(no API key)"] --> B["Ingestion Layer<br/>src/ingest.py"]
    C["Open-Meteo API<br/>(temp, wind, WMO)"] --> B
    B --> D["Landing Zone<br/>landing_zone/usgs & weather"]
    D --> E["Silver / 3NF Load<br/>src/load_raw.py · Dedup"]
    E --> F["Gold Star Schema<br/>src/transform_star.py"]
    F --> G["SQLite (data/quake.db)<br/>Databricks Delta Notebooks"]
    G --> H["GeoPulse Dashboard<br/>app.py (PyDeck + Charts)"]
```

Additional bundled diagrams:
- [Architecture Diagram](docs/architecture.png)
- [3NF ER Diagram](docs/er_diagram_3nf.png)
- [Star Schema Diagram](docs/star_schema_diagram.png)

---

## Data Sources

| Source | Format | Fields Used | Notes |
| --- | --- | --- | --- |
| [USGS Earthquake GeoJSON](https://earthquake.usgs.gov/earthquakes/feed/v1.0/) | Nested GeoJSON | `geometry.coordinates = [lon, lat, depth_km]`, `mag`, `place`, `tsunami`, `felt`, `sig`, `updated` | Free, no key required |
| [Open-Meteo Forecast API](https://open-meteo.com/en/docs) | JSON | `temperature_2m`, `relative_humidity_2m`, `precipitation`, `wind_speed_10m`, WMO `weather_code` | Current conditions at ingestion time (context, not rupture-time weather) |

---

## Dashboard Tabs

| Tab | What You Can Do |
| --- | --- |
| **Overview** | Sticky Apple frosted-glass Mirror Headbar, inline cohort filter bar, **High-Magnitude Alert Feed** (`M >= 4.8` / Tsunami), self-contained dark-cyberpunk **Global Epicentre Map** with optional WebGL 3D tile mode, magnitude histogram, top regions, and **Hourly Seismic Activity** (`dim_time_of_day`). |
| **Atmospheric Telemetry** | Review weather-at-epicentre KPIs (`Avg Temp`, `Avg Humidity`, `Avg Wind`, `Peak Precip`), weather category breakdown, depth vs magnitude scatter plot, and weather-enriched event rows. |
| **Event Ledger** | Filter events by region, magnitude range, and weather-linked toggle; export the filtered dataset to CSV. |
| **Pipeline & Schema** | Trigger a live **USGS + Open-Meteo Refresh**, inspect the **Automated Data Quality Gate Scorecard** (5 Silver/Gold SQLite integrity checks with `PASS`/`WARN` status), inspect star-schema row counts, and browse ingestion lineage. |

---

## Data Model

### 3NF Silver Layer (`sql/create_tables.sql`)
- Core tables: `earthquake`, `weather_observation`
- Lookup tables: `region`, `network`, `magnitude_type`, `event_type`, `weather_code`
- Governance tables: `ingestion_file` (SHA-256 lineage), `rejected_record` (validation quarantine)

### Gold Star Schema (`sql/create_star_schema.sql`)
- **Fact**: `fact_earthquake` (one row per unique earthquake, enriched with weather measurements)
- **Dimensions**: `dim_date`, `dim_time_of_day`, `dim_region`, `dim_magnitude_class`, `dim_weather_condition`

---

## Databricks Pipeline

Production Databricks notebooks are included under `src/databricks/` and scheduled hourly via [resources/databricks_job.json](resources/databricks_job.json):

| Task | Notebook | Responsibility |
| --- | --- | --- |
| `setup` | `00_setup.py` | Creates `workspace.quake_weather` schema and landing Volume |
| `ingest` | `01_ingest_to_landing.py` | Fetches live API feeds into raw Volume storage |
| `bronze` | `02_bronze.py` | Append-only Delta table with raw JSON and file lineage |
| `silver` | `03_silver.py` | Explicit schema parse, quarantine, and `MERGE` dedup |
| `gold` | `04_gold_star_schema.py` | Builds dimensions and `fact_earthquake` |
| `quality` | `05_quality_checks.py` | Uniqueness, range, and referential integrity gates |

---

## Reliability & Deduplication

- **Retries & Backoff**: exponential backoff + jitter; honors `Retry-After` on HTTP 429; one failed weather lookup never aborts an ingestion run.
- **File & Event Dedup**: tracks file hashes in `ingestion_file` and resolves overlapping USGS revisions by `event_id` (newer `updated` timestamp wins). See [docs/deduplication_strategy.md](docs/deduplication_strategy.md).
- **Schema Evolution**: raw payloads are saved untouched; unknown fields emit warnings without crashing downstream parsing.
- **Quality Gates**: bad records are quarantined in `rejected_record`, and Databricks `05_quality_checks` fails the Job on integrity violations.

---

## Tech Stack

| Layer | Technology | Role |
| --- | --- | --- |
| Dashboard | Streamlit + PyDeck + Matplotlib | Interactive map, charts, ledger, and live refresh |
| Ingestion | Python `requests` | Fault-tolerant HTTP ingestion |
| Local Warehouse | SQLite (`data/quake.db`) | 3NF + Gold star schema built automatically on cold start |
| Cloud Warehouse | Databricks Delta Lake | 6-task medallion job notebooks |
| Analytics | Pandas, NumPy | Querying, filtering, CSV export |
| Testing | pytest | Unit & pipeline integrity tests |

---

## Project Structure

```bash
GeoPulse/
├── .streamlit/
│   └── config.toml                 # Dark obsidian/amber theme
├── docs/
│   ├── screenshots/
│   │   └── dashboard_overview.png  # Live GeoPulse screenshot
│   ├── architecture.png
│   ├── er_diagram_3nf.png
│   ├── star_schema_diagram.png
│   └── deduplication_strategy.md
├── landing_zone/
│   ├── usgs/                       # Raw USGS GeoJSON files
│   └── weather/                    # Raw Open-Meteo JSON files
├── resources/
│   └── databricks_job.json         # Hourly 6-task Databricks Job definition
├── sql/
│   ├── create_tables.sql           # 3NF DDL
│   ├── create_star_schema.sql      # Star schema DDL
│   ├── transform_star.sql          # Star schema SQL transform
│   ├── databricks_create_tables.sql
│   └── dashboard_queries.sql
├── src/
│   ├── ingest.py                   # Live API ingestion CLI
│   ├── load_raw.py                 # Raw JSON -> 3NF SQLite loader
│   ├── transform_star.py           # 3NF -> Gold star schema builder
│   └── databricks/                 # 00_setup through 05_quality_checks
├── tests/                          # pytest suite + sample fixtures
├── app.py                          # GeoPulse Streamlit dashboard
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Quick Start

```bash
git clone https://github.com/being-hv/GeoPulse.git
cd GeoPulse

python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1

pip install --upgrade pip
pip install -r requirements.txt

# Optional: fetch fresh live feeds first
python src/ingest.py --feed 2.5_day --max-events 25

# Build local SQLite 3NF + Gold star schema
python src/load_raw.py
python src/transform_star.py

# Launch dashboard
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501).

`app.py` automatically builds `data/quake.db` from `landing_zone/` if missing on cold start.

---

## Testing

```bash
pytest -q
```

Covers retry/backoff logic, schema-drift handling, 3NF load integrity, deduplication (revised event wins, reload is a no-op, bad records quarantined), and star schema generation.

---

## Deployment

- **Dashboard (Live)**: [https://geopulse-cx.streamlit.app](https://geopulse-cx.streamlit.app) — Streamlit Community Cloud (`being-hv/GeoPulse`, `main`, `app.py`, Python `3.12`).
- **Databricks**: Import the repo as a Git folder, run notebooks `00_setup` through `05_quality_checks`, and attach an hourly trigger via `resources/databricks_job.json`.

---

## Troubleshooting

| Issue | Fix |
| --- | --- |
| Map tiles take a moment to load | PyDeck fetches Carto dark-matter tiles in the browser; wait 2–3 seconds on first load. |
| Refresh button times out | Reduce **Max Weather Lookups** in **Pipeline & Schema** or try the `4.5_day` / `all_hour` feed. |
| Port already in use | Run `streamlit run app/app.py --server.port 8502` or `streamlit run app.py --server.port 8502`. |

---

## Final Note

Good data pipelines turn noisy live feeds into trustworthy, queryable insight.
