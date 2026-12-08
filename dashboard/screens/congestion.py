"""Screen 4, Congestion fee: did lower Manhattan fall faster than elsewhere,
and how much of the business is at stake there."""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

# spec.md: every screen showing revenue carries this label, word for word.
MYLE_LABEL = "Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."


# Each loader is cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_verdict() -> pd.DataFrame:
    return metrics.fee_verdict(db.get_engine())


@st.cache_data(ttl=600)
def load_shares() -> pd.DataFrame:
    return metrics.lower_manhattan_share(db.get_engine())


def percent(change_pct: float) -> str:
    """A change in percent (-15.7), written the house way ("-15.7%")."""
    return charts.fmt(change_pct / 100, "percent")


def gap_story(gap_points: float, verdict: str) -> str:
    """How lower Manhattan moved against elsewhere, in words."""
    size = charts.fmt(abs(gap_points), "points")
    if verdict == "fell faster":
        return f"fell {size} faster than elsewhere"
    if verdict == "fell less":
        return f"fell {size} less than elsewhere"
    return "changed about the same as elsewhere"


def shares_by_year(shares: pd.DataFrame) -> pd.DataFrame | None:
    """The shares indexed by year, or None when either compared year is missing."""
    by_year = shares.set_index("year")
    if not all(year in by_year.index for year in metrics.SHARE_YEARS):
        return None
    return by_year


def show() -> None:
    """Draw the screen as design.md draws it (questions 9 and 10)."""
    st.title("Congestion fee")
    verdict = load_verdict()
    if verdict.empty:
        charts.nothing_to_show(note="No trips found for January 2023 to September 2026.")
        return
    shares = shares_by_year(load_shares())
    show_summary(verdict, shares)
    show_verdict(verdict)
    show_shares(shares)


def show_summary(verdict: pd.DataFrame, shares: pd.DataFrame | None) -> None:
    """The screen's main message and its number tiles."""
    latest = verdict.iloc[-1]
    year = int(latest["year"])
    story = gap_story(latest["gap_points"], latest["verdict"])
    message = f"In {year}, trips into lower Manhattan {story}"
    tiles = [
        {"label": f"Lower Manhattan, {year}", "value": latest["lower_manhattan_pct"] / 100,
         "kind": "percent", "delta": latest["gap_points"], "delta_kind": "points",
         "versus": "vs elsewhere"},
        {"label": f"Gap, {year}: {latest['verdict']}", "value": latest["gap_points"],
         "kind": "points", "signed": True},
    ]
    if shares is not None:
        before, after = metrics.SHARE_YEARS
        trips, revenue = shares["trips_share_pct"], shares["revenue_share_pct"]
        message += (f"; lower Manhattan is {percent(trips[after])} of trips "
                    f"but {percent(revenue[after])} of revenue")
        for label, share in (("Share of trips", trips), ("Share of revenue", revenue)):
            tiles.append({"label": f"{label}, {after}", "value": share[after] / 100,
                          "kind": "percent", "delta": share[after] - share[before],
                          "delta_kind": "points", "versus": f"vs {before}"})
    charts.headline(message + ".")
    charts.kpi_row(tiles)


def show_verdict(verdict: pd.DataFrame) -> None:
    """Question 9: each year's change, lower Manhattan against elsewhere."""
    latest = verdict.iloc[-1]
    charts.headline(
        f"Lower Manhattan {gap_story(latest['gap_points'], latest['verdict'])} "
        f"in {int(latest['year'])}",
        "Change in counted trips, January–September, against the year before, "
        "by where the trip ends. Gap is lower Manhattan's change minus elsewhere's, in "
        "percentage points. A gap beyond 2 points either way is a real difference.",
    )
    table = pd.DataFrame({
        "Year": verdict["year"].astype(int).astype(str),
        "Lower Manhattan": verdict["lower_manhattan_pct"].map(percent),
        "Elsewhere": verdict["elsewhere_pct"].map(percent),
        "Gap": verdict["gap_points"].map("{:+.1f}".format),  # points, so no % sign
        "Verdict": verdict["verdict"].str.capitalize(),
    })
    st.dataframe(table, hide_index=True)
    st.caption(f"Note: this compares the two groups. {metrics.FEE_NOTE}")


def show_shares(shares: pd.DataFrame | None) -> None:
    """Question 10: how much of the business ends in lower Manhattan."""
    before, after = metrics.SHARE_YEARS
    if shares is None:
        charts.nothing_to_show(note=f"No data for lower Manhattan's share in both {before} "
                                    f"and {after}, so the shares cannot be compared.")
        return
    revenue = shares.loc[after, "revenue_share_pct"]
    charts.headline(f"{percent(revenue)} of revenue is at stake in lower Manhattan",
                    "Share of trips and revenue ending in lower Manhattan, "
                    "January–September; part of revenue estimated. " + MYLE_LABEL)
    bars = pd.DataFrame([
        {"Share": f"{what} {year}", "Value": shares.loc[year, column] / 100}
        for what, column in (("Trips", "trips_share_pct"), ("Revenue", "revenue_share_pct"))
        for year in (before, after)
    ])
    charts.show(charts.ranked_bar(bars, "Share", "Value", kind="percent",
                                  highlight=f"Revenue {after}"))
