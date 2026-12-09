"""Issue #20: the Hours and days screen, checked as Ellen sees it.

Each test opens the real app, picks Hours and days in the sidebar, and reads
what is on the page. Every figure is checked against the spec's number and
against an independent SQL answer that does not use dashboard.metrics: hours
read as text with to_char, weekdays by name, and calendar days counted from
a generated list of dates.
"""

import base64
import json
import tomllib
from pathlib import Path

import numpy as np
import pytest
import streamlit as st
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from tests.conftest import SECRETS

ROOT = Path(__file__).resolve().parent.parent
SCREEN = "Hours and days"

# Counted trips a day for each pickup hour, January–September 2026.
TRIPS_PER_HOUR = """
    WITH days AS (
        SELECT count(*) AS n FROM generate_series(DATE '2026-01-01', DATE '2026-09-30',
                                                  INTERVAL '1 day') AS d
    )
    SELECT to_char(pickup_at, 'HH24')::int AS hour,
           count(*)::float8 / (SELECT n FROM days) AS trips_per_day
    FROM trip
    WHERE total_amount > 0
      AND pickup_at >= DATE '2026-01-01' AND pickup_at < DATE '2026-10-01'
    GROUP BY 1
    ORDER BY 1
"""

# Counted trips a day for each weekday, by name, over the number of those days.
TRIPS_PER_WEEKDAY = """
    WITH days AS (
        SELECT trim(to_char(d, 'Day')) AS weekday, count(*) AS n_days
        FROM generate_series(DATE '2026-01-01', DATE '2026-09-30', INTERVAL '1 day') AS d
        GROUP BY 1
    ), trips AS (
        SELECT trim(to_char(pickup_at, 'Day')) AS weekday, count(*) AS trips
        FROM trip
        WHERE total_amount > 0
          AND pickup_at >= DATE '2026-01-01' AND pickup_at < DATE '2026-10-01'
        GROUP BY 1
    )
    SELECT weekday, trips::float8 / n_days AS trips_per_day
    FROM trips JOIN days USING (weekday)
"""

# Revenue and miles per pickup hour, distance records, written out in full.
REVENUE_PER_HOUR = """
    WITH rec AS (
        SELECT to_char(pickup_at, 'HH24')::int AS hour, distance_miles,
               CASE WHEN vendor_id = 6
                    THEN coalesce(total_amount,0) - coalesce(tip_amount,0)
                         - coalesce(tolls_amount,0) - coalesce(mta_tax,0)
                         - coalesce(improvement_surcharge,0)
                         - coalesce(congestion_surcharge,0) - coalesce(cbd_congestion_fee,0)
                    ELSE coalesce(fare_amount,0) + coalesce(extra,0) END AS rev
        FROM trip
        WHERE total_amount > 0 AND distance_miles > 0 AND distance_miles <= 100
          AND pickup_at >= DATE '2026-01-01' AND pickup_at < DATE '2026-10-01'
    )
    SELECT hour, sum(rev)::float8 AS rev, sum(distance_miles)::float8 AS miles
    FROM rec GROUP BY hour ORDER BY hour
"""


def hour_label(hour: int) -> str:
    """An hour the way the screen writes it: 0 is "12 a.m.", 17 is "5 p.m."."""
    return f"{hour % 12 or 12} {'a.m.' if hour < 12 else 'p.m.'}"


@pytest.fixture(scope="module")
def per_hour(engine) -> dict:
    with engine.connect() as conn:
        return {r.hour: r.trips_per_day for r in conn.execute(text(TRIPS_PER_HOUR))}


@pytest.fixture(scope="module")
def per_weekday(engine) -> dict:
    with engine.connect() as conn:
        return {r.weekday: r.trips_per_day for r in conn.execute(text(TRIPS_PER_WEEKDAY))}


@pytest.fixture(scope="module")
def revenue_per_mile(engine) -> tuple[dict, float]:
    """Each hour's revenue per mile, and the company figure from all 24 added up."""
    with engine.connect() as conn:
        rows = conn.execute(text(REVENUE_PER_HOUR)).all()
    company = sum(r.rev for r in rows) / sum(r.miles for r in rows)
    return {r.hour: r.rev / r.miles for r in rows}, company


@pytest.fixture(scope="module")
def fresh_cache():
    """Start from the database, not from answers another test file left behind."""
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(engine, fresh_cache, monkeypatch) -> AppTest:
    """The app opened on the real database, switched to Hours and days."""
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()
    picker = at.sidebar.radio[0]
    if SCREEN not in picker.options:
        pytest.fail(f"{SCREEN} is not in the page list; the screens are {picker.options}")
    return picker.set_value(SCREEN).run()


def assert_hours_is_open(app: AppTest) -> None:
    assert not app.exception, app.exception
    assert SCREEN in [t.value for t in app.title], f"{SCREEN} is not on screen"


def tile_text(app: AppTest) -> str:
    return "\n".join(f"{t.label} {t.value} {t.delta}" for t in app.metric)


def headlines(app: AppTest) -> str:
    return "\n".join(h.value for h in app.subheader)


def numbers(values) -> list:
    """A chart's values as a plain list (Plotly may pack them as base64)."""
    if isinstance(values, dict):
        return np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"]).tolist()
    return list(values)


def chart_with(app: AppTest, points: int) -> dict:
    """The first chart whose first series has this many points, as Plotly JSON."""
    found = []
    for chart in app.get("plotly_chart"):
        spec = json.loads(chart.proto.spec)
        trace = spec["data"][0]
        values = numbers(trace["x"] if trace.get("orientation") == "h" else trace["y"])
        found.append(len(values))
        if len(values) == points:
            return spec
    pytest.fail(f"No chart with {points} points on screen; the charts have {found}")


def test_ac9_trips_per_hour_on_screen(app, per_hour):
    assert_hours_is_open(app)
    spec = chart_with(app, points=24)
    shown = numbers(spec["data"][0]["y"])
    # 24 hours, midnight first, each matching the independent answer.
    assert len(per_hour) == 24
    assert shown == pytest.approx([per_hour[h] for h in range(24)])
    # The 5 p.m. hour is busiest at 108.7 trips a day.
    busiest = max(per_hour, key=per_hour.get)
    assert (busiest, f"{per_hour[busiest]:.1f}") == (17, "108.7")
    labels = [a["text"] for a in spec["layout"].get("annotations", [])]
    assert "108.7" in labels, f"The peak is not written on the line; labels are {labels}"
    assert "5 p.m." in tile_text(app) and "108.7" in tile_text(app)
    assert "5 p.m." in headlines(app) and "108.7" in headlines(app)


def test_ac10_trips_per_weekday_on_screen(app, per_weekday):
    assert_hours_is_open(app)
    spec = chart_with(app, points=7)
    trace = spec["data"][0]
    shown = dict(zip(trace["y"], numbers(trace["x"])))
    # 7 weekdays, each matching the independent answer.
    assert len(per_weekday) == 7
    assert shown == pytest.approx(per_weekday)
    # Thursday highest at 1,600.6; Sunday lowest at 1,111.3.
    assert max(per_weekday, key=per_weekday.get) == "Thursday"
    assert min(per_weekday, key=per_weekday.get) == "Sunday"
    assert f"{per_weekday['Thursday']:,.1f}" == "1,600.6"
    assert f"{per_weekday['Sunday']:,.1f}" == "1,111.3"
    assert "Thursday" in tile_text(app) and "1,600.6" in tile_text(app)
    assert "1,111.3" in tile_text(app)
    assert "Thursday" in headlines(app) and "1,600.6" in headlines(app)


def test_ac11_flagged_hours_on_screen(app, revenue_per_mile):
    assert_hours_is_open(app)
    by_hour, company = revenue_per_mile
    flagged = sorted(h for h, rpm in by_hour.items() if rpm <= 0.85 * company)
    # Only the 5 a.m. and 6 a.m. hours are flagged; the company figure is $6.12.
    assert flagged == [5, 6]
    assert f"${company:.2f}" == "$6.12"
    assert "$6.12" in tile_text(app)
    # The tile names the flagged hours and the rule (changed in Make it yours,
    # #25, approved by Chris Tsimbinos, 2026-12-08; it said "2 hours").
    assert "Hours earning 15%+ below company revenue/mile" in tile_text(app)
    # A no-break space keeps each hour on one line; read it as a space
    # (approved by Chris Tsimbinos, 2026-12-08).
    assert " and ".join(hour_label(h) for h in flagged) in tile_text(app).replace("\u00a0", " ")
    # The table lists exactly the flagged hours, each with its revenue per mile.
    assert app.dataframe, "No table of flagged hours on screen"
    table = app.dataframe[0].value
    rows = [" ".join(str(cell) for cell in row) for row in table.astype(str).values]
    listed = sorted(h for h in range(24) for row in rows
                    if row.split(" ", 2)[:2] == hour_label(h).split(" "))
    assert listed == flagged, f"Table rows: {rows}"
    for h in flagged:
        assert any(f"{by_hour[h]:.2f}" in row for row in rows if hour_label(h) in row)
    assert "5 a.m." in headlines(app) and "6 a.m." in headlines(app)
    assert "$6.12" in headlines(app)
    # The spec's label for any screen showing revenue (approved by Chris Tsimbinos, PR #40).
    myle = "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."
    assert any(myle in c.value for c in app.caption), "The Myle revenue label is not on screen"
