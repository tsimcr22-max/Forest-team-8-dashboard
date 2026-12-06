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


# The last month with data; later months are never shown.
LAST_MONTH = "2026-09-01"


def monthly_yoy_change(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q2: for each month, the change in counted trips against the same month
    a year earlier.

    Columns: year, month, trips, change_pct. One row per month, January 2024
    to September 2026 (33 rows). With no data, an empty table.
    """
    df = read_sql(engine, f"""
        SELECT EXTRACT(YEAR FROM pickup_at)::int AS year,
               EXTRACT(MONTH FROM pickup_at)::int AS month,
               COUNT(*) AS trips
        FROM trip
        WHERE {COUNTED_TRIP} AND {YEARS}
          AND pickup_at < DATE '{LAST_MONTH}' + INTERVAL '1 month'
        GROUP BY 1, 2
        ORDER BY 1, 2
    """)
    cols = ["year", "month", "trips", "change_pct"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["trips"] = df["trips"].astype(int)
    # Match each month with the same month one year earlier, by name.
    earlier = df.rename(columns={"trips": "trips_before"})
    earlier["year"] += 1
    df = df.merge(earlier, on=["year", "month"], how="inner")
    df["change_pct"] = (df["trips"] / df["trips_before"] - 1) * 100
    return df[cols].reset_index(drop=True)


def speeding_up_test(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q2: is the decline getting worse? One row.

    Columns: latest_avg_pct (simple average of the monthly change, Jul–Sep
    2026), prior_avg_pct (Apr–Jun 2026), difference_pct (latest minus prior;
    below 0 means speeding up), label ("speeding up" or "not speeding up").
    """
    cols = ["latest_avg_pct", "prior_avg_pct", "difference_pct", "label"]
    m = monthly_yoy_change(engine)
    if m.empty:
        return pd.DataFrame(columns=cols)
    in_2026 = m[m["year"] == 2026].set_index("month")["change_pct"]
    latest = in_2026.reindex([7, 8, 9]).mean()
    prior = in_2026.reindex([4, 5, 6]).mean()
    diff = latest - prior
    label = "speeding up" if diff < 0 else "not speeding up"
    return pd.DataFrame([[latest, prior, diff, label]], columns=cols)


# ---------------------------------------------------------------------------
# Revenue per mile and "not worth the effort" (Q5, Q8)
# ---------------------------------------------------------------------------

# A distance record: a counted trip with a believable distance.
DISTANCE_RECORD = f"{COUNTED_TRIP} AND distance_miles > 0 AND distance_miles <= 100"

# January to September 2026, the figures' window.
IN_2026 = "pickup_at >= DATE '2026-01-01' AND pickup_at < DATE '2026-10-01'"
IN_2023 = "pickup_at >= DATE '2023-01-01' AND pickup_at < DATE '2023-10-01'"

# Not worth the effort: revenue per mile at or below 85% of the company's.
NOT_WORTH_CUTOFF = 0.85
# A qualifying neighborhood has at least this many counted trips in Jan-Sep 2023.
MIN_TRIPS_2023 = 1000


def company_revenue_per_mile(engine: sqlalchemy.Engine) -> float:
    """Revenue per mile for the whole company, January–September 2026.

    Every distance record counts, in every neighborhood; no filter changes it.
    """
    df = read_sql(engine, f"""
        SELECT SUM({REVENUE}) / SUM(distance_miles) AS rpm
        FROM trip
        WHERE {DISTANCE_RECORD} AND {IN_2026}
    """)
    value = df["rpm"].iloc[0] if len(df) else None
    return float("nan") if value is None or pd.isna(value) else float(value)


def neighborhood_revenue_per_mile(
    engine: sqlalchemy.Engine, borough: str | None = None
) -> pd.DataFrame:
    """Q5: revenue per mile for each qualifying pickup neighborhood, flagged
    when it is 15% or more below the company figure.

    Columns: neighborhood, borough, revenue_per_mile, company_revenue_per_mile,
    not_worth_the_effort. Pass `borough` to keep one borough's neighborhoods;
    the company figure and the 1,000-trip minimum do not change with it.
    With no data, an empty table.
    """
    cols = ["neighborhood", "borough", "revenue_per_mile",
            "company_revenue_per_mile", "not_worth_the_effort"]
    df = read_sql(engine, f"""
        WITH qualifying AS (
            SELECT t.pickup_zone_id
            FROM trip t
            JOIN zone z ON z.zone_id = t.pickup_zone_id
            WHERE t.{COUNTED_TRIP} AND t.{IN_2023}
              AND z.borough NOT IN ('N/A', 'Unknown')
            GROUP BY t.pickup_zone_id
            HAVING COUNT(*) >= {MIN_TRIPS_2023}
        )
        SELECT z.zone_name AS neighborhood, z.borough,
               SUM({REVENUE}) / SUM(t.distance_miles) AS revenue_per_mile
        FROM trip t
        JOIN qualifying q ON q.pickup_zone_id = t.pickup_zone_id
        JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE t.{DISTANCE_RECORD} AND t.{IN_2026}
          AND (CAST(:borough AS text) IS NULL OR z.borough = :borough)
        GROUP BY z.zone_name, z.borough
        ORDER BY revenue_per_mile
    """, {"borough": borough})
    if df.empty:
        return pd.DataFrame(columns=cols)
    company = company_revenue_per_mile(engine)
    df["revenue_per_mile"] = df["revenue_per_mile"].astype(float)
    df["company_revenue_per_mile"] = company
    df["not_worth_the_effort"] = df["revenue_per_mile"] <= NOT_WORTH_CUTOFF * company
    return df[cols].reset_index(drop=True)
