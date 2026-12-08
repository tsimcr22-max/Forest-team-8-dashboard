"""Issue #19: the Neighborhoods screen, checked as Ellen sees it.

Each test opens the real app, picks Neighborhoods in the sidebar, and reads
what is on the page with all boroughs showing. Every figure is checked against
the spec's number and against the independent SQL in
test_metrics_neighborhoods.py, which does not use dashboard.metrics.
"""

import json
import tomllib
from pathlib import Path

import pytest
import streamlit as st
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from tests.conftest import SECRETS
from tests.test_metrics_neighborhoods import (
    LOSSES_INDEPENDENT, _by_zone, _company, _held_up, _losses_top10,
)
from tests.test_screen_ridership import headlines, numbers, tile_values

ROOT = Path(__file__).resolve().parent.parent
SCREEN = "Neighborhoods"
MYLE_LABEL = "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."


@pytest.fixture(scope="module")
def fresh_cache():
    """Start from the database, not from answers another test file left behind."""
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(engine, fresh_cache, monkeypatch) -> AppTest:
    """The app as it first opens, on the real database."""
    # Streamlit keeps the first settings it reads for the whole test run, and
    # test_db_settings.py opens the app on a made-up server: use the real ones.
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    return AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()


def open_neighborhoods(app: AppTest) -> None:
    """Pick Neighborhoods in the sidebar, as Ellen would."""
    assert not app.exception
    screens = app.sidebar.radio[0]
    assert SCREEN in screens.options, "Neighborhoods is not in the screen list"
    screens.set_value(SCREEN).run()
    assert not app.exception
    assert SCREEN in [t.value for t in app.title], "Neighborhoods is not on screen"


def bar_charts(app: AppTest) -> list[dict]:
    """Each bar chart on screen, as {neighborhood: bar length}, in drawn order."""
    charts = []
    for chart in app.get("plotly_chart"):
        bars = json.loads(chart.proto.spec)["data"][0]
        if bars["type"] == "bar":
            charts.append(dict(zip(numbers(bars["y"]), numbers(bars["x"]))))
    return charts


def captions(app: AppTest) -> str:
    return "\n".join(c.value for c in app.caption)


def test_ac5_losses_on_screen(app, engine):
    open_neighborhoods(app)
    expected = _losses_top10(engine)
    assert len(expected) == 10
    name, trips, revenue = expected[0]
    assert (name, trips, round(revenue)) == ("East Harlem South", -27_035, -396_384)

    trips_lost, revenue_lost = bar_charts(app)[:2]
    assert trips_lost == {name: -trips for name, trips, _ in expected}
    assert revenue_lost == pytest.approx({name: -rev for name, _, rev in expected}, abs=0.01)
    assert max(trips_lost, key=trips_lost.get) == "East Harlem South"

    assert "-27,035" in tile_values(app)
    assert "East Harlem South lost 27,035 trips and $396,384" in headlines(app)


def test_ac6_held_up_on_screen(app, engine):
    open_neighborhoods(app)
    expected = _held_up(engine)
    held_up = bar_charts(app)[2]
    assert list(held_up) == [name for name, _, _ in expected]  # best first
    assert held_up == pytest.approx({name: pct / 100 for name, _, pct in expected})

    shown = [(name, f"{change:+.1%}") for name, change in held_up.items()]
    assert len(shown) == 10
    assert shown[0] == ("West Concourse", "+34.5%")
    assert shown[-1] == ("Upper East Side North", "-23.1%")

    # Each one had at least 1,000 trips in 2023, from a separate count.
    with engine.connect() as conn:
        rows = conn.execute(text(LOSSES_INDEPENDENT), {"b": None})
        trips_2023 = {row.zone_name: row.trips_2023 for row in rows}
    assert all(trips_2023[name] >= 1000 for name in held_up)

    assert "+34.5%" in tile_values(app)
    assert "West Concourse held up best: revenue +34.5%" in headlines(app)


def test_ac7_flagged_neighborhoods_on_screen(app, engine):
    open_neighborhoods(app)
    company = _company(engine)
    flagged = sorted((rpm, name) for name, rpm in _by_zone(engine).items()
                     if rpm <= 0.85 * company)
    assert len(flagged) == 6
    assert f"${company:.2f}" == "$6.12"

    assert len(app.dataframe) == 1
    table = app.dataframe[0].value
    assert list(table["Neighborhood"]) == [name for _, name in flagged]  # lowest first
    assert list(table["Revenue per mile"]) == [f"${rpm:.2f}" for rpm, _ in flagged]
    assert list(table["Below company"]) == [f"{rpm / company - 1:.1%}" for rpm, _ in flagged]
    lowest = table.iloc[0]
    assert (lowest["Neighborhood"], lowest["Revenue per mile"]) == (
        "Washington Heights North", "$4.27")

    assert "6" in tile_values(app)
    assert "$6.12" in tile_values(app)
    assert "$6.12" in headlines(app)


def test_myle_estimate_label_on_screen(app):
    """spec.md: every screen showing revenue carries this label, word for word."""
    open_neighborhoods(app)
    assert MYLE_LABEL in captions(app)
