"""Make it yours (#25): the At a glance screen, checked as Ellen sees it.

Every figure on it is checked against the spec's number and an independent
SQL answer (reused from the other screens' tests, none from dashboard.metrics).
"""

import html
import tomllib
from pathlib import Path

import pytest
import streamlit as st
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from tests.conftest import SECRETS
from tests.test_metrics_congestion import _change, _share
from tests.test_metrics_neighborhoods import _by_zone, _company, _held_up, _losses_top10
from tests.test_screen_hours import REVENUE_PER_HOUR, TRIPS_PER_HOUR, TRIPS_PER_WEEKDAY

ROOT = Path(__file__).resolve().parent.parent
SCREEN = "At a glance"


def hour_label(hour: int) -> str:
    return f"{hour % 12 or 12} {'a.m.' if hour < 12 else 'p.m.'}"


def rows(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).all()


@pytest.fixture(scope="module")
def fresh_cache():
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def page(engine, fresh_cache, monkeypatch) -> str:
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=90).run()
    assert SCREEN in at.sidebar.radio[0].options
    at = at.sidebar.radio[0].set_value(SCREEN).run()
    assert not at.exception
    return html.unescape("\n".join(m.value for m in at.markdown) + "\n"
                         + "\n".join(c.value for c in at.caption))


def test_held_up_top_three_reconcile(page, engine):
    best = sorted(_held_up(engine), key=lambda r: -r[2])[:3]
    assert best[0][0] == "West Concourse" and f"{best[0][2]:+.1f}%" == "+34.5%"  # AC-6
    for name, _, pct in best:
        assert f"{name}  {pct:+.1f}%" in page


def test_busiest_day_and_hours_reconcile(page, engine):
    day = max(rows(engine, TRIPS_PER_WEEKDAY), key=lambda r: r.trips_per_day)
    assert (day.weekday, f"{day.trips_per_day:,.1f}") == ("Thursday", "1,600.6")  # AC-10
    assert f"Thursday  1,600.6 trips a day" in page
    hours = sorted(rows(engine, TRIPS_PER_HOUR), key=lambda r: -r.trips_per_day)[:3]
    assert (hours[0].hour, f"{hours[0].trips_per_day:.1f}") == (17, "108.7")  # AC-9
    for r in hours:
        assert f"{hour_label(r.hour)}  {r.trips_per_day:,.1f} trips a day" in page


def test_lost_the_most_reconciles(page, engine):
    worst = _losses_top10(engine)[:3]
    assert worst[0][:2] == ("East Harlem South", -27035)  # AC-5
    for name, trips, revenue in worst:
        assert f"{name}  {trips:,} trips" in page
        assert f"{name}  -${-revenue:,.0f}" in page


def test_below_company_revenue_per_mile_reconciles(page, engine):
    company = _company(engine)
    assert f"${company:,.2f}" == "$6.12"  # AC-7
    assert "Below company revenue per mile ($6.12)" in page
    flagged = {n: v for n, v in _by_zone(engine).items() if v <= 0.85 * company}
    assert len(flagged) == 6  # AC-7
    for name, rpm in flagged.items():
        assert f"{name}  ${rpm:,.2f}" in page
    per_hour = {r.hour: r.rev / r.miles for r in rows(engine, REVENUE_PER_HOUR)}
    hour_company = sum(r.rev for r in rows(engine, REVENUE_PER_HOUR)) / sum(
        r.miles for r in rows(engine, REVENUE_PER_HOUR))
    slow = sorted(h for h, v in per_hour.items() if v <= 0.85 * hour_company)
    assert slow == [5, 6]  # AC-11
    for h in slow:
        assert f"{hour_label(h)}  ${per_hour[h]:,.2f}" in page


def test_lower_manhattan_line_reconciles(page, engine):
    trips, revenue = _share(engine, 2026, "trips"), _share(engine, 2026, "revenue")
    assert (f"{trips:.1f}%", f"{revenue:.1f}%") == ("8.5%", "14.2%")  # AC-13
    gap = _change(engine, 2026, True) - _change(engine, 2026, False)
    assert f"{gap:.1f}" == "-5.4"  # AC-14
    assert (f"{trips:.1f}% of trips and {revenue:.1f}% of revenue" in page
            and "fell faster than elsewhere (-5.4 points)" in page)
    assert "This does not prove the congestion fee caused the difference." in page


def test_says_findings_not_a_recommendation_and_myle_note(page):
    assert "Findings, not a recommendation." in page
    assert "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle." in page
