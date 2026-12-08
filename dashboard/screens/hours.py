"""Screen 3, Hours and days: the busiest hours and weekdays, and the hours
not worth the effort (questions 6, 7 and 8)."""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

PERIOD = "Jan–Sep 2026"
# The spec asks every screen showing revenue to say part of it is estimated.
MYLE_NOTE = ("Part of revenue is estimated. Includes Myle revenue estimate from 2025 onward; "
             "earlier years exclude Myle.")


# Each loader is cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_by_hour() -> pd.DataFrame:
    return metrics.trips_per_day_by_hour(db.get_engine())


@st.cache_data(ttl=600)
def load_by_weekday() -> pd.DataFrame:
    return metrics.trips_per_day_by_weekday(db.get_engine())


@st.cache_data(ttl=600)
def load_revenue_per_mile() -> pd.DataFrame:
    return metrics.hour_revenue_per_mile(db.get_engine())


def hour_label(hour: int) -> str:
    """An hour written the house way: 0 is "12 a.m.", 17 is "5 p.m."."""
    hour = int(hour)  # a row taken from a table can carry the hour as 17.0
    return f"{hour % 12 or 12} {'a.m.' if hour < 12 else 'p.m.'}"


def hour_list(flagged: pd.DataFrame) -> str:
    """The flagged hours as words: "5 a.m. and 6 a.m.", or "4 a.m., 5 a.m. and 6 a.m."."""
    words = [hour_label(h) for h in flagged["hour"]]
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 2 else words)


def show() -> None:
    """Draw the screen as design.md draws it: four number tiles, trips a day
    by hour (line, 5 p.m. labeled), trips a day by weekday (ranked bars), and
    a table of the hours flagged not worth the effort."""
    st.title("Hours and days")
    by_hour, by_weekday, revenue = load_by_hour(), load_by_weekday(), load_revenue_per_mile()
    if by_hour.empty or by_weekday.empty or revenue.empty:
        charts.nothing_to_show(note="No trips found for January to September 2026.")
        return
    # Each answer is found once here, so the tiles and the charts never disagree.
    peak = by_hour.loc[by_hour["trips_per_day"].idxmax()]
    busiest = by_weekday.loc[by_weekday["trips_per_day"].idxmax()]
    quietest = by_weekday.loc[by_weekday["trips_per_day"].idxmin()]
    flagged = revenue[revenue["not_worth_the_effort"]]
    company = revenue["company_revenue_per_mile"].iloc[0]
    show_summary(peak, busiest, quietest, flagged, company)
    show_hours(by_hour, peak)
    show_weekdays(by_weekday, busiest, quietest)
    show_flagged(flagged, company)


def show_summary(peak: pd.Series, busiest: pd.Series, quietest: pd.Series,
                 flagged: pd.DataFrame, company: float) -> None:
    """The screen's main message and its four number tiles."""
    ending = f"{hour_list(flagged)} earn too little" if len(flagged) else "no hour earns too little"
    charts.headline(f"The {hour_label(peak['hour'])} hour and {busiest['weekday']}s are "
                    f"busiest; {ending}.")
    charts.kpi_row([
        {"label": f"Busiest hour: {hour_label(peak['hour'])}", "value": peak["trips_per_day"],
         "kind": "rate", "unit": "trips/day"},
        {"label": f"Busiest day: {busiest['weekday']}", "value": busiest["trips_per_day"],
         "kind": "rate", "unit": "trips/day",
         "delta": busiest["trips_per_day"] - quietest["trips_per_day"],
         "versus": f"vs {quietest['weekday']} {charts.fmt(quietest['trips_per_day'], 'rate')}"},
        {"label": "Hours earning 15%+ below company revenue/mile",
         # A no-break space keeps each hour ("6 a.m.") on one line.
         "value": hour_list(flagged).replace(" a.m.", "\u00a0a.m.").replace(" p.m.", "\u00a0p.m.")
         if len(flagged) else "None", "kind": "text"},
        {"label": "Company revenue/mile", "value": company, "kind": "money"},
    ])


def show_hours(by_hour: pd.DataFrame, peak: pd.Series) -> None:
    """Question 6: trips a day by pickup hour, the peak written on the line."""
    charts.headline(f"Trips peak at {hour_label(peak['hour'])}, "
                    f"{charts.fmt(peak['trips_per_day'], 'rate')} a day",
                    f"Average counted trips per day by pickup hour, {PERIOD}.")
    fig = charts.trend_line(by_hour, "hour", "trips_per_day", kind="rate", label="peak")
    # The line runs on hour numbers 0-23; hover and axis say them as clock hours.
    labels = [hour_label(h) for h in by_hour["hour"]]
    fig.update_traces(customdata=labels,
                      hovertemplate="%{customdata}: %{y:,.1f} trips a day<extra></extra>")
    # Every fourth hour from 1 a.m., so 5 p.m. (the peak) and 5 a.m. are named.
    ticks = list(range(1, 24, 4))
    fig.update_xaxes(tickvals=ticks, ticktext=[hour_label(h) for h in ticks])
    fig.update_yaxes(rangemode="tozero")
    charts.show(fig)


def show_weekdays(by_weekday: pd.DataFrame, busiest: pd.Series, quietest: pd.Series) -> None:
    """Question 7: trips a day by weekday, ranked, the busiest in the accent."""
    charts.headline(f"{busiest['weekday']} is busiest at "
                    f"{charts.fmt(busiest['trips_per_day'], 'rate')} trips a day; "
                    f"{quietest['weekday']} quietest",
                    f"Average counted trips per day by weekday, {PERIOD}.")
    charts.show(charts.ranked_bar(by_weekday, "weekday", "trips_per_day", kind="rate"))


def show_flagged(flagged: pd.DataFrame, company: float) -> None:
    """Question 8: only the hours 15% or more below the company's revenue per mile."""
    story = f"Only {hour_list(flagged)} earn" if len(flagged) else "No hour earns"
    charts.headline(f"{story} 15%+ below the company's {charts.fmt(company, 'money')} a mile",
                    f"Revenue per mile by pickup hour, distance records, {PERIOD}. {MYLE_NOTE}")
    if flagged.empty:
        charts.nothing_to_show(note="No hours are flagged as not worth the effort.")
        return
    # Rounded to the cents and tenths shown, so the table says what it shows.
    table = pd.DataFrame({
        "Hour": [hour_label(h) for h in flagged["hour"]],
        "Revenue per mile": flagged["revenue_per_mile"].round(2).to_numpy(),
        "Below company": ((1 - flagged["revenue_per_mile"] / company) * 100).round(1).to_numpy(),
    })
    st.dataframe(table, hide_index=True, column_config={
        "Revenue per mile": st.column_config.NumberColumn(format="$%.2f"),
        "Below company": st.column_config.NumberColumn(format="%.1f%%"),
    })
