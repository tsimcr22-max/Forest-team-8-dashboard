"""The data layer: one function for each figure the dashboard shows.

Each function takes the database engine and returns a small DataFrame. The
heavy work (joining, filtering, adding up) happens in SQL on the server, so
only the finished numbers travel to the app. Queries on the course server
stop after 30 seconds; aggregating in SQL keeps them well under that.

The screens in streamlit_app.py call these functions; the tests in tests/
call the same functions and check their answers against the database.

Add one function here for each figure your spec defines.
"""

import pandas as pd
import sqlalchemy
from sqlalchemy import text


def read_sql(engine: sqlalchemy.Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run one read-only query and hand back the rows.

    Values from filters go in `params` (written `:name` in the SQL), never
    pasted into the SQL text.
    """
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def about(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """What this database is, in one row. Every course database has it."""
    return read_sql(engine, "SELECT display_name, description, granularity FROM meta.about")


# ---------------------------------------------------------------------------
# Shared rules (spec.md, "Metric definitions"). Every figure uses these, so a
# rule changes in one place only. They are fixed SQL text, never user input.
# ---------------------------------------------------------------------------

# A counted trip: a record with total_amount above 0.
COUNTED_TRIP = "total_amount > 0"

# January to September, the months 2026 has data for. Dates are by pickup_at.
JAN_SEP = "EXTRACT(MONTH FROM pickup_at) <= 9"

# The years the dashboard covers, and the year every change is measured against.
FIRST_YEAR = 2023
LAST_YEAR = 2026
YEARS = f"EXTRACT(YEAR FROM pickup_at) BETWEEN {FIRST_YEAR} AND {LAST_YEAR}"

# Myle Technologies' fares are mostly not recorded in fare_amount.
MYLE_VENDOR_ID = 6

# Revenue for one record: fare plus extra; for Myle, the estimate (total minus
# tips, tolls, taxes and surcharges). Empty values count as 0. Add it up over
# all records, so reversals cancel the original charge.
MYLE_ESTIMATE = """(
    COALESCE(total_amount, 0) - COALESCE(tip_amount, 0) - COALESCE(tolls_amount, 0)
    - COALESCE(mta_tax, 0) - COALESCE(improvement_surcharge, 0)
    - COALESCE(congestion_surcharge, 0) - COALESCE(cbd_congestion_fee, 0)
)"""
REVENUE = f"""(CASE WHEN vendor_id = {MYLE_VENDOR_ID} THEN {MYLE_ESTIMATE}
    ELSE COALESCE(fare_amount, 0) + COALESCE(extra, 0) END)"""


def yearly_trips(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q1: counted trips in January–September of each year, with the change.

    Columns: year, trips, change_pct (against the year before; empty for the
    first year), change_vs_2023_pct (against 2023, found by name).
    With no data, the table comes back empty with the same columns.
    """
    df = read_sql(engine, f"""
        SELECT EXTRACT(YEAR FROM pickup_at)::int AS year, COUNT(*) AS trips
        FROM trip
        WHERE {COUNTED_TRIP} AND {JAN_SEP} AND {YEARS}
        GROUP BY 1
        ORDER BY 1
    """)
    df["trips"] = df["trips"].astype(int)
    df["change_pct"] = (df["trips"] / df["trips"].shift(1) - 1) * 100
    base = df.loc[df["year"] == FIRST_YEAR, "trips"]
    df["change_vs_2023_pct"] = (
        (df["trips"] / base.iloc[0] - 1) * 100 if len(base) else float("nan")
    )
    return df


def yearly_revenue(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Revenue in January–September of each year, over all records.

    Columns: year, revenue (Myle estimate included), myle_estimate (the
    estimated part, so screens can say part of revenue is estimated).
    """
    df = read_sql(engine, f"""
        SELECT EXTRACT(YEAR FROM pickup_at)::int AS year,
               SUM({REVENUE}) AS revenue,
               COALESCE(SUM({MYLE_ESTIMATE}) FILTER (WHERE vendor_id = {MYLE_VENDOR_ID}), 0)
                   AS myle_estimate
        FROM trip
        WHERE {JAN_SEP} AND {YEARS}
        GROUP BY 1
        ORDER BY 1
    """)
    df[["revenue", "myle_estimate"]] = df[["revenue", "myle_estimate"]].astype(float)
    return df

