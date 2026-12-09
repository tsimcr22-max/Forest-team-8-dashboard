"""The dashboard's screen list. Run it with:  streamlit run streamlit_app.py

Each screen is a module in dashboard/screens/ with a show() function. To add
one, import it and give it a line in SCREENS, in the order spec.md lists them.
Every query stays in dashboard/metrics.py and every chart in
dashboard/charts.py.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import streamlit as st

from dashboard import charts
from dashboard.screens import (borough_map, congestion, cover, glance, hours, neighborhoods,
                               ridership)

st.set_page_config(page_title="Streetfare Cabs dashboard", layout="wide")

# The app opens on the first screen: the cover.
SCREENS = {
    "Cover": cover.show,
    "Ridership trend": ridership.show,
    "Neighborhoods": neighborhoods.show,
    "Hours and days": hours.show,
    "Congestion fee": congestion.show,
    "Borough map": borough_map.show,
    "At a glance": glance.show,
}

charts.screen_selector_style()
choice = st.sidebar.radio("Screen", list(SCREENS))

# Each time the viewer changes screen (not on first open), the new screen
# opens at its top and a cab drives by.
last = st.session_state.get("last_screen")
if last is not None and last != choice:
    st.session_state["taxi_runs"] = st.session_state.get("taxi_runs", 0) + 1
    charts.scroll_to_top(st.session_state["taxi_runs"])
    charts.taxi_drive_by(st.session_state["taxi_runs"])
st.session_state["last_screen"] = choice

SCREENS[choice]()
