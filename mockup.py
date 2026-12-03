"""Mockup of the four screens drawn in design.md. Run it with:  streamlit run mockup.py

Every number here is made up (shaped to match spec.md's acceptance figures)
and typed in as a fixed value. The mockup never connects to the database.
"""

import pandas as pd
import streamlit as st

from dashboard import charts

st.set_page_config(page_title="Streetfare Cabs: mockup", layout="wide")

COMPANY_RPM = 6.12            # company revenue per mile, Jan–Sep 2026
FLAG_LINE = 0.85 * COMPANY_RPM
ESTIMATED = "Part of revenue is estimated (Myle Technologies)."


def hour_name(h: int) -> str:
    return f"{h % 12 or 12} {'a.m.' if h < 12 else 'p.m.'}"


# ---------- made-up data ----------

YEARS = pd.DataFrame({"Year": [2023, 2024, 2025, 2026],
                      "Trips": [590_169, 495_706, 444_532, 381_870]})

MONTHLY = pd.DataFrame({
    "Month": pd.date_range("2024-01-01", "2026-09-01", freq="MS"),
    "Change": [v / 100 for v in [
        -17.5, -16.8, -16.2, -15.9, -16.4, -15.1, -15.8, -16.3, -15.5, -16.0, -15.2, -14.8,
        -12.1, -11.4, -10.8, -10.2, -9.9, -10.5, -9.6, -9.8, -10.1, -10.6, -11.2, -12.0,
        -13.2, -13.8, -14.4, -15.2, -14.6, -14.9, -14.0, -12.5, -4.7]],
})

# name, borough, trips lost, revenue lost, revenue change, revenue per mile
HOODS = pd.DataFrame([
    ("East Harlem South", "Manhattan", 27_035, 396_384, -0.312, 5.95),
    ("East Harlem North", "Manhattan", 21_480, 301_220, -0.287, 5.10),
    ("Upper East Side North", "Manhattan", 18_900, 352_100, -0.231, 6.40),
    ("Upper West Side South", "Manhattan", 16_250, 298_400, -0.268, 6.55),
    ("Lenox Hill East", "Manhattan", 13_300, 240_500, -0.258, 6.70),
    ("Central Harlem", "Manhattan", 12_400, 160_200, -0.244, 4.98),
    ("Washington Heights South", "Manhattan", 11_200, 140_900, -0.295, 4.65),
    ("Morningside Heights", "Manhattan", 10_100, 150_300, -0.252, 5.45),
    ("Yorkville East", "Manhattan", 9_900, 170_200, -0.249, 6.30),
    ("Washington Heights North", "Manhattan", 9_800, 121_300, -0.301, 4.27),
    ("Hamilton Heights", "Manhattan", 7_600, 98_000, -0.276, 4.81),
    ("Inwood", "Manhattan", 5_100, 62_000, -0.318, 5.15),
    ("Forest Hills", "Queens", 12_867, 210_400, -0.248, 6.05),
    ("Astoria", "Queens", 10_900, 185_000, -0.255, 5.85),
    ("Jamaica", "Queens", 8_400, 160_900, -0.050, 6.80),
    ("Elmhurst", "Queens", 7_200, 118_000, -0.270, 5.60),
    ("Jackson Heights", "Queens", 6_900, 110_500, -0.262, 5.70),
    ("Long Island City/Hunters Point", "Queens", 5_600, 120_300, -0.235, 6.90),
    ("Flushing", "Queens", 4_800, 95_000, -0.240, 6.20),
    ("Park Slope", "Brooklyn", 4_200, 30_000, 0.058, 6.10),
    ("Crown Heights North", "Brooklyn", 3_800, 25_000, 0.022, 5.90),
    ("Williamsburg (North Side)", "Brooklyn", 3_600, 15_000, 0.095, 6.25),
    ("Fort Greene", "Brooklyn", 2_900, 22_000, 0.041, 6.15),
    ("Mott Haven/Port Morris", "Bronx", 3_100, 20_500, 0.122, 5.60),
    ("Highbridge", "Bronx", 1_900, 5_000, 0.064, 5.35),
    ("Fordham South", "Bronx", 1_500, -8_000, 0.081, 5.30),
    ("West Concourse", "Bronx", 1_200, -42_000, 0.345, 5.40),
], columns=["Neighborhood", "Borough", "Trips lost", "Revenue lost",
            "Revenue change", "Revenue per mile"])

HOURLY = pd.DataFrame({
    "Hour": range(24),
    "Trips a day": [45, 30, 20, 14, 12, 15, 30, 52, 66, 68, 66, 67,
                    70, 72, 78, 86, 95, 108.7, 105, 92, 80, 74, 68, 58],
    "Revenue per mile": [6.40, 6.55, 6.70, 6.30, 5.60, 4.95, 5.12, 5.45, 5.80, 6.00, 6.10, 6.15,
                         6.20, 6.25, 6.30, 6.35, 6.45, 6.50, 6.40, 6.30, 6.20, 6.25, 6.30, 6.35],
})

WEEKDAYS = pd.DataFrame({
    "Weekday": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "Trips a day": [1_330.2, 1_452.8, 1_540.1, 1_600.6, 1_588.4, 1_391.5, 1_111.3],
})

FEE = pd.DataFrame({"Year": [2024, 2025, 2026],
                    "Lower Manhattan": [-0.157, -0.101, -0.1908],
                    "Elsewhere": [-0.160, -0.103, -0.1364]})
FEE["Gap"] = (FEE["Lower Manhattan"] - FEE["Elsewhere"]) * 100
FEE["Verdict"] = FEE["Gap"].map(
    lambda g: "Fell faster" if g < -2 else "Fell less" if g > 2 else "About the same")

SHARES = pd.DataFrame({"Measure": ["Revenue, 2024", "Revenue, 2026", "Trips, 2024", "Trips, 2026"],
                       "Share": [0.148, 0.142, 0.090, 0.085]})


# ---------- screens ----------

def ridership_trend():
    st.warning("Mockup: made-up numbers")
    st.title("Ridership trend")
    charts.headline("Trips fell 35.3% from 2023 to 2026, but the drop is not speeding up.")
    charts.kpi_row([
        {"label": "Trips, Jan–Sep 2026", "value": 381_870, "kind": "count",
         "delta": 381_870 - 444_532, "versus": "vs 2025"},
        {"label": "Trips, 2026 vs 2023", "value": -0.353, "kind": "percent"},
        {"label": "Latest 3 months: not speeding up", "value": -0.104, "kind": "percent",
         "delta": 4.5, "delta_kind": "points", "versus": "vs 3 months before"},
        {"label": "September 2026, vs Sep 2025", "value": -0.047, "kind": "percent"},
    ])

    charts.headline("Trips fell every year: -16.0%, -10.3% and -14.1%, to 381,870 in 2026",
                    "Counted trips, January–September of each year.")
    fig = charts.trend_line(YEARS, "Year", "Trips", kind="count", label="all")
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(rangemode="tozero")
    charts.show(fig)

    charts.headline("The decline is not speeding up: -10.4% lately against -14.9% before",
                    "Change in counted trips from the same month a year earlier, "
                    "January 2024 to September 2026.")
    charts.show(charts.trend_line(MONTHLY, "Month", "Change", kind="percent"))


def neighborhoods():
    st.warning("Mockup: made-up numbers")
    st.title("Neighborhoods")
    borough = charts.borough_filter()
    data = HOODS if borough == "All boroughs" else HOODS[HOODS["Borough"] == borough]
    place = "" if borough == "All boroughs" else f" in {borough}"
    if data.empty:
        charts.nothing_to_show(note=f"No neighborhoods to show{place}.")
        return
    loser = data.nlargest(1, "Trips lost").iloc[0]
    best = data.nlargest(1, "Revenue change").iloc[0]
    flagged = data[data["Revenue per mile"] <= FLAG_LINE].sort_values("Revenue per mile")

    charts.headline(
        f"{loser['Neighborhood']} lost the most trips{place}; "
        + (f"{len(flagged)} neighborhoods earn too little per mile to be worth the effort."
           if len(flagged) else "none earn too little per mile to be worth the effort."))
    charts.kpi_row([
        {"label": f"Most trips lost: {loser['Neighborhood']}",
         "value": -loser["Trips lost"], "kind": "count"},
        {"label": f"Best held up: {best['Neighborhood']}",
         "value": best["Revenue change"], "kind": "percent", "signed": True},
        {"label": "Neighborhoods not worth the effort", "value": len(flagged), "kind": "count"},
        {"label": "Company revenue per mile", "value": COMPANY_RPM, "kind": "money"},
    ])

    charts.headline(
        f"{loser['Neighborhood']} lost {charts.fmt(loser['Trips lost'], 'count')} trips "
        f"and {charts.fmt(loser['Revenue lost'], 'money')}",
        f"Top 10 pickup neighborhoods{place} by trips lost, January–September 2026 "
        f"against 2023. {ESTIMATED}")
    top10 = data.nlargest(10, "Trips lost")
    left, right = st.columns(2)
    with left:
        st.caption("Trips lost")
        charts.show(charts.ranked_bar(top10, "Neighborhood", "Trips lost", kind="count"))
    with right:
        st.caption("Revenue lost")
        charts.show(charts.ranked_bar(top10, "Neighborhood", "Revenue lost", kind="money",
                                      highlight=loser["Neighborhood"]))

    charts.headline(
        f"{best['Neighborhood']} held up best: revenue "
        f"{'+' if best['Revenue change'] >= 0 else ''}{charts.fmt(best['Revenue change'], 'percent')}",
        f"Top 10 pickup neighborhoods{place} by revenue change, January–September 2026 against "
        f"2023; neighborhoods with at least 1,000 trips in 2023. {ESTIMATED}")
    charts.show(charts.ranked_bar(data, "Neighborhood", "Revenue change", kind="percent"))

    if len(flagged):
        charts.headline(
            f"{len(flagged)} neighborhoods earn 15% or more below the company's "
            f"{charts.fmt(COMPANY_RPM, 'money')} a mile",
            f"Revenue per mile, January–September 2026; neighborhoods{place} with at least "
            f"1,000 trips in 2023. {ESTIMATED}")
        table = pd.DataFrame({
            "Neighborhood": flagged["Neighborhood"],
            "Borough": flagged["Borough"],
            "Revenue per mile": flagged["Revenue per mile"].map(lambda v: charts.fmt(v, "money")),
            "Below company": (flagged["Revenue per mile"] / COMPANY_RPM - 1).map(
                lambda v: charts.fmt(v, "percent")),
        })
        st.dataframe(table, hide_index=True)
    else:
        charts.headline(
            f"No neighborhood{place} earns 15% or more below the company's "
            f"{charts.fmt(COMPANY_RPM, 'money')} a mile",
            f"Revenue per mile, January–September 2026. {ESTIMATED}")
        charts.nothing_to_show(
            note=f"No neighborhoods{place} are flagged as not worth the effort.")


def hours_and_days():
    st.warning("Mockup: made-up numbers")
    flagged = HOURLY[HOURLY["Revenue per mile"] <= FLAG_LINE]
    st.title("Hours and days")
    charts.headline("The 5 p.m. hour and Thursdays are busiest; 5 a.m. and 6 a.m. earn too little.")
    charts.kpi_row([
        {"label": "Busiest hour: 5 p.m., trips a day", "value": 108.7, "kind": "rate"},
        {"label": "Busiest day: Thursday, trips a day", "value": 1_600.6, "kind": "rate",
         "delta": 1_600.6 - 1_111.3, "versus": "vs Sunday"},
        {"label": "Hours not worth the effort", "value": len(flagged), "kind": "count"},
        {"label": "Company revenue per mile", "value": COMPANY_RPM, "kind": "money"},
    ])

    charts.headline("Trips peak at 5 p.m., 108.7 a day",
                    "Average counted trips per day by pickup hour, "
                    "January–September 2026.")
    fig = charts.trend_line(HOURLY, "Hour", "Trips a day", kind="rate", label="peak")
    ticks = list(range(0, 24, 3))
    fig.update_xaxes(tickvals=ticks, ticktext=[hour_name(h) for h in ticks])
    fig.update_traces(text=[hour_name(h) for h in HOURLY["Hour"]],
                      hovertemplate="%{text}: %{y:,.1f}<extra></extra>")
    charts.show(fig)

    charts.headline("Thursday is busiest at 1,600.6 trips a day; Sunday is quietest at 1,111.3",
                    "Average counted trips per day by weekday, January–September 2026.")
    charts.show(charts.ranked_bar(WEEKDAYS, "Weekday", "Trips a day", kind="rate"))

    charts.headline(
        f"Only 5 a.m. and 6 a.m. earn 15% or more below the company's "
        f"{charts.fmt(COMPANY_RPM, 'money')} a mile",
        f"Revenue per mile by pickup hour, January–September 2026. {ESTIMATED}")
    st.dataframe(pd.DataFrame({
        "Hour": flagged["Hour"].map(hour_name),
        "Revenue per mile": flagged["Revenue per mile"].map(lambda v: charts.fmt(v, "money")),
        "Below company": (flagged["Revenue per mile"] / COMPANY_RPM - 1).map(
            lambda v: charts.fmt(v, "percent")),
    }), hide_index=True)


def congestion_fee():
    st.warning("Mockup: made-up numbers")
    st.title("Congestion fee")
    charts.headline("In 2026, trips into lower Manhattan fell 5.4 points faster than elsewhere; "
                    "lower Manhattan is 8.5% of trips but 14.2% of revenue.")
    charts.kpi_row([
        {"label": "Lower Manhattan trips, 2026 vs 2025", "value": -0.1908, "kind": "percent",
         "delta": -5.4, "delta_kind": "points", "versus": "vs elsewhere"},
        {"label": "Gap 2026: fell faster", "value": -5.4, "kind": "points"},
        {"label": "Share of trips, 2026", "value": 0.085, "kind": "percent",
         "delta": -0.5, "delta_kind": "points", "versus": "vs 2024"},
        {"label": "Share of revenue, 2026", "value": 0.142, "kind": "percent",
         "delta": -0.6, "delta_kind": "points", "versus": "vs 2024"},
    ])

    charts.headline("Lower Manhattan fell 5.4 points faster than elsewhere in 2026",
                    "Change in counted trips, January–September, against the year before, "
                    "by where the trip ends.")
    st.dataframe(pd.DataFrame({
        "Year": FEE["Year"].astype(str),
        "Lower Manhattan": FEE["Lower Manhattan"].map(lambda v: charts.fmt(v, "percent")),
        "Elsewhere": FEE["Elsewhere"].map(lambda v: charts.fmt(v, "percent")),
        "Gap (points)": FEE["Gap"].map(lambda g: f"{g:+.1f}"),
        "Verdict": FEE["Verdict"],
    }), hide_index=True)
    st.caption("This compares the two groups. It does not prove the fee caused the change.")

    charts.headline("14.2% of revenue is at stake in lower Manhattan",
                    f"Share of counted trips and of revenue ending in lower Manhattan, "
                    f"January–September. {ESTIMATED}")
    charts.show(charts.ranked_bar(SHARES, "Measure", "Share", kind="percent",
                                  highlight="Revenue, 2026"))


SCREENS = {
    "Ridership trend": ridership_trend,
    "Neighborhoods": neighborhoods,
    "Hours and days": hours_and_days,
    "Congestion fee": congestion_fee,
}

charts.screen_selector_style()
choice = st.sidebar.radio("Screen", list(SCREENS))
SCREENS[choice]()
