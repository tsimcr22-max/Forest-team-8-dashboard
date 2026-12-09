"""Borough map (Make it yours, #25): click a borough, or its pill, to zoom in
and filter every figure beside the map to it.

Drawn after the team's nyc-map.html design prototype (map 3/5 left, metrics
2/5 right, one accent, everything else gray), with the dashboard's real data
and house blue.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics
from dashboard.screens.hours import hour_label

PERIOD = "January–September 2026"
PICK = "borough_pick"   # the pills' key: the borough on show
MAP = "borough_click"   # the map's key: its click selection
NOTE = ("Counted trips by pickup borough, January–September 2026; part of fare revenue "
        "is estimated (Includes Myle revenue estimate from 2025 onward; earlier years "
        "exclude Myle). Borough outlines: NYC Taxi & Limousine Commission taxi zones, "
        "merged into boroughs.")


# Each loader is cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_summary(borough: str | None) -> pd.DataFrame:
    return metrics.borough_map_summary(db.get_engine(), borough=borough)


@st.cache_data(ttl=600)
def load_zones(borough: str | None) -> pd.DataFrame:
    return metrics.borough_map_zone_trips(db.get_engine(), borough=borough)


@st.cache_data(ttl=600)
def load_by_hour(borough: str | None) -> pd.DataFrame:
    return metrics.trips_per_day_by_hour(db.get_engine(), borough=borough)


def chosen() -> str | None:
    """The borough on show, or None for all of New York City."""
    pick = st.session_state.get(PICK) or charts.ALL_NYC
    return None if pick == charts.ALL_NYC else pick


def _map_clicked() -> None:
    """A click on a borough picks it; a click on the picked one goes back to All NYC."""
    points = st.session_state[MAP]["selection"]["points"]
    if not points:
        return
    name = points[0].get("location") or points[0].get("text")
    if name in charts.BOROUGH_ORDER:
        st.session_state[PICK] = charts.ALL_NYC if name == chosen() else name


def show() -> None:
    """The headline, then the map and pills beside the four tiles, hours and zones."""
    st.title("Borough map")
    borough = chosen()
    nyc, here = load_summary(None), load_summary(borough)
    zones = load_zones(borough)
    if nyc.empty or here.empty or zones.empty or 2026 not in set(here["year"]):
        charts.nothing_to_show(note=f"No trips found for {PERIOD}.")
        return
    nyc, here = nyc.set_index("year"), here.set_index("year")
    show_headline(here, nyc, borough)
    left, right = st.columns([3, 2], gap="large")
    with left:
        charts.ink_rule()
        show_map(borough)
    with right:
        charts.ink_rule()
        show_tiles(here.loc[2026], nyc.loc[2026], borough)
        by_hour = load_by_hour(borough)
        if not by_hour.empty:
            show_hours(by_hour)
        st.markdown("**Top pickup zones**")
        charts.zone_list(zones)
    st.caption(NOTE)


def show_headline(here: pd.DataFrame, nyc: pd.DataFrame, borough: str | None) -> None:
    """One sentence: the borough's share of trips, and the change since 2023."""
    now = here.loc[2026]["trips"]
    since = ""
    if 2023 in here.index and here.loc[2023]["trips"]:
        change = now / here.loc[2023]["trips"] - 1
        since = (f"{'down' if change < 0 else 'up'} "
                 f"{charts.fmt(abs(change), 'percent')} since 2023")
    if borough is None:
        story = f"Trips are {since}, to {charts.fmt(now, 'count')} in {PERIOD}"
    else:
        share = now / nyc.loc[2026]["trips"]
        story = (f"{borough}: {charts.fmt(share, 'percent')} of the city's trips, "
                 f"{charts.fmt(now, 'count')} in {PERIOD}, {since}")
    charts.headline(story + ".", "Click a borough on the map, or a button under it, to zoom "
                                 "in; click it again to return to all of New York City.")


def show_map(borough: str | None) -> None:
    """The map, then the pills that pick a borough."""
    crumb = f"{charts.ALL_NYC} › {borough}" if borough else charts.ALL_NYC
    st.markdown(f"**{crumb}**")
    st.plotly_chart(charts.borough_map(borough), key=MAP, on_select=_map_clicked,
                    selection_mode="points", width="stretch",
                    config={"displayModeBar": False, "scrollZoom": False})
    charts.pills_style(PICK)
    st.pills("Borough", [charts.ALL_NYC, *charts.BOROUGH_ORDER], key=PICK,
             default=charts.ALL_NYC, label_visibility="collapsed")


def versus(value: float, average: float) -> str:
    """"+12.3% vs NYC average", or "about the NYC average" when it rounds to 0."""
    gap = value / average - 1
    if round(gap, 3) == 0:
        return "about the NYC average"
    return f"{'+' if gap > 0 else '-'}{charts.fmt(abs(gap), 'percent')} vs NYC average"


def show_tiles(now: pd.Series, nyc: pd.Series, borough: str | None) -> None:
    """Trips, average fare, average distance and tip rate; against NYC once a borough is picked."""
    if borough is None:
        notes = ["every trip, Jan–Sep 2026", "fare and extras, before tips", "per trip",
                 "card payments"]
    else:
        notes = [f"{charts.fmt(now['trips'] / nyc['trips'], 'percent')} of NYC trips",
                 versus(now["revenue_per_trip"], nyc["revenue_per_trip"]),
                 versus(now["miles_per_trip"], nyc["miles_per_trip"]),
                 versus(now["tip_rate"], nyc["tip_rate"])]
    charts.panel_tiles([
        ("Trips", charts.fmt(now["trips"], "count"), notes[0]),
        ("Average fare", charts.fmt(now["revenue_per_trip"], "cents"), notes[1]),
        ("Average distance", f"{charts.fmt(now['miles_per_trip'], 'rate')} mi", notes[2]),
        ("Tip rate", charts.fmt(now["tip_rate"], "percent"), notes[3]),
    ])


def show_hours(by_hour: pd.DataFrame) -> None:
    """Trips a day by pickup hour, the busiest hour in the accent."""
    peak = by_hour.loc[by_hour["trips_per_day"].idxmax()]
    st.markdown(f"**Trips by hour of day** · peak {hour_label(peak['hour'])}, "
                f"{charts.fmt(peak['trips_per_day'], 'rate')} a day")
    charts.show(charts.hour_bars(by_hour))
