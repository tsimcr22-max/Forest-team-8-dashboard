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
    return speeding_up_from(monthly_yoy_change(engine))


def speeding_up_from(monthly: pd.DataFrame) -> pd.DataFrame:
    """The speeding-up test on a monthly_yoy_change table already loaded, so a
    screen showing both asks the database once. Same columns as above.
    """
    cols = ["latest_avg_pct", "prior_avg_pct", "difference_pct", "label"]
    if monthly.empty:
        return pd.DataFrame(columns=cols)
    in_2026 = monthly[monthly["year"] == 2026].set_index("month")["change_pct"]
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


def _flag_against_company(
    engine: sqlalchemy.Engine, df: pd.DataFrame, cols: list[str]
) -> pd.DataFrame:
    """Add the company figure and flag each row 15% or more below it
    (not worth the effort). Shared by the Neighborhoods and Hours screens."""
    company = company_revenue_per_mile(engine)
    df["revenue_per_mile"] = df["revenue_per_mile"].astype(float)
    df["company_revenue_per_mile"] = company
    df["not_worth_the_effort"] = df["revenue_per_mile"] <= NOT_WORTH_CUTOFF * company
    return df[cols].reset_index(drop=True)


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
    return _flag_against_company(engine, df, cols)


def hour_revenue_per_mile(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q8: revenue per mile for each pickup hour (0–23), January–September
    2026, flagged when it is 15% or more below the company figure.

    Distance records only. Columns: hour (0 = midnight, 17 = 5 p.m.),
    revenue_per_mile, company_revenue_per_mile, not_worth_the_effort.
    One row per hour, ordered by hour. With no data, an empty table.
    An hour with no distance records has no row, so a screen should not
    assume exactly 24 rows (the real data has all 24).
    """
    cols = ["hour", "revenue_per_mile", "company_revenue_per_mile",
            "not_worth_the_effort"]
    df = read_sql(engine, f"""
        SELECT EXTRACT(HOUR FROM pickup_at)::int AS hour,
               SUM({REVENUE}) / SUM(distance_miles) AS revenue_per_mile
        FROM trip
        WHERE {DISTANCE_RECORD} AND {IN_2026}
        GROUP BY 1
        ORDER BY 1
    """)
    if df.empty:
        return pd.DataFrame(columns=cols)
    return _flag_against_company(engine, df, cols)


# ---------------------------------------------------------------------------
# Neighborhoods whose revenue held up best (Q4)
# ---------------------------------------------------------------------------

# How many neighborhoods the held-up list shows.
HELD_UP_TOP = 10


def neighborhood_revenue_held_up(
    engine: sqlalchemy.Engine, borough: str | None = None
) -> pd.DataFrame:
    """Q4: the 10 qualifying pickup neighborhoods whose revenue held up best,
    January–September 2026 against January–September 2023.

    Revenue follows the shared rule (Myle estimate included, all records).
    Change = (2026 revenue ÷ 2023 revenue − 1) × 100, highest first.

    Columns: neighborhood, borough, trips_2023, revenue_2023, revenue_2026,
    change_pct. Up to 10 rows. Pass `borough` to keep one borough's
    neighborhoods; the 1,000-trip minimum does not change with it.
    With no data, an empty table with the same columns.
    """
    cols = ["neighborhood", "borough", "trips_2023", "revenue_2023",
            "revenue_2026", "change_pct"]
    df = read_sql(engine, f"""
        WITH per_zone AS (
            -- Trips count counted trips only; revenue counts every record.
            SELECT z.zone_name AS neighborhood, z.borough,
                   COUNT(*) FILTER (WHERE {COUNTED_TRIP} AND {IN_2023}) AS trips_2023,
                   SUM({REVENUE}) FILTER (WHERE {IN_2023}) AS revenue_2023,
                   SUM({REVENUE}) FILTER (WHERE {IN_2026}) AS revenue_2026
            FROM trip t
            JOIN zone z ON z.zone_id = t.pickup_zone_id
            WHERE z.borough NOT IN ('N/A', 'Unknown')
              AND (CAST(:borough AS text) IS NULL OR z.borough = :borough)
              -- Only the two windows compared; skips 2024-2025 rows early.
              AND (({IN_2023}) OR ({IN_2026}))
            GROUP BY z.zone_name, z.borough
        )
        SELECT neighborhood, borough, trips_2023, revenue_2023, revenue_2026,
               (revenue_2026 / NULLIF(revenue_2023, 0) - 1) * 100 AS change_pct
        FROM per_zone
        WHERE trips_2023 >= {MIN_TRIPS_2023}
        -- A change that cannot be computed (no revenue in a year) goes last,
        -- never to the top; ties read alphabetically.
        ORDER BY change_pct DESC NULLS LAST, neighborhood
        LIMIT {HELD_UP_TOP}
    """, {"borough": borough})
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["trips_2023"] = df["trips_2023"].astype(int)
    for col in ("revenue_2023", "revenue_2026", "change_pct"):
        df[col] = df[col].astype(float)
    return df[cols].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Lower Manhattan against elsewhere (Q9)
# ---------------------------------------------------------------------------

# Fixed list of drop-off zones where most trips carry the congestion fee
# (spec.md, "Lower Manhattan"). Every other record, including a trip with no
# drop-off zone, is "elsewhere".
LOWER_MANHATTAN_ZONES = (
    4, 12, 13, 45, 48, 50, 68, 79, 87, 88, 90, 100, 107, 113, 114, 125, 137, 144,
    148, 158, 161, 162, 163, 164, 170, 186, 209, 211, 224, 229, 230, 231, 232,
    233, 234, 246, 249, 261,
)
_ZONE_LIST = ", ".join(str(z) for z in LOWER_MANHATTAN_ZONES)
IN_LOWER_MANHATTAN = f"COALESCE(dropoff_zone_id IN ({_ZONE_LIST}), FALSE)"

# A gap beyond this many points either way is a real difference.
VERDICT_MARGIN = 2.0

FEE_NOTE = "This does not prove the congestion fee caused the difference."


def verdict_for_gap(gap_points: float) -> str:
    """Below -2 points: "fell faster"; above +2: "fell less"; else "about the same"."""
    if gap_points < -VERDICT_MARGIN:
        return "fell faster"
    if gap_points > VERDICT_MARGIN:
        return "fell less"
    return "about the same"


def lower_manhattan_change(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q9: counted trips by where they end, January–September of each year,
    with the change against the year before (2024–2026).

    Columns: year, group ("Lower Manhattan" or "Elsewhere"), trips, change_pct
    (empty for 2023). With no data, an empty table.
    """
    cols = ["year", "group", "trips", "change_pct"]
    df = read_sql(engine, f"""
        SELECT EXTRACT(YEAR FROM pickup_at)::int AS year,
               CASE WHEN {IN_LOWER_MANHATTAN} THEN 'Lower Manhattan'
                    ELSE 'Elsewhere' END AS "group",
               COUNT(*) AS trips
        FROM trip
        WHERE {COUNTED_TRIP} AND {JAN_SEP} AND {YEARS}
        GROUP BY 1, 2
        ORDER BY 2, 1
    """)
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["trips"] = df["trips"].astype(int)
    df["change_pct"] = (df["trips"] / df.groupby("group")["trips"].shift(1) - 1) * 100
    return df[cols].sort_values(["year", "group"]).reset_index(drop=True)


def fee_verdict(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q9: did lower Manhattan fall faster than elsewhere? One row per year.

    Columns: year, lower_manhattan_pct, elsewhere_pct, gap_points (the
    unrounded lower Manhattan change minus the elsewhere change), verdict.
    Show FEE_NOTE next to it.
    """
    cols = ["year", "lower_manhattan_pct", "elsewhere_pct", "gap_points", "verdict"]
    df = lower_manhattan_change(engine)
    if df.empty:
        return pd.DataFrame(columns=cols)
    wide = df[df["year"] > FIRST_YEAR].pivot(index="year", columns="group", values="change_pct")
    out = pd.DataFrame({
        "year": wide.index,
        "lower_manhattan_pct": wide["Lower Manhattan"].to_numpy(),
        "elsewhere_pct": wide["Elsewhere"].to_numpy(),
    })
    out["gap_points"] = out["lower_manhattan_pct"] - out["elsewhere_pct"]
    out["verdict"] = out["gap_points"].map(verdict_for_gap)
    return out[cols].reset_index(drop=True)


# The years Q10 compares: before the fee, and the latest year.
SHARE_YEARS = (2024, 2026)


def lower_manhattan_share(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q10: how much of the business ends in lower Manhattan, January–September
    of 2024 and 2026.

    Columns: year, trips_share_pct (counted trips), revenue_share_pct (all
    records, Myle estimate included). With no data, an empty table.
    """
    cols = ["year", "trips_share_pct", "revenue_share_pct"]
    years = ", ".join(str(y) for y in SHARE_YEARS)
    df = read_sql(engine, f"""
        SELECT EXTRACT(YEAR FROM pickup_at)::int AS year,
               100.0 * COUNT(*) FILTER (WHERE {COUNTED_TRIP} AND {IN_LOWER_MANHATTAN})
                   / NULLIF(COUNT(*) FILTER (WHERE {COUNTED_TRIP}), 0) AS trips_share_pct,
               100.0 * SUM({REVENUE}) FILTER (WHERE {IN_LOWER_MANHATTAN})
                   / NULLIF(SUM({REVENUE}), 0) AS revenue_share_pct
        FROM trip
        WHERE {JAN_SEP} AND EXTRACT(YEAR FROM pickup_at) IN ({years})
        GROUP BY 1
        ORDER BY 1
    """)
    if df.empty:
        return pd.DataFrame(columns=cols)
    df[["trips_share_pct", "revenue_share_pct"]] = (
        df[["trips_share_pct", "revenue_share_pct"]].astype(float)
    )
    return df[cols].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Neighborhoods that lost the most (Q3)
# ---------------------------------------------------------------------------

def neighborhood_losses(
    engine: sqlalchemy.Engine, borough: str | None = None
) -> pd.DataFrame:
    """Q3: the 10 named pickup neighborhoods that lost the most counted trips,
    January–September 2026 against January–September 2023, with the revenue
    each lost.

    Columns: neighborhood, borough, trips_2023, trips_2026, trips_lost,
    revenue_2023, revenue_2026, revenue_lost. "Lost" is 2026 minus 2023, so a
    loss is negative. Trips use counted trips; revenue uses all records, with
    the Myle estimate. Most trips lost first (ties by neighborhood name). A
    neighborhood with no 2026 records counts 0 for 2026. Pass `borough` to
    rank one borough's neighborhoods only. With no data, an empty table.
    """
    cols = ["neighborhood", "borough", "trips_2023", "trips_2026", "trips_lost",
            "revenue_2023", "revenue_2026", "revenue_lost"]
    df = read_sql(engine, f"""
        WITH by_zone AS (
            -- Trips count counted trips only; revenue sums every record
            -- (refunds included), as the spec defines each.
            SELECT z.zone_name AS neighborhood, z.borough,
                   COUNT(*) FILTER (WHERE {COUNTED_TRIP} AND {IN_2023}) AS trips_2023,
                   COUNT(*) FILTER (WHERE {COUNTED_TRIP} AND {IN_2026}) AS trips_2026,
                   COALESCE(SUM({REVENUE}) FILTER (WHERE {IN_2023}), 0) AS revenue_2023,
                   COALESCE(SUM({REVENUE}) FILTER (WHERE {IN_2026}), 0) AS revenue_2026
            FROM trip t
            JOIN zone z ON z.zone_id = t.pickup_zone_id
            WHERE z.borough NOT IN ('N/A', 'Unknown')
              AND (CAST(:borough AS text) IS NULL OR z.borough = :borough)
              AND (({IN_2023}) OR ({IN_2026}))
            GROUP BY z.zone_name, z.borough
        )
        SELECT neighborhood, borough,
               trips_2023, trips_2026, trips_2026 - trips_2023 AS trips_lost,
               revenue_2023, revenue_2026, revenue_2026 - revenue_2023 AS revenue_lost
        FROM by_zone
        ORDER BY trips_lost, neighborhood
        LIMIT 10
    """, {"borough": borough})
    if df.empty:
        return pd.DataFrame(columns=cols)
    for col in ["trips_2023", "trips_2026", "trips_lost"]:
        df[col] = df[col].astype(int)
    for col in ["revenue_2023", "revenue_2026", "revenue_lost"]:
        df[col] = df[col].astype(float)
    return df[cols].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Average trips per day by hour and by weekday (Q6, Q7)
# ---------------------------------------------------------------------------

# Every date from January 1 to September 30, 2026 (273 days), one row each,
# so the day counts come from the calendar rather than from the trips.
CALENDAR_DAYS_2026 = (
    "generate_series(DATE '2026-01-01', DATE '2026-09-30', INTERVAL '1 day')"
)

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def trips_per_day_by_hour(engine: sqlalchemy.Engine, borough: str | None = None) -> pd.DataFrame:
    """Q6: average counted trips a day for each pickup hour, January–September
    2026: trips in the hour ÷ 273 calendar days.

    Columns: hour (0–23), trips_per_day. 24 rows, hour 0 first; an hour with
    no trips shows 0. With no data, an empty table with the same columns.
    Pass `borough` to count only pickups in that borough (Borough map, #25).
    """
    cols = ["hour", "trips_per_day"]
    df = read_sql(engine, f"""
        WITH days AS (
            SELECT count(*) AS n_days FROM {CALENDAR_DAYS_2026} AS d
        ), trips AS (
            SELECT EXTRACT(HOUR FROM pickup_at)::int AS hour, count(*) AS trips
            FROM trip
            WHERE {COUNTED_TRIP} AND {IN_2026} AND {IN_BOROUGH}
            GROUP BY 1
        )
        SELECT h AS hour, COALESCE(t.trips, 0) AS trips,
               COALESCE(t.trips, 0)::float / days.n_days AS trips_per_day
        FROM generate_series(0, 23) AS h
        CROSS JOIN days
        LEFT JOIN trips AS t ON t.hour = h
        ORDER BY h
    """, {"borough": borough})
    if df.empty or df["trips"].sum() == 0:
        return pd.DataFrame(columns=cols)
    df["hour"] = df["hour"].astype(int)
    return df[cols].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Borough map (Make it yours, #25): a borough's zones, headline numbers and hours
# ---------------------------------------------------------------------------

# Pickups in the borough passed as :borough, or every record when it is empty.
IN_BOROUGH = """(CAST(:borough AS text) IS NULL
    OR pickup_zone_id IN (SELECT zone_id FROM zone WHERE borough = :borough))"""

# Zones that have a place on the map: the five boroughs (not Newark airport).
MAPPED_ZONE = "z.borough NOT IN ('N/A', 'Unknown', 'EWR')"


def borough_map_zone_trips(engine: sqlalchemy.Engine, borough: str | None = None) -> pd.DataFrame:
    """Counted trips by pickup zone, January–September 2026, for the map.

    Columns: zone_id, zone_name, borough, trips. One row per zone with a
    trip, busiest first. Pass `borough` for one borough's zones.
    """
    cols = ["zone_id", "zone_name", "borough", "trips"]
    df = read_sql(engine, f"""
        SELECT z.zone_id, z.zone_name, z.borough, count(*) AS trips
        FROM trip t
        JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE t.{COUNTED_TRIP} AND t.{IN_2026} AND {MAPPED_ZONE}
          AND (CAST(:borough AS text) IS NULL OR z.borough = :borough)
        GROUP BY z.zone_id, z.zone_name, z.borough
        ORDER BY trips DESC, z.zone_id
    """, {"borough": borough})
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["zone_id"] = df["zone_id"].astype(int)
    return df[cols]


def borough_map_summary(engine: sqlalchemy.Engine, borough: str | None = None) -> pd.DataFrame:
    """The Borough map's headline numbers, January–September 2023 and 2026.

    Columns: year, trips (counted trips), revenue_per_trip (revenue over all
    records ÷ counted trips, with the Myle estimate), miles_per_trip
    (distance records), tip_rate (tips ÷ fares on credit-card trips with a
    fare). Two rows, 2023 first. Pass `borough` for pickups in one borough;
    without it, every record (the whole company).
    """
    cols = ["year", "trips", "revenue_per_trip", "miles_per_trip", "tip_rate"]
    df = read_sql(engine, f"""
        SELECT EXTRACT(YEAR FROM pickup_at)::int AS year,
               count(*) FILTER (WHERE {COUNTED_TRIP}) AS trips,
               SUM({REVENUE}) AS revenue,
               SUM(distance_miles) FILTER (WHERE {DISTANCE_RECORD}) AS miles,
               count(*) FILTER (WHERE {DISTANCE_RECORD}) AS mile_trips,
               SUM(tip_amount) FILTER (WHERE {COUNTED_TRIP} AND payment_type_id = 1
                                       AND fare_amount > 0) AS tips,
               SUM(fare_amount) FILTER (WHERE {COUNTED_TRIP} AND payment_type_id = 1
                                        AND fare_amount > 0) AS fares
        FROM trip
        WHERE (({IN_2023}) OR ({IN_2026})) AND {IN_BOROUGH}
        GROUP BY 1
        ORDER BY 1
    """, {"borough": borough})
    if df.empty:
        return pd.DataFrame(columns=cols)
    for column in ("revenue", "miles", "tips", "fares"):
        df[column] = df[column].astype(float)
    df["revenue_per_trip"] = df["revenue"] / df["trips"].where(df["trips"] > 0)
    df["miles_per_trip"] = df["miles"] / df["mile_trips"].where(df["mile_trips"] > 0)
    df["tip_rate"] = df["tips"] / df["fares"].where(df["fares"] > 0)
    return df[cols].reset_index(drop=True)


def trips_per_day_by_weekday(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Q7: average counted trips a day for each weekday, January–September
    2026: trips on the weekday ÷ the number of those weekdays in the period.

    Columns: weekday_number (1 = Monday … 7 = Sunday), weekday (its name),
    trips_per_day. 7 rows, Monday first. With no data, an empty table with
    the same columns.
    """
    cols = ["weekday_number", "weekday", "trips_per_day"]
    # ISODOW numbers Monday 1 to Sunday 7; names come from WEEKDAY_NAMES, not
    # the server's locale.
    df = read_sql(engine, f"""
        WITH days AS (
            SELECT EXTRACT(ISODOW FROM d)::int AS weekday_number, count(*) AS n_days
            FROM {CALENDAR_DAYS_2026} AS d
            GROUP BY 1
        ), trips AS (
            SELECT EXTRACT(ISODOW FROM pickup_at)::int AS weekday_number,
                   count(*) AS trips
            FROM trip
            WHERE {COUNTED_TRIP} AND {IN_2026}
            GROUP BY 1
        )
        SELECT days.weekday_number, COALESCE(t.trips, 0) AS trips,
               COALESCE(t.trips, 0)::float / days.n_days AS trips_per_day
        FROM days
        LEFT JOIN trips AS t USING (weekday_number)
        ORDER BY days.weekday_number
    """)
    if df.empty or df["trips"].sum() == 0:
        return pd.DataFrame(columns=cols)
    df["weekday_number"] = df["weekday_number"].astype(int)
    df["weekday"] = df["weekday_number"].map(lambda n: WEEKDAY_NAMES[n - 1])
    return df[cols].reset_index(drop=True)
