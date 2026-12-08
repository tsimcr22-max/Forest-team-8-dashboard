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
from dashboard.screens import congestion, cover, hours, neighborhoods, ridership

st.set_page_config(page_title="Streetfare Cabs dashboard", layout="wide")

# The app opens on the first screen: the cover.
SCREENS = {
    "Cover": cover.show,
    "Ridership trend": ridership.show,
    "Neighborhoods": neighborhoods.show,
    "Hours and days": hours.show,
    "Congestion fee": congestion.show,
}

charts.screen_selector_style()
choice = st.sidebar.radio("Screen", list(SCREENS))
SCREENS[choice]()
