"""Issue #15: the pickup hours not worth the effort (question 8, AC-11).

Checked against the spec's acceptance criterion and against an independent
SQL answer written here in a different shape: hours read as text with
to_char, and the company figure rebuilt by adding up the 24 hours, rather
than metrics.py's EXTRACT and whole-period query.
"""

import pytest
from sqlalchemy import text

from dashboard import metrics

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
