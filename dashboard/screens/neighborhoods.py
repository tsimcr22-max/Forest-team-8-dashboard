"""Screen 2, Neighborhoods: where trips were lost, where revenue held up, and
which neighborhoods are not worth the effort."""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

# spec.md asks for this label, word for word, wherever revenue is shown.
MYLE_LABEL = "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."


# Each loader is cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_losses() -> pd.DataFrame:
    return metrics.neighborhood_losses(db.get_engine())


@st.cache_data(ttl=600)
def load_held_up() -> pd.DataFrame:
    return metrics.neighborhood_revenue_held_up(db.get_engine())


@st.cache_data(ttl=600)
def load_per_mile() -> pd.DataFrame:
    return metrics.neighborhood_revenue_per_mile(db.get_engine())


def show() -> None:
    """Draw the screen as design.md draws it (questions 3 to 5), for all boroughs."""
    st.title("Neighborhoods")
    losses, held_up, per_mile = load_losses(), load_held_up(), load_per_mile()
    if losses.empty or held_up.empty or per_mile.empty:
        charts.nothing_to_show(note="No neighborhoods to show.")
        return
    company = per_mile["company_revenue_per_mile"].iloc[0]
    flagged = per_mile[per_mile["not_worth_the_effort"]].sort_values("revenue_per_mile")
    show_summary(losses.iloc[0], held_up.iloc[0], len(flagged), company)
    show_losses(losses)
    show_held_up(held_up)
    show_flagged(flagged, company)


def neighborhoods_earn(count: int) -> str:
    """The start of a headline: "1 neighborhood earns" or "6 neighborhoods earn"."""
    return f"{count} neighborhood earns" if count == 1 else f"{count} neighborhoods earn"


def show_summary(loser: pd.Series, best: pd.Series, flagged: int, company: float) -> None:
    """The screen's main message and its four number tiles."""
    if flagged:
        effort = f"{neighborhoods_earn(flagged)} too little per mile to be worth the effort"
    else:
        effort = "none earn too little per mile to be worth the effort"
    charts.headline(f"{loser['neighborhood']} lost the most trips; {effort}.")
    charts.kpi_row([
        {"label": f"Trips vs 2023: {loser['neighborhood']}",
         "value": loser["trips_lost"], "kind": "count"},
        {"label": f"Revenue vs 2023: {best['neighborhood']}",
         "value": best["change_pct"] / 100, "kind": "percent", "signed": True},
        {"label": "Neighborhoods not worth the effort", "value": flagged, "kind": "count"},
        {"label": "Company revenue per mile", "value": company, "kind": "money"},
    ])


def show_losses(losses: pd.DataFrame) -> None:
    """Question 3: trips lost and revenue lost, for the same 10 neighborhoods."""
    # The metrics give losses as negatives; the bars show their size.
    bars = pd.DataFrame({
        "Neighborhood": losses["neighborhood"],
        "Trips lost": -losses["trips_lost"],
        "Revenue lost": -losses["revenue_lost"],
    })
    loser = bars.iloc[0]
    charts.headline(
        f"{loser['Neighborhood']} lost {charts.fmt(loser['Trips lost'], 'count')} trips "
        f"and {charts.fmt(loser['Revenue lost'], 'money')}",
        "The 10 pickup neighborhoods that lost the most trips, January–September 2026 "
        f"against 2023. {MYLE_LABEL}")
    for column, value, kind in zip(st.columns(2), ["Trips lost", "Revenue lost"],
                                   ["count", "money"]):
        with column:
            st.caption(value)
            charts.show(charts.ranked_bar(bars, "Neighborhood", value, kind=kind,
                                          highlight=loser["Neighborhood"]))


def show_held_up(held_up: pd.DataFrame) -> None:
    """Question 4: the 10 neighborhoods whose revenue held up best."""
    bars = pd.DataFrame({
        "Neighborhood": held_up["neighborhood"],
        "Revenue change": held_up["change_pct"] / 100,
    })
    best = bars.iloc[0]
    plus = "+" if best["Revenue change"] > 0 else ""
    charts.headline(
        f"{best['Neighborhood']} held up best: revenue "
        f"{plus}{charts.fmt(best['Revenue change'], 'percent')}",
        "The 10 pickup neighborhoods with the best revenue change, January–September 2026 "
        "against 2023, among those with at least 1,000 trips in January–September 2023. "
        f"{MYLE_LABEL}")
    charts.show(charts.ranked_bar(bars, "Neighborhood", "Revenue change", kind="percent"))


def show_flagged(flagged: pd.DataFrame, company: float) -> None:
    """Question 5: neighborhoods 15% or more below the company's revenue per mile."""
    company_text = f"15% or more below the company's {charts.fmt(company, 'money')} a mile"
    note = ("Revenue per mile by pickup neighborhood, January–September 2026, among those with "
            f"at least 1,000 trips in January–September 2023. {MYLE_LABEL}")
    if flagged.empty:
        charts.headline(f"No neighborhood earns {company_text}", note)
        charts.nothing_to_show(note="No neighborhoods are flagged as not worth the effort.")
        return
    charts.headline(f"{neighborhoods_earn(len(flagged))} {company_text}", note)
    below = flagged["revenue_per_mile"] / company - 1
    st.dataframe(pd.DataFrame({
        "Neighborhood": flagged["neighborhood"],
        "Borough": flagged["borough"],
        "Revenue per mile": flagged["revenue_per_mile"].map(lambda v: charts.fmt(v, "money")),
        "Below company": below.map(lambda v: charts.fmt(v, "percent")),
    }), hide_index=True)
