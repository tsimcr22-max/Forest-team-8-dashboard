"""Screen 1, Ridership trend: how far trips fell, and whether it is speeding up."""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics


# Each loader is cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_yearly() -> pd.DataFrame:
    return metrics.yearly_trips(db.get_engine())


@st.cache_data(ttl=600)
def load_monthly() -> pd.DataFrame:
    return metrics.monthly_yoy_change(db.get_engine())


def percent(change_pct: float) -> str:
    """A change in percent (-16.0), written the house way ("-16.0%")."""
    return charts.fmt(change_pct / 100, "percent")


def show() -> None:
    """Draw the screen as design.md draws it (questions 1 and 2)."""
    st.title("Ridership trend")
    yearly, monthly = load_yearly(), load_monthly()
    if yearly.empty or monthly.empty:
        charts.nothing_to_show(note="No trips found for January 2023 to September 2026.")
        return
    pace = metrics.speeding_up_from(monthly).iloc[0]  # one row: is the decline speeding up?
    show_summary(yearly, monthly, pace)
    show_yearly(yearly)
    show_monthly(monthly, pace)


def show_summary(yearly: pd.DataFrame, monthly: pd.DataFrame, pace: pd.Series) -> None:
    """The screen's main message and its four number tiles."""
    this_year, last_year = yearly.iloc[-1], yearly.iloc[-2]
    since_2023 = this_year["change_vs_2023_pct"]
    still_falling = pace["latest_avg_pct"] < 0
    pace_label = pace["label"] if still_falling else "no longer falling"
    if since_2023 >= 0:
        message = f"Trips rose {percent(since_2023)} from 2023 to 2026."
    else:
        joined = "and" if pace_label == "speeding up" else "but"
        ending = f"the drop is {pace_label}" if still_falling else f"are {pace_label}"
        message = f"Trips fell {percent(-since_2023)} from 2023 to 2026, {joined} {ending}."
    charts.headline(message)
    # The metrics give changes in percent; the tiles take fractions.
    charts.kpi_row([
        {"label": "Trips, Jan–Sep 2026", "value": this_year["trips"], "kind": "count",
         "delta": this_year["trips"] - last_year["trips"], "versus": "vs 2025"},
        {"label": "Trips, 2026 vs 2023", "value": since_2023 / 100, "kind": "percent"},
        {"label": f"Latest 3 months: {pace_label}", "value": pace["latest_avg_pct"] / 100,
         "kind": "percent", "delta": pace["difference_pct"], "delta_kind": "points",
         "versus": "vs 3 months before"},
        {"label": "September 2026, vs Sep 2025", "value": monthly["change_pct"].iloc[-1] / 100,
         "kind": "percent"},
    ])


def show_yearly(yearly: pd.DataFrame) -> None:
    """Question 1: January–September trips, one labeled point per year."""
    changes = yearly["change_pct"].dropna()
    *earlier, latest = [percent(change) for change in changes]
    story = "Trips fell every year" if (changes < 0).all() else "Trips changed each year"
    trips = charts.fmt(yearly["trips"].iloc[-1], "count")
    charts.headline(f"{story}: {', '.join(earlier)} and {latest}, to {trips} in 2026",
                    "Counted trips, January–September of each year.")
    fig = charts.trend_line(yearly, "year", "trips", kind="count", label="all")
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(rangemode="tozero")
    charts.show(fig)


def show_monthly(monthly: pd.DataFrame, pace: pd.Series) -> None:
    """Question 2: each month against the same month a year earlier."""
    story = (f"The decline is {pace['label']}" if pace["latest_avg_pct"] < 0
             else "Trips are no longer falling")
    charts.headline(f"{story}: {percent(pace['latest_avg_pct'])} lately "
                    f"against {percent(pace['prior_avg_pct'])} before",
                    "Change in counted trips from the same month a year earlier, January 2024 to "
                    "September 2026. Below 0% means fewer trips than a year earlier. Lately is "
                    "the average for July–September 2026; before is April–June 2026.")
    line = pd.DataFrame({
        "Month": pd.to_datetime(monthly[["year", "month"]].assign(day=1)),
        "Change": monthly["change_pct"] / 100,
    })
    charts.show(charts.trend_line(line, "Month", "Change", kind="percent", zero_line=True))
