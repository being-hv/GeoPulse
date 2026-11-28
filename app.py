"""
GeoPulse — Seismic & Atmospheric Telemetry Pipeline Dashboard.
Reads the local Gold star schema (data/quake.db) built from USGS Earthquake
GeoJSON feeds and Open-Meteo weather observations, with on-demand pipeline
refresh, interactive global epicentre mapping, and formal-cyberpunk Apple
frosted-glass mirror navigation.
"""
from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

# Lightweight simplified continent silhouettes (lon, lat) so the dark cyberpunk
# global epicentre map always renders cleanly even when external GL tiles fail.
WORLD_CONTINENTS = [
    [(-168, 65), (-140, 70), (-95, 70), (-82, 62), (-60, 47), (-75, 35), (-81, 25), (-97, 26), (-88, 21), (-83, 10), (-78, 8), (-92, 15), (-106, 22), (-118, 33), (-125, 48), (-150, 60)],
    [(-80, 10), (-62, 10), (-35, -6), (-39, -18), (-53, -33), (-68, -54), (-74, -46), (-71, -30), (-80, -3)],
    [(-10, 36), (3, 43), (-5, 48), (2, 51), (10, 56), (18, 69), (32, 70), (60, 68), (58, 50), (42, 42), (28, 41), (22, 37), (12, 42), (2, 39), (-8, 37)],
    [(-17, 15), (-12, 28), (-5, 36), (10, 37), (32, 31), (43, 12), (51, 12), (40, -10), (35, -26), (20, -35), (15, -22), (9, 4), (-8, 5)],
    [(28, 41), (45, 42), (62, 52), (72, 72), (105, 77), (140, 72), (178, 66), (160, 56), (140, 45), (129, 35), (121, 24), (109, 18), (104, 2), (97, 15), (89, 22), (80, 8), (68, 24), (56, 26), (44, 13), (34, 29)],
    [(114, -22), (130, -12), (143, -11), (153, -28), (147, -39), (136, -35), (115, -34)],
    [(166, -34), (178, -37), (172, -44), (166, -46)],
]

REPO_ROOT = Path(__file__).resolve().parent
DB_PATH = REPO_ROOT / "data" / "quake.db"

BG_CANVAS = "#090e16"
BG_PANEL = "#0e1522"
GRID_COLOR = "#1c283b"
BORDER_COLOR = "#25344d"
TEXT_PRIMARY = "#eef2f8"
TEXT_MUTED = "#8899b3"

AMBER = "#f59e0b"
CYAN = "#00e5ff"
EMERALD = "#10e8a6"
CRIMSON = "#ff3b6b"
VIOLET = "#8b5cf6"

st.set_page_config(
    page_title="GeoPulse",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _ensure_database() -> None:
    """Build data/quake.db automatically from landing_zone JSON on cold start."""
    if DB_PATH.exists():
        return
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(REPO_ROOT / "src" / "load_raw.py")], cwd=REPO_ROOT, check=False)
    subprocess.run([sys.executable, str(REPO_ROOT / "src" / "transform_star.py")], cwd=REPO_ROOT, check=False)


_ensure_database()

# ---------------------------------------------------------------------------
# Formal-Cyberpunk x Apple Frosted-Glass Mirror Headbar (Zero Emojis)
# ---------------------------------------------------------------------------
GEOPULSE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap');

:root {
    --bg: #06090e;
    --surface: rgba(14, 21, 34, 0.74);
    --border: rgba(245, 158, 11, 0.18);
    --border-subtle: rgba(255, 255, 255, 0.09);
    --text: #eef2f8;
    --muted: #8899b3;
    --amber: #f59e0b;
    --cyan: #00e5ff;
    --emerald: #10e8a6;
    --crimson: #ff3b6b;
}

.stApp {
    background-color: var(--bg);
    background-image:
        linear-gradient(rgba(245, 158, 11, 0.022) 1px, transparent 1px),
        linear-gradient(90deg, rgba(245, 158, 11, 0.022) 1px, transparent 1px),
        radial-gradient(ellipse 65% 40% at 14% -5%, rgba(245, 158, 11, 0.12), transparent 62%),
        radial-gradient(ellipse 50% 35% at 88% 8%, rgba(0, 229, 255, 0.09), transparent 60%);
    background-size: 38px 38px, 38px 38px, 100% 100%, 100% 100%;
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", sans-serif;
}

header[data-testid="stHeader"] {
    background: transparent !important;
}

.block-container {
    padding-top: 1.05rem;
    padding-bottom: 3rem;
    max-width: 1360px;
}

/* Sticky Apple Frosted Mirror Headbar */
.gp-headbar {
    position: sticky;
    top: 0.65rem;
    z-index: 99;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.72rem 1.25rem;
    margin-bottom: 1.15rem;
    border-radius: 18px;
    background: linear-gradient(180deg, rgba(30, 36, 48, 0.62) 0%, rgba(12, 16, 24, 0.58) 100%);
    backdrop-filter: blur(26px) saturate(190%);
    -webkit-backdrop-filter: blur(26px) saturate(190%);
    border: 1px solid rgba(245, 158, 11, 0.28);
    box-shadow:
        inset 0 1px 0 rgba(255, 255, 255, 0.22),
        inset 0 -1px 0 rgba(245, 158, 11, 0.10),
        0 18px 42px rgba(0, 0, 0, 0.50);
    flex-wrap: wrap;
}

.gp-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
}

.gp-mark {
    width: 30px;
    height: 30px;
    border-radius: 9px;
    background: linear-gradient(145deg, #f59e0b 0%, #ff3b6b 100%);
    box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.55), 0 0 14px rgba(245, 158, 11, 0.38);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #06090e;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    font-size: 0.88rem;
}

.gp-name {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.08rem;
    font-weight: 700;
    color: var(--text);
}

.gp-sep { color: rgba(245, 158, 11, 0.45); }

.gp-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
}

.gp-pills {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
}

.gp-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    color: #d7e2f2;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 999px;
    padding: 0.27rem 0.72rem;
}

.gp-pill-live {
    color: var(--emerald);
    border-color: rgba(16, 232, 166, 0.35);
    background: rgba(16, 232, 166, 0.09);
}

/* Segmented Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.25rem;
    background: rgba(14, 21, 34, 0.74);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid var(--border-subtle);
    border-radius: 12px;
    padding: 0.25rem;
    margin-bottom: 1.2rem;
    width: fit-content;
}

.stTabs [data-baseweb="tab"] {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--muted);
    border-radius: 9px;
    padding: 0.44rem 1.05rem;
    border: 1px solid transparent !important;
    background: transparent;
}

.stTabs [aria-selected="true"] {
    color: var(--amber) !important;
    background: rgba(245, 158, 11, 0.12) !important;
    border: 1px solid rgba(245, 158, 11, 0.38) !important;
}

.stTabs [data-baseweb="tab-highlight"] { display: none; }

/* KPI Boxes */
.gp-kpi {
    background: linear-gradient(180deg, rgba(16, 23, 38, 0.85) 0%, rgba(10, 15, 24, 0.94) 100%);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-left: 3px solid var(--accent, var(--amber));
    border-radius: 12px;
    padding: 0.95rem 1.1rem;
    margin-bottom: 0.7rem;
}

.gp-kpi-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.67rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 0.32rem;
}

.gp-kpi-val {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.62rem;
    font-weight: 700;
    color: var(--text);
    line-height: 1.1;
}

.gp-kpi-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.67rem;
    color: var(--accent, var(--amber));
    margin-top: 0.25rem;
}

.gp-section {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--amber);
    margin: 0.8rem 0 0.55rem 0;
}

.gp-card {
    background: linear-gradient(180deg, rgba(16, 23, 38, 0.82) 0%, rgba(10, 15, 24, 0.90) 100%);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 12px;
    padding: 0.9rem 1.05rem;
    margin-bottom: 0.6rem;
}

.stButton > button, .stDownloadButton > button {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    letter-spacing: 0.04em;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(255, 255, 255, 0.05);
    color: var(--text);
}

.stButton > button:hover, .stDownloadButton > button:hover {
    background: rgba(245, 158, 11, 0.12);
    border-color: rgba(245, 158, 11, 0.48);
    color: #ffffff;
}

.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #f59e0b 0%, #f97316 100%);
    border-color: #f59e0b;
    color: #06090e;
    font-weight: 600;
}
</style>
"""

st.markdown(GEOPULSE_CSS, unsafe_allow_html=True)


@st.cache_data(ttl=60)
def load_star_data() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    con = sqlite3.connect(DB_PATH)
    query = """
        SELECT
            f.event_id,
            d.full_date AS event_date,
            t.hour AS hour_utc,
            r.region_name,
            mc.class_name AS magnitude_class,
            wc.description AS weather_desc,
            wc.category AS weather_category,
            f.magnitude,
            f.depth_km,
            f.significance,
            f.tsunami_flag,
            f.felt_reports,
            f.latitude,
            f.longitude,
            f.temperature_c,
            f.relative_humidity_pct,
            f.precipitation_mm,
            f.wind_speed_kmh,
            f.elevation_m
        FROM fact_earthquake f
        LEFT JOIN dim_date d ON f.date_key = d.date_key
        LEFT JOIN dim_time_of_day t ON f.time_key = t.time_key
        LEFT JOIN dim_region r ON f.region_key = r.region_key
        LEFT JOIN dim_magnitude_class mc ON f.mag_class_key = mc.mag_class_key
        LEFT JOIN dim_weather_condition wc ON f.weather_condition_key = wc.weather_condition_key
        ORDER BY f.magnitude DESC
    """
    fact_df = pd.read_sql(query, con)
    lineage_df = pd.read_sql(
        "SELECT * FROM ingestion_file ORDER BY rowid DESC LIMIT 50", con
    )
    table_counts = {}
    for tbl in (
        "fact_earthquake",
        "dim_date",
        "dim_time_of_day",
        "dim_region",
        "dim_magnitude_class",
        "dim_weather_condition",
        "ingestion_file",
        "rejected_record",
    ):
        try:
            table_counts[tbl] = int(con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        except Exception:
            table_counts[tbl] = 0
    con.close()
    return fact_df, lineage_df, table_counts


def render_kpi(label: str, value: str, sub: str, accent: str = AMBER) -> None:
    st.markdown(
        f"""
        <div class="gp-kpi" style="--accent: {accent};">
            <div class="gp-kpi-label">{label}</div>
            <div class="gp-kpi-val">{value}</div>
            <div class="gp-kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _style_ax(fig: plt.Figure, ax: plt.Axes, title: str, xlabel: str = "", ylabel: str = "") -> None:
    fig.patch.set_facecolor(BG_CANVAS)
    ax.set_facecolor(BG_PANEL)
    ax.set_title(title.upper(), color=TEXT_PRIMARY, fontsize=11, fontweight="bold", loc="left", pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=TEXT_MUTED, fontsize=8.6, labelpad=7)
    if ylabel:
        ax.set_ylabel(ylabel, color=TEXT_MUTED, fontsize=8.6, labelpad=7)
    ax.tick_params(colors=TEXT_MUTED, labelsize=8.3, length=0)
    ax.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.7, alpha=0.85)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(BORDER_COLOR)


def chart_magnitude_hist(df: pd.DataFrame) -> plt.Figure:
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    ax.hist(df["magnitude"].dropna(), bins=16, color=AMBER, edgecolor=BG_CANVAS, alpha=0.9)
    _style_ax(fig, ax, "Magnitude Distribution", "Magnitude (Richter / Mw)", "Event Count")
    fig.tight_layout()
    return fig


def chart_top_regions(df: pd.DataFrame, top_n: int = 10) -> plt.Figure:
    plt.style.use("dark_background")
    counts = df["region_name"].fillna("Unknown").value_counts().head(top_n).sort_values()
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    grad = np.linspace(0.35, 1.0, len(counts))
    colors = [plt.cm.YlOrRd(v) for v in grad]
    bars = ax.barh(counts.index.astype(str), counts.values, color=colors, edgecolor=BG_CANVAS, height=0.68)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + max(counts.values, default=1) * 0.02, bar.get_y() + bar.get_height() / 2, f"{int(w)}", va="center", color=TEXT_PRIMARY, fontsize=8.2)
    ax.set_xlim(0, max(counts.values, default=1) * 1.18)
    _style_ax(fig, ax, f"Top {top_n} Seismic Regions", "Events", "")
    ax.grid(axis="x", color=GRID_COLOR, linestyle="--", linewidth=0.7, alpha=0.85)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return fig


def chart_depth_vs_mag(df: pd.DataFrame) -> plt.Figure:
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    sc = ax.scatter(
        df["depth_km"],
        df["magnitude"],
        c=df["magnitude"],
        cmap="autumn_r",
        alpha=0.82,
        s=55,
        edgecolors=BG_CANVAS,
        linewidths=0.6,
    )
    cbar = fig.colorbar(sc, ax=ax)
    cbar.ax.tick_params(colors=TEXT_MUTED, labelsize=8)
    _style_ax(fig, ax, "Depth vs Magnitude", "Depth (km)", "Magnitude")
    fig.tight_layout()
    return fig


def chart_weather_categories(df: pd.DataFrame) -> plt.Figure:
    plt.style.use("dark_background")
    sub = df[df["weather_category"].notna()]
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    if sub.empty:
        ax.text(0.5, 0.5, "No weather observations linked", ha="center", va="center", color=TEXT_MUTED)
        _style_ax(fig, ax, "Weather at Epicentre")
    else:
        counts = sub["weather_category"].value_counts()
        palette = [CYAN, EMERALD, VIOLET, AMBER, CRIMSON]
        bars = ax.bar(counts.index.astype(str), counts.values, color=[palette[i % len(palette)] for i in range(len(counts))], edgecolor=BG_CANVAS, width=0.58)
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.3, f"{int(h)}", ha="center", va="bottom", color=TEXT_PRIMARY, fontsize=8.5, fontweight="bold")
        ax.set_ylim(0, max(counts.values, default=1) * 1.22)
        _style_ax(fig, ax, "Weather Conditions at Epicentre", "", "Linked Events")
    fig.tight_layout()
    return fig


def chart_hourly_activity(df: pd.DataFrame) -> plt.Figure:
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    if "hour_utc" in df.columns and df["hour_utc"].notna().any():
        counts = df.groupby("hour_utc").size().reindex(range(24), fill_value=0)
        bars = ax.bar(counts.index, counts.values, color=CYAN, edgecolor=BG_CANVAS, width=0.72, alpha=0.88)
        for idx, b in enumerate(bars):
            if counts.iloc[idx] == counts.max() and counts.max() > 0:
                b.set_color(AMBER)
        _style_ax(fig, ax, "UTC Hourly Seismic Cadence (dim_time_of_day)", "UTC Hour (00-23)", "Events")
        ax.set_xticks(range(0, 24, 3))
    else:
        ax.text(0.5, 0.5, "No hourly telemetry", ha="center", va="center", color=TEXT_MUTED)
        _style_ax(fig, ax, "UTC Hourly Seismic Cadence")
    fig.tight_layout()
    return fig


def chart_global_epicentre_map(df: pd.DataFrame) -> plt.Figure:
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(12.2, 4.9))
    fig.patch.set_facecolor(BG_CANVAS)
    ax.set_facecolor("#050a12")

    for poly in WORLD_CONTINENTS:
        ax.add_patch(
            MplPolygon(
                poly,
                closed=True,
                facecolor="#101b2e",
                edgecolor="#263b5e",
                linewidth=0.85,
                zorder=1,
            )
        )

    ax.set_xlim(-180, 180)
    ax.set_ylim(-62, 82)
    ax.set_xticks(range(-150, 181, 30))
    ax.set_yticks(range(-45, 76, 15))
    ax.grid(color="#152236", linestyle=":", linewidth=0.65, alpha=0.8, zorder=0)
    ax.tick_params(colors=TEXT_MUTED, labelsize=8, length=0)
    for sp in ("top", "right", "left", "bottom"):
        ax.spines[sp].set_color("#1e2d45")

    sub = df.dropna(subset=["latitude", "longitude", "magnitude"]).copy()
    if not sub.empty:
        colors = np.where(sub["magnitude"] >= 5.0, CRIMSON, np.where(sub["magnitude"] >= 3.5, AMBER, CYAN))
        sizes = np.clip((sub["magnitude"] ** 2.35) * 4.5, 22, 420)
        ax.scatter(
            sub["longitude"],
            sub["latitude"],
            s=sizes,
            c=colors,
            alpha=0.78,
            edgecolors="#ffffff",
            linewidths=0.55,
            zorder=3,
        )
        # Annotate top 2 strongest earthquakes cleanly
        top_ev = sub.nlargest(2, "magnitude")
        for _, row in top_ev.iterrows():
            ax.annotate(
                f"M{row['magnitude']:.1f} {str(row['region_name'])[:14]}",
                xy=(row["longitude"], row["latitude"]),
                xytext=(6, 6),
                textcoords="offset points",
                color="#fef3c7",
                fontsize=8.2,
                fontweight="bold",
                zorder=4,
            )
    ax.set_title(
        "GLOBAL EPICENTRE TELEMETRY (CYAN < M3.5 · AMBER M3.5-4.9 · CRIMSON >= M5.0)",
        color=TEXT_PRIMARY,
        fontsize=10.5,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    fig.tight_layout()
    return fig


def run_local_quality_gates() -> tuple[list[dict], float]:
    """Execute SQLite Gold/Silver data contract checks mirroring Databricks 05_quality_checks."""
    con = sqlite3.connect(DB_PATH)
    q = lambda sql: int(con.execute(sql).fetchone()[0])  # noqa: E731
    checks_raw = [
        ("Silver: NULL event_id count", q("SELECT COUNT(*) FROM earthquake WHERE event_id IS NULL")),
        ("Silver: Duplicate event_id count", q("SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM earthquake")),
        ("Silver: Out-of-bounds lat/lon", q("SELECT COUNT(*) FROM earthquake WHERE latitude NOT BETWEEN -90 AND 90 OR longitude NOT BETWEEN -180 AND 180")),
        ("Silver: Magnitude outside [-2, 10]", q("SELECT COUNT(*) FROM earthquake WHERE magnitude NOT BETWEEN -2 AND 10")),
        ("Gold vs Silver row parity diff", abs(q("SELECT COUNT(*) FROM fact_earthquake") - q("SELECT COUNT(*) FROM earthquake"))),
        ("Gold: NULL dimension foreign keys", q("SELECT COUNT(*) FROM fact_earthquake WHERE date_key IS NULL OR time_key IS NULL OR region_key IS NULL OR mag_class_key IS NULL OR weather_condition_key IS NULL")),
        ("Gold: Orphan region dimension keys", q("SELECT COUNT(*) FROM fact_earthquake f LEFT JOIN dim_region r USING(region_key) WHERE r.region_key IS NULL")),
        ("Quarantine: rejected_record rows", q("SELECT COUNT(*) FROM rejected_record")),
    ]
    cov_row = con.execute("SELECT ROUND(100.0 * AVG(CASE WHEN weather_condition_key <> -1 THEN 1 ELSE 0 END), 1) FROM fact_earthquake").fetchone()
    cov_pct = float(cov_row[0] or 0.0) if cov_row else 0.0
    con.close()
    rows = [
        {
            "Contract Check": name,
            "Observed Violations": val,
            "Status": "PASS" if val == 0 else "WARN",
        }
        for name, val in checks_raw
    ]
    return rows, cov_pct


def render_epicentre_map(df: pd.DataFrame, use_pydeck: bool = False) -> None:
    if not use_pydeck:
        st.pyplot(chart_global_epicentre_map(df), width="stretch")
        return

    map_df = df.dropna(subset=["latitude", "longitude", "magnitude"]).copy()
    if map_df.empty:
        st.info("No geolocated events match the active filters.")
        return

    map_df["radius"] = np.clip(map_df["magnitude"] ** 2.6 * 1200, 15000, 420000)
    map_df["color_r"] = np.where(map_df["magnitude"] >= 5.0, 255, np.where(map_df["magnitude"] >= 3.5, 245, 0))
    map_df["color_g"] = np.where(map_df["magnitude"] >= 5.0, 59, np.where(map_df["magnitude"] >= 3.5, 158, 229))
    map_df["color_b"] = np.where(map_df["magnitude"] >= 5.0, 107, np.where(map_df["magnitude"] >= 3.5, 11, 255))
    map_df["tooltip_region"] = map_df["region_name"].fillna("Unknown")

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=map_df,
        get_position="[longitude, latitude]",
        get_radius="radius",
        get_fill_color="[color_r, color_g, color_b, 185]",
        get_line_color="[255, 255, 255, 90]",
        line_width_min_pixels=1,
        pickable=True,
    )
    view_state = pdk.ViewState(
        latitude=float(map_df["latitude"].median()),
        longitude=float(map_df["longitude"].median()),
        zoom=1.35,
        pitch=0,
    )
    st.pydeck_chart(
        pdk.Deck(
            layers=[layer],
            initial_view_state=view_state,
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            tooltip={"text": "{tooltip_region}\nMagnitude: {magnitude}\nDepth: {depth_km} km"},
        ),
        width="stretch",
    )


fact_df, lineage_df, table_counts = load_star_data()

weather_linked = int(fact_df["temperature_c"].notna().sum()) if not fact_df.empty else 0
max_mag = float(fact_df["magnitude"].max()) if not fact_df.empty else 0.0
avg_mag = float(fact_df["magnitude"].mean()) if not fact_df.empty else 0.0
tsunami_cnt = int((fact_df["tsunami_flag"] == 1).sum()) if not fact_df.empty else 0

# Apple Frosted Mirror Headbar
st.markdown(
    f"""
    <div class="gp-headbar">
        <div class="gp-brand">
            <span class="gp-mark">G</span>
            <span class="gp-name">GeoPulse</span>
            <span class="gp-sep">/</span>
            <span class="gp-sub">Seismic &amp; Atmospheric Telemetry</span>
        </div>
        <div class="gp-pills">
            <span class="gp-pill">{len(fact_df)} Events</span>
            <span class="gp-pill">Max M{max_mag:.1f}</span>
            <span class="gp-pill">{weather_linked} Weather Linked</span>
            <span class="gp-pill gp-pill-live">Gold Star Schema</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Tabs
t_overview, t_weather, t_ledger, t_pipeline = st.tabs(
    ["Overview", "Atmospheric Telemetry", "Event Ledger", "Pipeline & Schema"]
)

# ---------------------------------------------------------------------------
# TAB 1: Overview
# ---------------------------------------------------------------------------
with t_overview:
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi("Total Events", f"{len(fact_df)}", "fact_earthquake", AMBER)
    with k2:
        render_kpi("Avg Magnitude", f"M{avg_mag:.2f}", "mean intensity", CYAN)
    with k3:
        render_kpi("Peak Magnitude", f"M{max_mag:.2f}", "strongest recorded", CRIMSON)
    with k4:
        render_kpi("Weather Linked", f"{weather_linked}", "Open-Meteo context", EMERALD)
    with k5:
        render_kpi("Tsunami Flags", f"{tsunami_cnt}", "active alerts", VIOLET)

    m_hdr, m_tog = st.columns([3.5, 1.5])
    with m_hdr:
        st.markdown("<div class='gp-section'>Global Epicentre Map</div>", unsafe_allow_html=True)
    with m_tog:
        use_3d_deck = st.checkbox("Interactive WebGL 3D Tiles", value=False)
    render_epicentre_map(fact_df, use_pydeck=use_3d_deck)

    sig_events = fact_df[(fact_df["magnitude"] >= 4.8) | (fact_df["tsunami_flag"] == 1)].head(5)
    if not sig_events.empty:
        badges = " &nbsp;|&nbsp; ".join(
            f"<strong>M{r['magnitude']:.1f}</strong> {r['region_name']} ({r['depth_km']:.0f}km)"
            for _, r in sig_events.iterrows()
        )
        st.markdown(
            f"<div class='gp-card' style='border-left:3px solid #ff3b6b;padding:0.65rem 1rem;'><span style='color:#ff3b6b;font-family:JetBrains Mono,monospace;font-size:0.72rem;font-weight:700;'>HIGH-MAGNITUDE ALERT FEED:</span> <span style='font-size:0.84rem;color:#eef2f8;'>{badges}</span></div>",
            unsafe_allow_html=True,
        )

    c1, c2 = st.columns(2)
    with c1:
        st.pyplot(chart_magnitude_hist(fact_df), width="stretch")
    with c2:
        st.pyplot(chart_top_regions(fact_df), width="stretch")
    st.pyplot(chart_hourly_activity(fact_df), width="stretch")

# ---------------------------------------------------------------------------
# TAB 2: Atmospheric Telemetry
# ---------------------------------------------------------------------------
with t_weather:
    w_df = fact_df[fact_df["temperature_c"].notna()].copy()
    w1, w2, w3, w4 = st.columns(4)
    with w1:
        avg_temp = float(w_df["temperature_c"].mean()) if not w_df.empty else 0.0
        render_kpi("Avg Temp", f"{avg_temp:.1f} C", "at epicentre", AMBER)
    with w2:
        avg_hum = float(w_df["relative_humidity_pct"].mean()) if not w_df.empty else 0.0
        render_kpi("Avg Humidity", f"{avg_hum:.0f}%", "relative humidity", CYAN)
    with w3:
        avg_wind = float(w_df["wind_speed_kmh"].mean()) if not w_df.empty else 0.0
        render_kpi("Avg Wind", f"{avg_wind:.1f} km/h", "surface wind speed", EMERALD)
    with w4:
        max_precip = float(w_df["precipitation_mm"].max()) if not w_df.empty else 0.0
        render_kpi("Peak Precip", f"{max_precip:.1f} mm", "current conditions", VIOLET)

    a1, a2 = st.columns(2)
    with a1:
        st.pyplot(chart_weather_categories(fact_df), width="stretch")
    with a2:
        st.pyplot(chart_depth_vs_mag(fact_df), width="stretch")

    st.markdown("<div class='gp-section'>Events with Epicentre Weather</div>", unsafe_allow_html=True)
    w_cols = ["event_id", "region_name", "magnitude", "depth_km", "weather_desc", "temperature_c", "relative_humidity_pct", "wind_speed_kmh"]
    st.dataframe(w_df[[c for c in w_cols if c in w_df.columns]], width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# TAB 3: Event Ledger
# ---------------------------------------------------------------------------
with t_ledger:
    f1, f2, f3 = st.columns([2, 1.5, 1])
    with f1:
        regions = sorted(fact_df["region_name"].dropna().unique().tolist())
        sel_regions = st.multiselect("Filter Regions", options=regions, placeholder="All regions")
    with f2:
        min_m = float(fact_df["magnitude"].min()) if not fact_df.empty else 0.0
        max_m = float(fact_df["magnitude"].max()) if not fact_df.empty else 10.0
        mag_range = st.slider("Magnitude Range", min_m, max(max_m, min_m + 0.1), (min_m, max_m))
    with f3:
        weather_only = st.checkbox("Weather-linked only")

    ledger = fact_df[
        (fact_df["magnitude"] >= mag_range[0]) & (fact_df["magnitude"] <= mag_range[1])
    ].copy()
    if sel_regions:
        ledger = ledger[ledger["region_name"].isin(sel_regions)]
    if weather_only:
        ledger = ledger[ledger["temperature_c"].notna()]

    show_cols = [
        "event_id", "event_date", "region_name", "magnitude", "magnitude_class",
        "depth_km", "tsunami_flag", "weather_category", "temperature_c", "wind_speed_kmh",
    ]
    st.dataframe(ledger[[c for c in show_cols if c in ledger.columns]], width="stretch", hide_index=True)
    st.download_button(
        "Export Filtered CSV",
        data=ledger.to_csv(index=False).encode("utf-8"),
        file_name="geopulse_events_filtered.csv",
        mime="text/csv",
    )

# ---------------------------------------------------------------------------
# TAB 4: Pipeline & Schema
# ---------------------------------------------------------------------------
with t_pipeline:
    st.markdown("<div class='gp-section'>Live Ingestion &amp; Refresh</div>", unsafe_allow_html=True)
    r_col, info_col = st.columns([1.2, 2.5])
    with r_col:
        feed_choice = st.selectbox("USGS Feed", ["2.5_day", "all_hour", "4.5_day", "all_day"])
        max_ev = st.slider("Max Weather Lookups", 5, 40, 20)
        if st.button("Run Pipeline Refresh", type="primary", width="stretch"):
            with st.spinner("Ingesting live USGS & Open-Meteo feeds and rebuilding star schema..."):
                subprocess.run([sys.executable, str(REPO_ROOT / "src" / "ingest.py"), "--feed", feed_choice, "--max-events", str(max_ev)], cwd=REPO_ROOT, check=False)
                subprocess.run([sys.executable, str(REPO_ROOT / "src" / "load_raw.py")], cwd=REPO_ROOT, check=False)
                subprocess.run([sys.executable, str(REPO_ROOT / "src" / "transform_star.py")], cwd=REPO_ROOT, check=False)
                load_star_data.clear()
            st.success("Pipeline refresh completed.")
            st.rerun()
    with info_col:
        st.markdown(
            """
            <div class="gp-card">
                <strong>Medallion Flow (Local SQLite + Databricks Delta)</strong><br/>
                <span style="color:#8899b3;font-size:0.85rem;">
                    1. <code>src/ingest.py</code> fetches USGS GeoJSON and Open-Meteo weather into <code>landing_zone/</code> with retries and atomic writes.<br/>
                    2. <code>src/load_raw.py</code> normalizes into 3NF SQLite tables with SHA-256 lineage and event deduplication.<br/>
                    3. <code>src/transform_star.py</code> builds the Gold star schema (<code>fact_earthquake</code> + 5 dimension tables).<br/>
                    4. Production Databricks notebooks live in <code>src/databricks/</code> (<code>00_setup</code> through <code>05_quality_checks</code>).
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div class='gp-section'>Automated Silver/Gold Data Quality Gate Scorecard</div>", unsafe_allow_html=True)
    qc_rows, qc_cov = run_local_quality_gates()
    qc_col1, qc_col2 = st.columns([2.5, 1])
    with qc_col1:
        st.dataframe(pd.DataFrame(qc_rows), width="stretch", hide_index=True)
    with qc_col2:
        all_pass = all(r["Status"] == "PASS" for r in qc_rows)
        render_kpi("Contract Verdict", "ALL PASS" if all_pass else "CHECK WARN", f"{qc_cov:.1f}% weather linked", EMERALD if all_pass else AMBER)

    st.markdown("<div class='gp-section'>Star Schema &amp; Audit Table Counts</div>", unsafe_allow_html=True)
    counts_df = pd.DataFrame([{"Table": k, "Row Count": v} for k, v in table_counts.items()])
    st.dataframe(counts_df, width="stretch", hide_index=True)

    if not lineage_df.empty:
        st.markdown("<div class='gp-section'>Recent Ingestion Lineage</div>", unsafe_allow_html=True)
        st.dataframe(lineage_df.head(20), width="stretch", hide_index=True)
