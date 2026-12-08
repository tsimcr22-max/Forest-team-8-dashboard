"""The cover: the one number that sets the stakes, and the brief it answers."""

from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

BRIEF = Path(__file__).resolve().parents[2] / "briefs" / "stakeholder-email.md"
DATABASE = "streetfare"


@st.cache_data(ttl=600)
def load_yearly() -> pd.DataFrame:
    return metrics.yearly_trips(db.get_engine())


@st.cache_data(ttl=600)
def load_about() -> pd.DataFrame:
    return metrics.about(db.get_engine())


def show() -> None:
    """Draw the cover: the 2026-against-2023 change in trips, then Ellen's email."""
    about, yearly = load_about(), load_yearly()
    name = about["display_name"].iloc[0] if not about.empty else "Streetfare Cabs"
    eyebrow = f"{name} · database {DATABASE} · strategy review, December 9"
    if yearly.empty:
        charts.nothing_to_show(note="No trips found for January 2023 to September 2026.")
    else:
        first, last = yearly.iloc[0], yearly.iloc[-1]
        change = last["change_vs_2023_pct"]
        word = "fewer" if change < 0 else "more"
        charts.hero_number(
            eyebrow,
            charts.fmt(change / 100, "percent"),
            f"{word} trips in January–September {int(last['year'])} than in {int(first['year'])}.",
            f"{charts.fmt(first['trips'], 'count')} trips in {int(first['year'])} → "
            f"{charts.fmt(last['trips'], 'count')} in {int(last['year'])}. "
            "The four screens on the left show where, when, and why it matters.",
            loss=change < 0,
        )
    charts.brief_card("The question we were asked", BRIEF.read_text(encoding="utf-8"))
