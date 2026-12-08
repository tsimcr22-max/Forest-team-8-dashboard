"""Issue #14: average trips a day by pickup hour and by weekday (Hours and days).

Each figure is checked two ways: against the numbers the spec's acceptance
criteria give, and against an independent SQL answer written here, which
counts the calendar days from a generated list of dates rather than from
the period's fixed length.

Issue #15: the pickup hours not worth the effort (question 8, AC-11), checked
against an independent SQL answer: hours read as text with to_char, and the
company figure rebuilt by adding up the 24 hours, rather than metrics.py's
EXTRACT and whole-period query.
"""

import pytest
from sqlalchemy import text

from dashboard import metrics
from tests.conftest import scalar

# Calendar days in January–September 2026, counted from a list of dates.
DAYS_2026 = """
    SELECT count(*) FROM generate_series(DATE '2026-01-01', DATE '2026-09-30',
                                         INTERVAL '1 day') AS d
"""

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def test_ac9_trips_per_hour_reconcile(engine):
    df = metrics.trips_per_day_by_hour(engine)
    # 24 hours, 0 to 23, in order.
    assert list(df["hour"]) == list(range(24))
    # The 5 p.m. hour is busiest, at 108.7 trips a day.
    busiest = df.loc[df["trips_per_day"].idxmax()]
    assert busiest["hour"] == 17
    assert round(busiest["trips_per_day"], 1) == 108.7
    # Independent answer for every hour: counted trips that hour, over the
    # number of calendar days in the period.
    days = scalar(engine, DAYS_2026)
    assert days == 273
    by_hour = metrics.read_sql(engine, """
        SELECT date_part('hour', pickup_at)::int AS hour, count(*) AS trips
        FROM trip
        WHERE total_amount > 0
          AND pickup_at >= DATE '2026-01-01' AND pickup_at < DATE '2026-10-01'
        GROUP BY 1
    """).set_index("hour")["trips"]
    for _, row in df.iterrows():
        assert row["trips_per_day"] == pytest.approx(by_hour[row["hour"]] / days)


def test_ac10_trips_per_weekday_reconcile(engine):
    df = metrics.trips_per_day_by_weekday(engine)
    # 7 weekdays, Monday first.
    assert list(df["weekday"]) == WEEKDAYS
    per_day = df.set_index("weekday")["trips_per_day"]
    # Thursday highest at 1,600.6; Sunday lowest at 1,111.3.
    assert per_day.idxmax() == "Thursday"
    assert round(per_day["Thursday"], 1) == 1600.6
    assert per_day.idxmin() == "Sunday"
    assert round(per_day["Sunday"], 1) == 1111.3
    # Independent answer: trips on each weekday over the number of those
    # weekdays, both counted by the weekday's name.
    independent = metrics.read_sql(engine, """
        WITH days AS (
            SELECT trim(to_char(d, 'Day')) AS weekday, count(*) AS n_days
            FROM generate_series(DATE '2026-01-01', DATE '2026-09-30',
                                 INTERVAL '1 day') AS d
            GROUP BY 1
        ), trips AS (
            SELECT trim(to_char(pickup_at, 'Day')) AS weekday, count(*) AS trips
            FROM trip
            WHERE total_amount > 0
              AND pickup_at >= DATE '2026-01-01' AND pickup_at < DATE '2026-10-01'
            GROUP BY 1
        )
        SELECT weekday, trips::float / n_days AS trips_per_day
        FROM trips JOIN days USING (weekday)
    """).set_index("weekday")["trips_per_day"]
    for weekday in WEEKDAYS:
        assert per_day[weekday] == pytest.approx(independent[weekday])


# Independent SQL: revenue and distance per pickup hour, distance records,
# January-September 2026. Written out in full, not built from metrics.py.
BY_HOUR = """
WITH rec AS (
    SELECT to_char(pickup_at, 'HH24')::int AS hr, distance_miles,
           CASE WHEN vendor_id = 6
                THEN coalesce(total_amount,0) - coalesce(tip_amount,0)
                     - coalesce(tolls_amount,0) - coalesce(mta_tax,0)
                     - coalesce(improvement_surcharge,0)
                     - coalesce(congestion_surcharge,0) - coalesce(cbd_congestion_fee,0)
                ELSE coalesce(fare_amount,0) + coalesce(extra,0) END AS rev
    FROM trip
    WHERE total_amount > 0 AND distance_miles > 0 AND distance_miles <= 100
      AND pickup_at >= '2026-01-01' AND pickup_at < '2026-10-01'
)
SELECT hr, sum(rev) AS rev, sum(distance_miles) AS miles
FROM rec GROUP BY hr
"""


def _hours(engine) -> dict[int, tuple[float, float]]:
    """Revenue and miles for each hour, from the independent query."""
    with engine.connect() as conn:
        rows = conn.execute(text(BY_HOUR)).all()
    return {int(r.hr): (float(r.rev), float(r.miles)) for r in rows}


def test_ac11_flagged_hours_reconcile(engine):
    hours = _hours(engine)
    # Company figure the other way round: all 24 hours added together.
    company = sum(r for r, _ in hours.values()) / sum(m for _, m in hours.values())

    df = metrics.hour_revenue_per_mile(engine)

    # A full day, one row per hour.
    assert sorted(df["hour"].astype(int)) == list(range(24))

    # The same company figure the Neighborhoods screen shows ($6.12).
    assert df["company_revenue_per_mile"].iloc[0] == pytest.approx(company)
    assert df["company_revenue_per_mile"].iloc[0] == pytest.approx(
        metrics.company_revenue_per_mile(engine)
    )

    # Every hour's figure and flag against the independent answer.
    cutoff = 0.85 * company
    for row in df.itertuples():
        rev, miles = hours[int(row.hour)]
        assert row.revenue_per_mile == pytest.approx(rev / miles)
        assert bool(row.not_worth_the_effort) == (rev / miles <= cutoff)

    # AC-11: only the 5 a.m. and 6 a.m. hours are flagged.
    flagged = set(df.loc[df["not_worth_the_effort"].astype(bool), "hour"].astype(int))
    assert flagged == {5, 6}
