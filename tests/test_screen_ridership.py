"""Issue #18: the Ridership trend screen, checked as Ellen sees it.

Each test opens the real app, whose first screen is Ridership trend, and
reads what is on the page. Every figure is checked against the spec's number
and against an independent SQL answer that does not use dashboard.metrics.
"""

import base64
import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from tests.conftest import SECRETS

ROOT = Path(__file__).resolve().parent.parent

# Counted trips by year, from fixed date ranges instead of month numbers.
TRIPS_BY_YEAR = """
    SELECT y AS year,
           (SELECT count(*) FROM trip
            WHERE total_amount > 0
              AND pickup_at >= make_date(y, 1, 1)
              AND pickup_at < make_date(y, 10, 1)) AS trips
    FROM generate_series(2023, 2026) AS y
    ORDER BY y
"""

# Each month against the row 12 months before it, worked out in the database.
MONTHLY_CHANGE = """
    WITH months AS (
        SELECT date_trunc('month', pickup_at)::date AS month, count(*) AS trips
        FROM trip
        WHERE total_amount > 0
          AND pickup_at >= DATE '2023-01-01' AND pickup_at < DATE '2026-10-01'
        GROUP BY 1
    ), compared AS (
        SELECT month, trips, lag(trips, 12) OVER (ORDER BY month) AS before
        FROM months
    )
    SELECT month, (trips::float8 / before - 1) * 100 AS change_pct
    FROM compared
    WHERE before IS NOT NULL
    ORDER BY month
"""


@pytest.fixture(scope="module")
def trips_by_year(engine) -> dict:
    with engine.connect() as conn:
        return {row.year: row.trips for row in conn.execute(text(TRIPS_BY_YEAR))}


@pytest.fixture(scope="module")
def monthly_change(engine) -> dict:
    with engine.connect() as conn:
        rows = conn.execute(text(MONTHLY_CHANGE))
        return {(row.month.year, row.month.month): row.change_pct for row in rows}


@pytest.fixture(scope="module")
def fresh_cache():
    """Start from the database, not from answers another test file left behind."""
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(engine, fresh_cache, monkeypatch) -> AppTest:
    """The app on the Ridership trend screen, on the real database.

    Make it yours (#25) put a cover first, so the test picks the screen by name.
    """
    # Streamlit keeps the first settings it reads for the whole test run, and
    # test_db_settings.py opens the app on a made-up server: use the real ones.
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()
    return at.sidebar.radio[0].set_value("Ridership trend").run()


def assert_ridership_is_open(app: AppTest) -> None:
    assert not app.exception
    assert "Ridership trend" in [t.value for t in app.title], "Ridership trend is not on screen"


def tile_values(app: AppTest) -> list[str]:
    return [tile.value for tile in app.metric]


def headlines(app: AppTest) -> str:
    return "\n".join(h.value for h in app.subheader)


def numbers(values) -> list:
    """A chart's values as a plain list (Plotly may pack them as base64)."""
    if isinstance(values, dict):
        return np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"]).tolist()
    return list(values)


def line_with(app: AppTest, points: int) -> tuple[list, list, list[str]]:
    """The chart with this many points: its x values, y values and written labels."""
    found = []
    for chart in app.get("plotly_chart"):
        spec = json.loads(chart.proto.spec)
        y = numbers(spec["data"][0]["y"])
        found.append(len(y))
        if len(y) == points:
            labels = [a["text"] for a in spec["layout"].get("annotations", [])]
            return numbers(spec["data"][0]["x"]), y, labels
    pytest.fail(f"No chart with {points} points on screen; the charts have {found}")


def test_ac1_trips_by_year_on_screen(app, trips_by_year):
    assert_ridership_is_open(app)
    years, trips, labels = line_with(app, points=4)
    shown = {int(str(year)[:4]): int(count) for year, count in zip(years, trips)}
    assert shown == {2023: 590_169, 2024: 495_706, 2025: 444_532, 2026: 381_870}
    assert shown == trips_by_year
    # Every year's count is written on the chart, not only drawn.
    assert sorted(labels) == sorted(f"{count:,}" for count in trips_by_year.values())
    assert "381,870" in tile_values(app)


def test_ac2_yearly_change_on_screen(app, trips_by_year):
    assert_ridership_is_open(app)
    expected = {2024: "-16.0%", 2025: "-10.3%", 2026: "-14.1%"}
    for year, written in expected.items():
        independent = trips_by_year[year] / trips_by_year[year - 1] - 1
        assert f"{independent:.1%}" == written
        assert written in headlines(app)
    since_2023 = trips_by_year[2026] / trips_by_year[2023] - 1
    assert f"{since_2023:.1%}" == "-35.3%"
    assert "-35.3%" in tile_values(app)


def test_ac3_monthly_change_on_screen(app, monthly_change):
    assert_ridership_is_open(app)
    months, changes, labels = line_with(app, points=33)
    dates = [pd.Timestamp(month) for month in months]
    shown = {(d.year, d.month): change * 100 for d, change in zip(dates, changes)}
    assert len(shown) == 33
    assert (min(shown), max(shown)) == ((2024, 1), (2026, 9))
    assert shown == pytest.approx(monthly_change)
    assert f"{monthly_change[(2026, 9)]:.1f}%" == "-4.7%"
    assert "-4.7%" in labels
    assert "-4.7%" in tile_values(app)


def chart_with(app: AppTest, points: int) -> dict:
    """The full Plotly spec of the chart with this many points."""
    for chart in app.get("plotly_chart"):
        spec = json.loads(chart.proto.spec)
        if len(numbers(spec["data"][0]["y"])) == points:
            return spec
    pytest.fail(f"No chart with {points} points on screen")


def test_ac17_monthly_chart_scale_includes_zero_line(app, monthly_change):
    """Issue #55: the 0% line shows Ellen every month is still below the year before."""
    assert_ridership_is_open(app)
    spec = chart_with(app, points=33)
    changes = numbers(spec["data"][0]["y"])

    # Every month sits below 0%, on screen and in the independent database answer.
    assert len(monthly_change) == 33
    assert all(change < 0 for change in monthly_change.values())
    assert all(change < 0 for change in changes)
    assert f"{monthly_change[(2026, 9)]:.1f}%" == "-4.7%"

    # The scale reaches 0%: either a fixed range that spans it or one drawn from zero.
    yaxis = spec["layout"].get("yaxis", {})
    span = yaxis.get("range")
    reaches_zero = (span is not None and min(span) <= 0 <= max(span)) or \
        yaxis.get("rangemode") == "tozero"
    assert reaches_zero, f"The monthly chart's scale does not include 0% (axis: {yaxis})"

    # A flat reference line is drawn across the chart at 0%.
    at_zero = [s for s in spec["layout"].get("shapes", [])
               if s.get("type", "line") == "line" and s.get("y0") == 0 and s.get("y1") == 0
               and str(s.get("yref", "y")).startswith("y")]
    assert at_zero, "No reference line at 0% on the monthly chart"

    # And every month is drawn below that line.
    assert max(changes) < 0


def test_ac4_speeding_up_on_screen(app, monthly_change):
    assert_ridership_is_open(app)
    latest = sum(monthly_change[(2026, m)] for m in (7, 8, 9)) / 3
    before = sum(monthly_change[(2026, m)] for m in (4, 5, 6)) / 3
    assert (f"{latest:.1f}%", f"{before:.1f}%") == ("-10.4%", "-14.9%")
    assert latest >= before  # not worse than the three months before
    assert "-10.4%" in tile_values(app)
    assert "-10.4%" in headlines(app)
    assert "-14.9%" in headlines(app)
    assert "not speeding up" in headlines(app)
