"""Issue #13: revenue per mile and the neighborhoods not worth the effort.

Checked against the spec's acceptance criteria and against an independent SQL
answer written here in a different shape (a CTE per piece, not metrics.py's).
"""

import pytest

from dashboard import metrics
from tests.conftest import scalar

# Independent SQL: revenue and distance per pickup zone, distance records,
# January-September 2026. Written out in full, not built from metrics.py.
INDEPENDENT = """
WITH rec AS (
    SELECT pickup_zone_id, distance_miles,
           CASE WHEN vendor_id = 6
                THEN coalesce(total_amount,0) - coalesce(tip_amount,0)
                     - coalesce(tolls_amount,0) - coalesce(mta_tax,0)
                     - coalesce(improvement_surcharge,0)
                     - coalesce(congestion_surcharge,0) - coalesce(cbd_congestion_fee,0)
                ELSE coalesce(fare_amount,0) + coalesce(extra,0) END AS rev
    FROM trip
    WHERE total_amount > 0 AND distance_miles > 0 AND distance_miles <= 100
      AND pickup_at >= '2026-01-01' AND pickup_at < '2026-10-01'
),
qualifying AS (
    SELECT t.pickup_zone_id
    FROM trip t JOIN zone z ON z.zone_id = t.pickup_zone_id
    WHERE t.total_amount > 0
      AND t.pickup_at >= '2023-01-01' AND t.pickup_at < '2023-10-01'
      AND z.borough NOT IN ('N/A', 'Unknown')
    GROUP BY t.pickup_zone_id
    HAVING count(*) >= 1000
)
"""


def _company(engine) -> float:
    return float(scalar(engine, INDEPENDENT + "SELECT sum(rev) / sum(distance_miles) FROM rec"))


def _by_zone(engine, borough=None) -> dict:
    from sqlalchemy import text

    sql = INDEPENDENT + """
        SELECT z.zone_name, sum(r.rev) / sum(r.distance_miles) AS rpm
        FROM rec r
        JOIN qualifying q ON q.pickup_zone_id = r.pickup_zone_id
        JOIN zone z ON z.zone_id = r.pickup_zone_id
        WHERE (CAST(:b AS text) IS NULL OR z.borough = :b)
        GROUP BY z.zone_name
    """
    with engine.connect() as conn:
        rows = conn.execute(text(sql), {"b": borough}).all()
    return {name: float(rpm) for name, rpm in rows}


def test_ac7_flagged_neighborhoods_reconcile(engine):
    company = metrics.company_revenue_per_mile(engine)
    assert round(company, 2) == 6.12
    assert company == pytest.approx(_company(engine))

    df = metrics.neighborhood_revenue_per_mile(engine)
    flagged = df[df["not_worth_the_effort"]]
    assert len(flagged) == 6
    lowest = flagged.sort_values("revenue_per_mile").iloc[0]
    assert lowest["neighborhood"] == "Washington Heights North"
    assert round(lowest["revenue_per_mile"], 2) == 4.27

    # Every qualifying neighborhood's figure and flag against the independent answer.
    expected = _by_zone(engine)
    assert set(df["neighborhood"]) == set(expected)
    cutoff = 0.85 * _company(engine)
    for row in df.itertuples():
        assert row.revenue_per_mile == pytest.approx(expected[row.neighborhood])
        assert row.not_worth_the_effort == (expected[row.neighborhood] <= cutoff)


def test_borough_filter_keeps_company_figure(engine):
    queens = metrics.neighborhood_revenue_per_mile(engine, borough="Queens")
    assert len(queens) > 0
    assert set(queens["neighborhood"]) == set(_by_zone(engine, "Queens"))
    assert not queens["not_worth_the_effort"].any()  # AC-8: none flagged in Queens
    assert round(metrics.company_revenue_per_mile(engine), 2) == 6.12
    assert (queens["company_revenue_per_mile"].round(2) == 6.12).all()
