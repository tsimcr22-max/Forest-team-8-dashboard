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


# ---------------------------------------------------------------------------
# Issue #22: the borough map narrows the three lists (AC-8)
# ---------------------------------------------------------------------------

def choose_borough(app: AppTest, borough: str) -> None:
    """Click a borough on the map. The test browser cannot draw the map, so this
    hands the screen what a click sends it."""
    assert "Click a borough" in captions(app), "The borough map is not on screen"
    app.session_state["borough_map"] = {"borough": borough}
    app.run()
    assert not app.exception
    assert f"Showing {borough}." in captions(app)


def notes(app: AppTest) -> str:
    return "\n".join(i.value for i in app.info)


def test_ac8_queens_filter(app, engine):
    open_neighborhoods(app)
    choose_borough(app, "Queens")
    trips_lost, revenue_lost, held_up = bar_charts(app)

    losses = _losses_top10(engine, "Queens")
    assert losses[0][:2] == ("Forest Hills", -12_867)
    assert trips_lost == {name: -trips for name, trips, _ in losses}
    assert revenue_lost == pytest.approx({name: -rev for name, _, rev in losses}, abs=0.01)
    assert "-12,867" in tile_values(app)
    assert "Forest Hills lost the most trips in Queens" in headlines(app)

    expected = _held_up(engine, "Queens")
    assert (expected[0][0], round(expected[0][2], 1)) == ("Jamaica", -5.0)
    assert list(held_up) == [name for name, _, _ in expected]  # best first
    assert held_up == pytest.approx({name: pct / 100 for name, _, pct in expected})
    assert "Jamaica fell least: -5.0%" in headlines(app)

    # None flagged, the screen says so, and the company figure does not move.
    company = _company(engine)
    assert not [rpm for rpm in _by_zone(engine, "Queens").values() if rpm <= 0.85 * company]
    assert len(app.dataframe) == 0
    assert "No neighborhoods in Queens are flagged" in notes(app)
    assert f"${company:.2f}" == "$6.12"
    assert "$6.12" in tile_values(app)


def test_ac8_show_all_boroughs_resets_the_screen(app):
    open_neighborhoods(app)
    before = bar_charts(app), tile_values(app), headlines(app)
    choose_borough(app, "Queens")
    assert (bar_charts(app), tile_values(app), headlines(app)) != before
    app.button(key="show_all_boroughs").click().run()
    assert not app.exception
    assert (bar_charts(app), tile_values(app), headlines(app)) == before


def test_borough_without_qualifying_neighborhoods_still_shows_losses(app, engine):
    """No Staten Island neighborhood had 1,000 trips in 2023, so questions 4 and 5
    have no answer there; question 3 does, and the company figure still shows."""
    open_neighborhoods(app)
    choose_borough(app, "Staten Island")
    assert not _held_up(engine, "Staten Island")

    # Only neighborhoods that lost trips: some there were level or gained one.
    lost = {name: -trips for name, trips, _ in _losses_top10(engine, "Staten Island") if trips < 0}
    assert len(lost) == 5
    charts = bar_charts(app)
    assert len(charts) == 2
    assert charts[0] == lost
    assert "at least 1,000 trips" in notes(app)
    assert "$6.12" in tile_values(app)


def test_bronx_names_both_tied_neighborhoods_and_explains_the_gain(app, engine):
    """Two Bronx neighborhoods lost the same number of trips, and one of them
    gained revenue, so its bar runs the other way."""
    open_neighborhoods(app)
    choose_borough(app, "Bronx")
    losses = {name: (trips, rev) for name, trips, rev in _losses_top10(engine, "Bronx")}
    assert losses["Melrose South"][0] == losses["West Concourse"][0] == -551
    assert losses["West Concourse"][1] > 0
    assert "Melrose South and West Concourse lost the most trips in the Bronx" in headlines(app)
    assert "A negative revenue figure is a gain." in captions(app)


def test_ac15_revenue_bars_follow_trips_order(app, engine):
    """Issue #53: each neighborhood sits on the same row in both loss charts."""
    from tests.test_charts import drawn_order

    open_neighborhoods(app)
    expected = _losses_top10(engine)  # independent SQL, most trips lost first
    specs = [json.loads(c.proto.spec) for c in app.get("plotly_chart")]
    trips_chart, revenue_chart = [s for s in specs if s["data"][0]["type"] == "bar"][:2]
    trips_rows, revenue_rows = drawn_order(trips_chart), drawn_order(revenue_chart)

    assert trips_rows == [name for name, _, _ in expected]
    assert revenue_rows == trips_rows, "revenue bars are not in the trips-lost order"

    name, trips, revenue = expected[3]
    assert (name, trips, round(revenue)) == ("Morningside Heights", -16_563, -277_009)
    assert trips_rows[3] == revenue_rows[3] == "Morningside Heights"


# Issue #54, AC-16: the held-up headline says how many of the list grew, so
# "held up best" is not read as growth. The count is checked against the
# independent SQL in test_metrics_neighborhoods.py (_held_up).

def _growers(expected: list) -> list:
    return [(name, pct) for name, _, pct in expected if pct > 0]


def test_ac16_held_up_headline_counts_growers_all_boroughs(engine):
    from dashboard import metrics
    from dashboard.screens.neighborhoods import held_up_headline

    expected = _held_up(engine)
    growers = _growers(expected)
    assert len(expected) == 10
    assert [(n, round(p, 1)) for n, p in growers] == [("West Concourse", 34.5)]
    next_best = expected[len(growers)]
    assert (next_best[0], round(next_best[2], 1)) == ("Jamaica", -5.0)

    text_ = held_up_headline(metrics.neighborhood_revenue_held_up(engine), "")
    assert text_.startswith("West Concourse held up best: revenue +34.5%")
    assert f"{len(growers)} of {len(expected)}" in text_
    assert "Jamaica" in text_ and "-5.0%" in text_


def test_ac16_held_up_headline_none_grew_queens(engine):
    from dashboard import metrics
    from dashboard.screens.neighborhoods import held_up_headline

    expected = _held_up(engine, "Queens")
    assert _growers(expected) == []
    assert (expected[0][0], round(expected[0][2], 1)) == ("Jamaica", -5.0)

    queens = metrics.neighborhood_revenue_held_up(engine, borough="Queens")
    text_ = held_up_headline(queens, " in Queens")
    assert f"none of the {len(expected)}" in text_.lower()
    assert "in Queens" in text_
    assert "grew" in text_
    assert "Jamaica fell least" in text_ and "-5.0%" in text_
    assert "held up best" not in text_


def test_ac16_held_up_headline_on_screen_all_boroughs(app, engine):
    open_neighborhoods(app)
    expected = _held_up(engine)
    shown = headlines(app)
    assert f"{len(_growers(expected))} of {len(expected)}" in shown
    assert "West Concourse held up best: revenue +34.5%" in shown
    assert "Jamaica" in shown and "-5.0%" in shown


def test_ac16_held_up_headline_on_screen_queens(app, engine):
    open_neighborhoods(app)
    choose_borough(app, "Queens")
    expected = _held_up(engine, "Queens")
    shown = headlines(app)
    assert f"none of the {len(expected)}" in shown.lower()
    assert "Jamaica fell least" in shown and "-5.0%" in shown


def test_ac16_held_up_headline_edge_cases():
    """AC-16's wording on small made-up lists (review finding 2 and 3 on #61)."""
    import pandas as pd
    from dashboard.screens.neighborhoods import held_up_headline

    def listing(*rows):
        return pd.DataFrame(rows, columns=["neighborhood", "change_pct"])

    # A 0.0% change is not growth: none grew, and the one at 0.0% fell least.
    flat = held_up_headline(listing(("A", 0.0), ("B", -2.0)), " in Brooklyn")
    assert flat == "None of the 2 neighborhoods in Brooklyn grew revenue; A fell least: 0.0%"

    # Several grew: no "only", and the next best is the first that did not grow.
    two = held_up_headline(listing(("A", 12.0), ("B", 3.0), ("C", -1.5)))
    assert two.startswith("A held up best: revenue +12.0%; 2 of 3 neighborhoods grew revenue")
    assert "only" not in two
    assert "the next best, C, changed -1.5%" in two

    # One grew: "only", and the next best with its own number.
    one = held_up_headline(listing(("A", 5.0), ("B", -4.0), ("C", -9.0)))
    assert "only 1 of 3 neighborhoods grew revenue, and the next best, B, changed -4.0%" in one

    # All grew: there is no next best to name.
    every = held_up_headline(listing(("A", 8.0), ("B", 1.0)))
    assert every == "A held up best: revenue +8.0%; 2 of 2 neighborhoods grew revenue"
