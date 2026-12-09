"""Issue #25, Make it yours: the cover the app opens on.

The cover's big number is checked against the spec (AC-2, -35.3%) and an
independent SQL count; the brief must appear word for word.
"""

import html
import tomllib
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from tests.conftest import SECRETS, scalar

ROOT = Path(__file__).resolve().parent.parent
BRIEF = ROOT / "briefs" / "stakeholder-email.md"

# Counted trips, January–September, from fixed date ranges instead of month numbers.
TRIPS_JAN_SEP = """
    SELECT count(*) FROM trip
    WHERE total_amount > 0
      AND pickup_at >= make_date(:y, 1, 1) AND pickup_at < make_date(:y, 10, 1)
"""


@pytest.fixture(scope="module")
def fresh_cache():
    """Start from the database, not from answers another test file left behind."""
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(engine, fresh_cache, monkeypatch) -> AppTest:
    """The app as it first opens, on the real database."""
    monkeypatch.setattr(st.secrets, "_secrets", tomllib.loads(SECRETS.read_text()))
    return AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()


def page_text(app: AppTest) -> str:
    return html.unescape("\n".join(m.value for m in app.markdown))


def test_app_opens_on_the_cover(app):
    assert not app.exception
    assert app.sidebar.radio[0].value == "Cover"


def test_cover_names_the_database(app):
    text = page_text(app)
    assert "streetfare" in text
    assert "Streetfare Cabs" in text


def test_cover_shows_the_brief_word_for_word(app):
    # The brief is drawn as HTML, not Markdown, so its blank lines (the one after
    # the subject line included) stay on screen. Change approved by Chris Tsimbinos.
    text = html.unescape("\n".join(h.proto.body for h in app.get("html")))
    brief = BRIEF.read_text(encoding="utf-8").strip()
    assert brief in text


def test_cover_number_reconciles(app, engine):
    first = scalar(engine, TRIPS_JAN_SEP, {"y": 2023})
    last = scalar(engine, TRIPS_JAN_SEP, {"y": 2026})
    expected = f"{last / first - 1:.1%}"
    assert expected == "-35.3%"  # AC-2
    text = page_text(app)
    assert expected in text
    assert f"{first:,} trips in 2023" in text and f"{last:,} in 2026" in text


def taxis(app: AppTest) -> int:
    return sum("taxi-drive-by\"" in h.proto.body for h in app.get("html"))


def test_taxi_drives_by_only_when_the_screen_changes(app):
    assert taxis(app) == 0  # first open: no taxi
    app.sidebar.radio[0].set_value("Ridership trend").run()
    assert not app.exception
    assert taxis(app) == 1
    app.run()  # same screen again: no taxi
    assert taxis(app) == 0


def scrolls(app: AppTest) -> int:
    return sum("scrollTo" in h.proto.body for h in app.get("html"))


def test_new_screen_opens_at_the_top_only_when_the_screen_changes(app):
    assert scrolls(app) == 0  # first open: nothing to do
    app.sidebar.radio[0].set_value("Neighborhoods").run()
    assert not app.exception
    assert scrolls(app) == 1
    app.run()  # same screen (as after a filter): the page stays where it is
    assert scrolls(app) == 0
