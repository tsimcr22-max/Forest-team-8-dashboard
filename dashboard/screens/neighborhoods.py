"""Screen 2, Neighborhoods: where trips were lost, where revenue held up, and
which neighborhoods are not worth the effort."""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

# spec.md asks for this label, word for word, wherever revenue is shown.
MYLE_LABEL = "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."


# Each loader is cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_losses(borough: str | None) -> pd.DataFrame:
    return metrics.neighborhood_losses(db.get_engine(), borough=borough)


@st.cache_data(ttl=600)
def load_held_up(borough: str | None) -> pd.DataFrame:
    return metrics.neighborhood_revenue_held_up(db.get_engine(), borough=borough)


@st.cache_data(ttl=600)
def load_per_mile(borough: str | None) -> pd.DataFrame:
    return metrics.neighborhood_revenue_per_mile(db.get_engine(), borough=borough)


@st.cache_data(ttl=600)
def load_company() -> float:
    return metrics.company_revenue_per_mile(db.get_engine())


def show() -> None:
    """Draw the screen as design.md draws it (questions 3 to 5), for the borough
    chosen on the map."""
    st.title("Neighborhoods")
    choice = charts.borough_filter()
    borough = None if choice == "All boroughs" else choice
    place = in_borough(borough)
    losses, held_up, per_mile = load_losses(borough), load_held_up(borough), load_per_mile(borough)
    # A quiet borough's list can run on to neighborhoods that lost no trips.
    losses = losses[losses["trips_lost"] < 0]
    if losses.empty:
        charts.nothing_to_show(note=f"No neighborhoods{place} lost trips.")
        return
    company = load_company()  # the whole company's, whatever the borough
    is_flagged = per_mile["not_worth_the_effort"].astype(bool)  # also when the list is empty
    flagged = per_mile[is_flagged].sort_values("revenue_per_mile")
    show_summary(losses, held_up, len(flagged), company, place)
    show_losses(losses, place)
    if held_up.empty:
        show_too_few_trips(place)
        return
    show_held_up(held_up, place)
    show_flagged(flagged, company, place)


def in_borough(borough: str | None) -> str:
    """The borough as a sentence says it, such as " in Queens"; nothing for all."""
    if borough is None:
        return ""
    return {"Bronx": " in the Bronx", "Staten Island": " on Staten Island"}.get(
        borough, f" in {borough}")


def neighborhoods_earn(count: int, place: str = "") -> str:
    """The start of a headline: "1 neighborhood earns" or "6 neighborhoods earn"."""
    if count == 1:
        return f"1 neighborhood{place} earns"
    return f"{count} neighborhoods{place} earn"


def most_trips_lost(losses: pd.DataFrame) -> list[str]:
    """The neighborhood that lost the most trips, or every one that ties for it."""
    return list(losses.loc[losses["trips_lost"] == losses["trips_lost"].min(), "neighborhood"])


def show_summary(losses: pd.DataFrame, held_up: pd.DataFrame, flagged: int, company: float,
                 place: str) -> None:
    """The screen's main message and its number tiles."""
    losers = most_trips_lost(losses)
    who = losers[0] if len(losers) == 1 else f"each of {len(losers)} tied"
    tiles = [{"label": f"Trips vs 2023: {who}",
              "value": losses["trips_lost"].min(), "kind": "count"}]
    if held_up.empty:
        effort = "none had enough trips to judge its revenue"
        tiles.append({"label": "Neighborhoods with 1,000+ trips", "value": 0, "kind": "count"})
    else:
        best = held_up.iloc[0]
        tiles += [
            {"label": f"Revenue vs 2023: {best['neighborhood']}",
             "value": best["change_pct"] / 100, "kind": "percent", "signed": True},
            {"label": "Neighborhoods not worth the effort", "value": flagged, "kind": "count"},
        ]
        earn = neighborhoods_earn(flagged) if flagged else "none earn"
        effort = f"{earn} too little per mile to be worth the effort"
    tiles.append({"label": "Company revenue per mile", "value": company, "kind": "money"})
    charts.headline(f"{' and '.join(losers)} lost the most trips{place}; {effort}.")
    charts.kpi_row(tiles)


def show_losses(losses: pd.DataFrame, place: str) -> None:
    """Question 3: trips lost and revenue lost, for the same (up to 10) neighborhoods."""
    # The metrics give losses as negatives; the bars show their size.
    bars = pd.DataFrame({
        "Neighborhood": losses["neighborhood"],
        "Trips lost": -losses["trips_lost"],
        "Revenue lost": -losses["revenue_lost"],
    })
    losers, worst = most_trips_lost(losses), bars.iloc[0]
    lost = f"lost {charts.fmt(worst['Trips lost'], 'count')} trips"
    if len(losers) == 1:
        takeaway = f"{losers[0]} {lost} and {charts.fmt(worst['Revenue lost'], 'money')}"
    else:  # tied on trips, but not on revenue
        takeaway = f"{' and '.join(losers)} each {lost}"
    gained = " A negative revenue figure is a gain." if (bars["Revenue lost"] < 0).any() else ""
    charts.headline(
        takeaway,
        f"The {len(bars)} pickup neighborhoods{place} that lost the most trips, "
        f"January–September 2026 against 2023.{gained} {MYLE_LABEL}")
    # Both charts keep the trips-lost order, so each neighborhood sits on the same row.
    # The stable sort keeps tied neighborhoods in a fixed order; do not drop it.
    rows = list(bars.sort_values("Trips lost", ascending=False, kind="stable")["Neighborhood"])
    for column, value, kind in zip(st.columns(2), ["Trips lost", "Revenue lost"],
                                   ["count", "money"]):
        with column:
            st.caption(value)
            charts.show(charts.ranked_bar(bars, "Neighborhood", value, kind=kind,
                                          highlight=losers, order=rows))


def show_held_up(held_up: pd.DataFrame, place: str) -> None:
    """Question 4: the (up to 10) neighborhoods whose revenue held up best."""
    bars = pd.DataFrame({
        "Neighborhood": held_up["neighborhood"],
        "Revenue change": held_up["change_pct"] / 100,
    })
    charts.headline(
        held_up_headline(held_up, place),
        f"The {len(bars)} pickup neighborhoods{place} with the best revenue change, "
        "January–September 2026 against 2023, among those with at least 1,000 trips in "
        f"January–September 2023. {MYLE_LABEL}")
    charts.show(charts.ranked_bar(bars, "Neighborhood", "Revenue change", kind="percent"))


def held_up_headline(held_up: pd.DataFrame, place: str = "") -> str:
    """Question 4's headline, saying how many of the listed neighborhoods grew
    revenue (AC-16), so "held up best" is not read as growth.

    `held_up` is the list as metrics.neighborhood_revenue_held_up gives it, best
    first. When some grew, it keeps the opening "<best> held up best: revenue
    +34.5%", says how many of the list grew ("1 of 10"), and names the next best
    with its change. When none grew, it says none of the list grew{place} and
    names the one that fell least with its change.
    """
    change = held_up["change_pct"] / 100
    names = list(held_up["neighborhood"])
    grew = int((change > 0).sum())

    def signed(value: float) -> str:
        return ("+" if value > 0 else "") + charts.fmt(value, "percent")

    listed = f"{len(names)} neighborhoods{place}"
    best = signed(change.iloc[0])
    if grew == 0:
        return f"None of the {listed} grew revenue; {names[0]} fell least: {best}"
    only = "only " if grew == 1 else ""
    text = f"{names[0]} held up best: revenue {best}; {only}{grew} of {listed} grew revenue"
    # The list is best first, so the growers lead it and the next best sits right after them.
    if grew < len(names):
        text += f", and the next best, {names[grew]}, changed {signed(change.iloc[grew])}"
    return text


def show_too_few_trips(place: str) -> None:
    """Questions 4 and 5, in a borough where no neighborhood has enough trips."""
    charts.headline(f"No neighborhood{place} had enough trips to judge its revenue")
    charts.nothing_to_show(
        note="Revenue change and revenue per mile are shown only for neighborhoods with at least "
             f"1,000 trips in January–September 2023. None{place} had that many.")


def show_flagged(flagged: pd.DataFrame, company: float, place: str) -> None:
    """Question 5: neighborhoods 15% or more below the company's revenue per mile."""
    company_text = f"15% or more below the company's {charts.fmt(company, 'money')} a mile"
    note = (f"Revenue per mile by pickup neighborhood{place}, January–September 2026, among "
            f"those with at least 1,000 trips in January–September 2023. {MYLE_LABEL}")
    if flagged.empty:
        charts.headline(f"No neighborhood{place} earns {company_text}", note)
        charts.nothing_to_show(note=f"No neighborhoods{place} are flagged as not worth the effort.")
        return
    charts.headline(f"{neighborhoods_earn(len(flagged), place)} {company_text}", note)
    below = flagged["revenue_per_mile"] / company - 1
    st.dataframe(pd.DataFrame({
        "Neighborhood": flagged["neighborhood"],
        "Borough": flagged["borough"],
        "Revenue per mile": flagged["revenue_per_mile"].map(lambda v: charts.fmt(v, "money")),
        "Below company": below.map(lambda v: charts.fmt(v, "percent")),
    }), hide_index=True)
