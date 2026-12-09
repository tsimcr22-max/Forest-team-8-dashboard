"""Make it yours (#25): the Borough map screen, checked as Ellen sees it.

Each test opens the real app, picks Borough map in the sidebar, and checks
the tiles, headline, hour bars and top zones against the independent SQL in
test_metrics_borough_map.py, which does not use dashboard.metrics.
"""

import json
import tomllib
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import charts
from tests.conftest import SECRETS
from tests.test_metrics_borough_map import _period, _summary
from tests.test_screen_ridership import headlines, numbers

ROOT = Path(__file__).resolve().parent.parent
SCREEN = "Borough map"


@pytest.fixture(scope="module")
def fresh_cache():
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(engine, fresh_cache, monkeypatch) -> AppTest:
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    return AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()


def open_screen(app: AppTest, borough: str | None = None) -> None:
    assert not app.exception
    screens = app.sidebar.radio[0]
    assert SCREEN in screens.options, "Borough map is not in the screen list"
    screens.set_value(SCREEN).run()
    assert not app.exception, app.exception
    assert SCREEN in [t.value for t in app.title]
    if borough:
        pills = app.button_group[0]
        assert borough in pills.options
        pills.set_value(borough).run()
        assert not app.exception, app.exception


def page_html(app: AppTest) -> str:
    return "\n".join(str(h.proto.body) for h in app.get("html"))


def charts_of(app: AppTest, kind: str) -> list[dict]:
    return [json.loads(c.proto.spec) for c in app.get("plotly_chart")
            if json.loads(c.proto.spec)["data"][0]["type"] == kind]


def test_tiles_all_nyc(app, engine):
    open_screen(app)
    now, then = _summary(engine, 2026), _summary(engine, 2023)
    page = page_html(app)
    assert f"<strong>{now['trips']:,.0f}</strong>" in page
    assert f"<strong>${now['revenue_per_trip']:,.2f}</strong>" in page
    assert f"<strong>{now['miles_per_trip']:,.1f} mi</strong>" in page
    assert f"<strong>{now['tip_rate']:.1%}</strong>" in page
    change = now["trips"] / then["trips"] - 1
    assert f"Trips are down {abs(change):.1%} since 2023" in headlines(app)
    # No borough picked: every borough in the same gray, all five named.
    shown = charts_of(app, "choropleth")[0]["data"]
    assert set(numbers(shown[0]["z"])) == {0}
    assert len(shown[1]["text"]) == 5


def test_tiles_queens_vs_nyc(app, engine):
    open_screen(app, "Queens")
    now, nyc = _summary(engine, 2026, "Queens"), _summary(engine, 2026)
    page = page_html(app)
    assert f"<strong>{now['trips']:,.0f}</strong>" in page
    assert f"{now['trips'] / nyc['trips']:.1%} of NYC trips" in page
    for column in ("revenue_per_trip", "miles_per_trip", "tip_rate"):
        gap = now[column] / nyc[column] - 1
        assert f"{'+' if gap > 0 else '-'}{abs(gap):.1%} vs NYC average" in page, column
    assert f"Queens: {now['trips'] / nyc['trips']:.1%} of the city's trips" in headlines(app)
    # Queens alone in the accent, zoomed in, and the only name on the map.
    shown = charts_of(app, "choropleth")[0]
    z = dict(zip(shown["data"][0]["locations"], numbers(shown["data"][0]["z"])))
    assert z.pop("Queens") == 1 and set(z.values()) == {0}
    assert shown["data"][1]["text"] == ["Queens"]
    lon = shown["layout"]["geo"]["lonaxis"]["range"]
    assert -74.0 < lon[0] < lon[1] < -73.6


def test_hours_and_top_zones_manhattan(app, engine):
    open_screen(app, "Manhattan")
    bars = charts_of(app, "bar")[0]["data"][0]
    by_hour = dict(engine.connect().exec_driver_sql(f"""
        SELECT date_part('hour', t.pickup_at)::int, count(*)
        FROM trip t JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE t.total_amount > 0 AND {_period(2026)} AND z.borough = 'Manhattan'
        GROUP BY 1
    """).all())
    shown = numbers(bars["y"])
    assert shown == pytest.approx([by_hour.get(h, 0) / 273 for h in range(24)])
    peak = max(by_hour, key=by_hour.get)
    # The busiest hour alone in the accent; every other hour gray.
    colors = bars["marker"]["color"]
    assert colors[peak] == charts.ACCENT
    assert {c for h, c in enumerate(colors) if h != peak} == {charts.NEUTRAL}
    top5 = engine.connect().exec_driver_sql(f"""
        SELECT z.zone_name, count(*) AS n FROM trip t JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE t.total_amount > 0 AND {_period(2026)} AND z.borough = 'Manhattan'
        GROUP BY 1 ORDER BY n DESC, 1 LIMIT 5
    """).all()
    page = page_html(app)
    for name, trips in top5:
        assert f"<li><span>{name}</span><b>{trips:,}</b>" in page
