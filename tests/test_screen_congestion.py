"""Issue #21: the Congestion fee screen, checked as Ellen sees it.

Each test opens the real app, picks Congestion fee in the sidebar, and reads
what is on the page. Every figure is checked against the spec's number and
against an independent SQL answer (from test_metrics_congestion.py, which
types the zone list and revenue rule out again instead of using
dashboard.metrics).

What the screen must show (design.md, Screen 4):
- a table with columns Year, Lower Manhattan, Elsewhere, Gap and Verdict, its
  values written as on screen ("-15.7%", "+0.3", "About the same");
- number tiles for lower Manhattan 2026, the 2026 gap, and the 2026 shares;
- a bar chart of the four shares, bars named "Trips 2024", "Trips 2026",
  "Revenue 2024" and "Revenue 2026";
- the note that the comparison does not prove the fee caused the change.
"""

import base64
import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from tests.conftest import SECRETS
from tests.test_metrics_congestion import _change, _share

ROOT = Path(__file__).resolve().parent.parent
YEARS = (2024, 2025, 2026)


@pytest.fixture(scope="module")
def changes(engine) -> dict:
    """Independent change in counted trips, in percent, by (year, group)."""
    return {
        (year, group): _change(engine, year, group == "Lower Manhattan")
        for year in YEARS
        for group in ("Lower Manhattan", "Elsewhere")
    }


@pytest.fixture(scope="module")
def shares(engine) -> dict:
    """Independent lower Manhattan share, in percent, by (what, year)."""
    return {(what, year): float(_share(engine, year, what))
            for what in ("trips", "revenue") for year in (2024, 2026)}


@pytest.fixture
def fresh_cache():
    """Start from the database, not from answers another test left behind."""
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(engine, fresh_cache, monkeypatch) -> AppTest:
    """The app on the real database, switched to Congestion fee."""
    # Streamlit keeps the first settings it reads for the whole test run, and
    # test_db_settings.py opens the app on a made-up server: use the real ones.
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()
    assert "Congestion fee" in app.sidebar.radio[0].options, "Congestion fee is not in the page list"
    return app.sidebar.radio[0].set_value("Congestion fee").run()


def assert_congestion_is_open(app: AppTest) -> None:
    assert not app.exception, app.exception[0].message if app.exception else ""
    assert "Congestion fee" in [t.value for t in app.title], "Congestion fee is not on screen"


def tile_values(app: AppTest) -> list[str]:
    return [tile.value for tile in app.metric]


def words_on_screen(app: AppTest) -> str:
    """Every sentence on the page: headlines, captions, notes."""
    parts = [e.value for kind in ("subheader", "caption", "markdown", "info", "warning")
             for e in app.get(kind)]
    return "\n".join(str(p) for p in parts)


def verdict_table(app: AppTest) -> pd.DataFrame:
    """The year-by-year table, indexed by year, every cell as text."""
    for frame in app.dataframe:
        df = frame.value
        if "Verdict" in df.columns:
            df = df.astype(str)
            df.index = [int(str(year)[:4]) for year in df["Year"]]
            return df
    pytest.fail("No table with a Verdict column on screen")


def numbers(values) -> list:
    """A chart's values as a plain list (Plotly may pack them as base64)."""
    if isinstance(values, dict):
        return np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"]).tolist()
    return list(values)


def share_bars(app: AppTest) -> dict:
    """The share chart's bars: name -> value in percent."""
    for chart in app.get("plotly_chart"):
        trace = json.loads(chart.proto.spec)["data"][0]
        names = [str(n) for n in numbers(trace.get("y", []))]
        if "Trips 2026" in names:
            return {name: value * 100 for name, value in zip(names, numbers(trace["x"]))}
    pytest.fail("No chart with a 'Trips 2026' bar on screen")


def test_ac12_lower_manhattan_change_on_screen(app, changes):
    assert_congestion_is_open(app)
    table = verdict_table(app)
    expected = {
        (2024, "Lower Manhattan"): "-15.7%", (2025, "Lower Manhattan"): "-10.1%",
        (2026, "Lower Manhattan"): "-19.1%",
        (2024, "Elsewhere"): "-16.0%", (2025, "Elsewhere"): "-10.3%",
        (2026, "Elsewhere"): "-13.6%",
    }
    for (year, group), written in expected.items():
        assert f"{changes[(year, group)]:.1f}%" == written  # the database agrees with the spec
        assert table.loc[year, group] == written
    assert "-19.1%" in tile_values(app)


def test_ac13_shares_on_screen(app, shares):
    assert_congestion_is_open(app)
    expected = {("trips", 2024): "9.0%", ("trips", 2026): "8.5%",
                ("revenue", 2024): "14.8%", ("revenue", 2026): "14.2%"}
    bars = share_bars(app)
    for (what, year), written in expected.items():
        assert f"{shares[(what, year)]:.1f}%" == written  # the database agrees with the spec
        assert bars[f"{what.title()} {year}"] == pytest.approx(shares[(what, year)])
    tiles = tile_values(app)
    assert "8.5%" in tiles
    assert "14.2%" in tiles


def test_ac14_gap_and_verdict_on_screen(app, changes):
    assert_congestion_is_open(app)
    table = verdict_table(app)
    expected = {2024: ("+0.3", "about the same"), 2025: ("+0.2", "about the same"),
                2026: ("-5.4", "fell faster")}
    for year, (gap, verdict) in expected.items():
        independent = changes[(year, "Lower Manhattan")] - changes[(year, "Elsewhere")]
        assert f"{independent:+.1f}" == gap  # the database agrees with the spec
        assert table.loc[year, "Gap"] == gap
        assert table.loc[year, "Verdict"].lower() == verdict
    assert "-5.4 points" in tile_values(app)
    assert "does not prove" in words_on_screen(app)


def test_missing_share_year_shows_no_data_not_error(app, monkeypatch):
    """Chris's follow-up on #17: a year with no rows shows "no data", not an error."""
    only_2024 = pd.DataFrame({"year": [2024], "trips_share_pct": [9.0], "revenue_share_pct": [14.8]})
    monkeypatch.setattr(metrics, "lower_manhattan_share", lambda engine: only_2024)
    st.cache_data.clear()
    app.run()
    assert not app.exception, app.exception[0].message if app.exception else ""
    assert "no data" in (words_on_screen(app) + " ".join(tile_values(app))).lower()


def test_myle_revenue_label_on_screen(app):
    """Review finding on #41: spec.md asks every revenue screen for the Myle label,
    because the 2024 revenue share excludes Myle and the 2026 share includes it."""
    assert_congestion_is_open(app)
    label = "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."
    assert label in words_on_screen(app)
