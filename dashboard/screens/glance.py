"""At a glance (Make it yours, #25): the strongest and weakest findings of the
four screens side by side. Findings only, not a recommendation (spec.md keeps
the recommendation with Ellen). Every figure comes from a metric another
screen already shows; nothing new is computed here.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics
from dashboard.screens.hours import hour_label

PERIOD = "January–September 2026 against 2023"
MYLE_NOTE = ("Part of revenue is estimated. Includes Myle revenue estimate from 2025 onward; "
             "earlier years exclude Myle.")
TOP = 3


@st.cache_data(ttl=600)
def load() -> dict[str, pd.DataFrame]:
    engine = db.get_engine()
    return {
        "held_up": metrics.neighborhood_revenue_held_up(engine),
        "losses": metrics.neighborhood_losses(engine),
        "rpm": metrics.neighborhood_revenue_per_mile(engine),
        "hour_rpm": metrics.hour_revenue_per_mile(engine),
        "by_hour": metrics.trips_per_day_by_hour(engine),
        "by_day": metrics.trips_per_day_by_weekday(engine),
        "share": metrics.lower_manhattan_share(engine),
        "fee": metrics.fee_verdict(engine),
    }


def signed(change_pct: float) -> str:
    """A change in percent (34.5) with its sign ("+34.5%")."""
    return ("+" if change_pct > 0 else "") + charts.fmt(change_pct / 100, "percent")


def show() -> None:
    st.title("At a glance")
    data = load()
    if any(df.empty for df in data.values()):
        charts.nothing_to_show(note="No trips found for January 2023 to September 2026.")
        return
    charts.headline("Where the business held up, and where it didn't",
                    f"{PERIOD}, from the four screens. Findings, not a recommendation.")
    held, lost, below = st.columns(3)
    with held:
        show_held_up(data)
    with lost:
        show_lost(data)
    with below:
        show_below(data)
    show_lower_manhattan(data)
    st.caption(MYLE_NOTE)


def show_held_up(data: dict) -> None:
    best = data["held_up"].head(TOP)
    day = data["by_day"].sort_values("trips_per_day", ascending=False).iloc[0]
    hours = data["by_hour"].sort_values("trips_per_day", ascending=False).head(TOP)
    charts.finding_card("Held up", [
        ("Revenue held up best", [f"{r.neighborhood}  {signed(r.change_pct)}" for r in best.itertuples()]),
        ("Busiest day", [f"{day['weekday']}  {charts.fmt(day['trips_per_day'], 'rate')} trips a day"]),
        ("Busiest hours", [f"{hour_label(r.hour)}  {charts.fmt(r.trips_per_day, 'rate')} trips a day"
                           for r in hours.itertuples()]),
    ], tone="accent")


def show_lost(data: dict) -> None:
    worst = data["losses"].head(TOP)
    charts.finding_card("Lost the most", [
        ("Trips lost", [f"{r.neighborhood}  {charts.fmt(r.trips_lost, 'count')} trips" for r in worst.itertuples()]),
        ("Revenue lost", [f"{r.neighborhood}  -{charts.fmt(-r.revenue_lost, 'money')}"
                          for r in worst.itertuples()]),
    ], tone="loss")


def show_below(data: dict) -> None:
    rpm = data["rpm"]
    flagged = rpm[rpm["not_worth_the_effort"]].sort_values("revenue_per_mile")
    hours = data["hour_rpm"]
    flagged_hours = hours[hours["not_worth_the_effort"]].sort_values("hour")
    company = rpm["company_revenue_per_mile"].iloc[0]
    charts.finding_card(f"Below company revenue per mile ({charts.fmt(company, 'money')})", [
        ("Neighborhoods, 15% or more below",
         [f"{r.neighborhood}  {charts.fmt(r.revenue_per_mile, 'money')}" for r in flagged.itertuples()]
         or ["None"]),
        ("Hours, 15% or more below",
         [f"{hour_label(r.hour)}  {charts.fmt(r.revenue_per_mile, 'money')}" for r in flagged_hours.itertuples()]
         or ["None"]),
    ], tone="neutral")


def show_lower_manhattan(data: dict) -> None:
    share = data["share"].set_index("year").loc[metrics.LAST_YEAR]
    fee = data["fee"].set_index("year").loc[metrics.LAST_YEAR]
    gap = fee["gap_points"]
    st.markdown(" ")
    st.markdown(
        f"**Lower Manhattan, 2026:** {charts.fmt(share['trips_share_pct'] / 100, 'percent')} of trips and "
        f"{charts.fmt(share['revenue_share_pct'] / 100, 'percent')} of revenue. Trips ending there "
        f"{fee['verdict']} than elsewhere ({'+' if gap > 0 else ''}{charts.fmt(gap, 'points')}). "
        f"{metrics.FEE_NOTE}"
    )
