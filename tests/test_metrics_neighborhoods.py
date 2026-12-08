"""Issues #13 and #12: revenue per mile, the neighborhoods not worth the effort,
and the neighborhoods whose revenue held up best.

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


# ---------------------------------------------------------------------------
# Issue #11: neighborhoods that lost the most trips and revenue (Q3, AC-5)
# ---------------------------------------------------------------------------

# Independent SQL: every named pickup zone's counted trips and revenue in
# January-September 2023 and 2026, in one pass with FILTER, written out in
# full rather than built from metrics.py.
LOSSES_INDEPENDENT = """
SELECT z.zone_name,
       count(*) FILTER (WHERE t.total_amount > 0
                          AND t.pickup_at >= '2023-01-01' AND t.pickup_at < '2023-10-01') AS trips_2023,
       count(*) FILTER (WHERE t.total_amount > 0
                          AND t.pickup_at >= '2026-01-01' AND t.pickup_at < '2026-10-01') AS trips_2026,
       coalesce(sum(CASE WHEN t.vendor_id = 6
                THEN coalesce(t.total_amount,0) - coalesce(t.tip_amount,0)
                     - coalesce(t.tolls_amount,0) - coalesce(t.mta_tax,0)
                     - coalesce(t.improvement_surcharge,0)
                     - coalesce(t.congestion_surcharge,0) - coalesce(t.cbd_congestion_fee,0)
                ELSE coalesce(t.fare_amount,0) + coalesce(t.extra,0) END)
           FILTER (WHERE t.pickup_at >= '2023-01-01' AND t.pickup_at < '2023-10-01'), 0) AS rev_2023,
       coalesce(sum(CASE WHEN t.vendor_id = 6
                THEN coalesce(t.total_amount,0) - coalesce(t.tip_amount,0)
                     - coalesce(t.tolls_amount,0) - coalesce(t.mta_tax,0)
                     - coalesce(t.improvement_surcharge,0)
                     - coalesce(t.congestion_surcharge,0) - coalesce(t.cbd_congestion_fee,0)
                ELSE coalesce(t.fare_amount,0) + coalesce(t.extra,0) END)
           FILTER (WHERE t.pickup_at >= '2026-01-01' AND t.pickup_at < '2026-10-01'), 0) AS rev_2026
FROM trip t
JOIN zone z ON z.zone_id = t.pickup_zone_id
WHERE z.borough NOT IN ('N/A', 'Unknown')
  AND (CAST(:b AS text) IS NULL OR z.borough = :b)
  AND ((t.pickup_at >= '2023-01-01' AND t.pickup_at < '2023-10-01')
       OR (t.pickup_at >= '2026-01-01' AND t.pickup_at < '2026-10-01'))
GROUP BY z.zone_name
"""


def _losses_top10(engine, borough=None) -> list[tuple]:
    """(name, trips lost, revenue lost) for the 10 that lost the most trips."""
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(text(LOSSES_INDEPENDENT), {"b": borough}).all()
    out = [(name, int(t26) - int(t23), float(r26) - float(r23))
           for name, t23, t26, r23, r26 in rows]
    out.sort(key=lambda r: (r[1], r[0]))
    return out[:10]


def test_ac5_losses_reconcile(engine):
    df = metrics.neighborhood_losses(engine)

    # AC-5: "All boroughs" shows 10 neighborhoods, East Harlem South first.
    assert len(df) == 10
    first = df.iloc[0]
    assert first["neighborhood"] == "East Harlem South"
    assert int(first["trips_lost"]) == -27_035
    assert round(float(first["revenue_lost"])) == -396_384

    # Every row, in order, against the independent answer.
    expected = _losses_top10(engine)
    assert list(df["neighborhood"]) == [name for name, _, _ in expected]
    for row, (_, trips_lost, revenue_lost) in zip(df.itertuples(), expected):
        assert int(row.trips_lost) == trips_lost
        assert row.trips_lost == row.trips_2026 - row.trips_2023
        assert float(row.revenue_lost) == pytest.approx(revenue_lost, abs=0.01)
        assert row.revenue_lost == pytest.approx(row.revenue_2026 - row.revenue_2023)


def test_losses_borough_filter_ranks_within_borough(engine):
    brooklyn = metrics.neighborhood_losses(engine, borough="Brooklyn")
    assert 0 < len(brooklyn) <= 10
    assert (brooklyn["borough"] == "Brooklyn").all()
    expected = _losses_top10(engine, "Brooklyn")
    assert list(brooklyn["neighborhood"]) == [name for name, _, _ in expected]


# ---------------------------------------------------------------------------
# Issue #12: neighborhoods whose revenue held up best (Q4)
# ---------------------------------------------------------------------------

# Independent SQL: one pass over the trips, each year's revenue and the 2023
# trip count picked out with FILTER, then the qualifying test applied after
# adding up. A different road from metrics.py; nothing is borrowed from it.
HELD_UP_INDEPENDENT = """
WITH per_zone AS (
    SELECT z.zone_name, z.borough,
           count(*) FILTER (WHERE t.total_amount > 0
                            AND t.pickup_at >= '2023-01-01'
                            AND t.pickup_at < '2023-10-01') AS trips_2023,
           sum(CASE WHEN t.vendor_id = 6
                    THEN coalesce(t.total_amount,0) - coalesce(t.tip_amount,0)
                         - coalesce(t.tolls_amount,0) - coalesce(t.mta_tax,0)
                         - coalesce(t.improvement_surcharge,0)
                         - coalesce(t.congestion_surcharge,0)
                         - coalesce(t.cbd_congestion_fee,0)
                    ELSE coalesce(t.fare_amount,0) + coalesce(t.extra,0) END)
               FILTER (WHERE t.pickup_at >= '2023-01-01'
                         AND t.pickup_at < '2023-10-01') AS rev_2023,
           sum(CASE WHEN t.vendor_id = 6
                    THEN coalesce(t.total_amount,0) - coalesce(t.tip_amount,0)
                         - coalesce(t.tolls_amount,0) - coalesce(t.mta_tax,0)
                         - coalesce(t.improvement_surcharge,0)
                         - coalesce(t.congestion_surcharge,0)
                         - coalesce(t.cbd_congestion_fee,0)
                    ELSE coalesce(t.fare_amount,0) + coalesce(t.extra,0) END)
               FILTER (WHERE t.pickup_at >= '2026-01-01'
                         AND t.pickup_at < '2026-10-01') AS rev_2026
    FROM trip t
    JOIN zone z ON z.zone_id = t.pickup_zone_id
    WHERE z.borough NOT IN ('N/A', 'Unknown')
      AND (CAST(:b AS text) IS NULL OR z.borough = :b)
    GROUP BY z.zone_name, z.borough
)
SELECT zone_name, trips_2023, (rev_2026 / rev_2023 - 1) * 100 AS change_pct
FROM per_zone
WHERE trips_2023 >= 1000
ORDER BY change_pct DESC
LIMIT 10
"""


def _held_up(engine, borough=None) -> list:
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(text(HELD_UP_INDEPENDENT), {"b": borough}).all()
    return [(name, int(trips), float(pct)) for name, trips, pct in rows]


def test_ac6_held_up_reconciles(engine):
    df = metrics.neighborhood_revenue_held_up(engine)

    # AC-6: what Ellen sees with "All boroughs".
    assert len(df) == 10
    assert df.iloc[0]["neighborhood"] == "West Concourse"
    assert round(df.iloc[0]["change_pct"], 1) == 34.5
    assert df.iloc[-1]["neighborhood"] == "Upper East Side North"
    assert round(df.iloc[-1]["change_pct"], 1) == -23.1
    assert (df["trips_2023"] >= 1000).all()

    # Every row, in order, against the independent answer.
    expected = _held_up(engine)
    assert list(df["neighborhood"]) == [name for name, _, _ in expected]
    for row, (_, trips, pct) in zip(df.itertuples(), expected):
        assert row.trips_2023 == trips
        assert row.change_pct == pytest.approx(pct)


def test_ac8_queens_held_up_led_by_jamaica(engine):
    queens = metrics.neighborhood_revenue_held_up(engine, borough="Queens")

    # AC-8: with Queens chosen, Jamaica leads the held-up list at -5.0%.
    assert 0 < len(queens) <= 10
    assert (queens["borough"] == "Queens").all()
    assert queens.iloc[0]["neighborhood"] == "Jamaica"
    assert round(queens.iloc[0]["change_pct"], 1) == -5.0

    # The 1,000-trip minimum does not change with the filter.
    assert (queens["trips_2023"] >= 1000).all()
    expected = _held_up(engine, "Queens")
    assert list(queens["neighborhood"]) == [name for name, _, _ in expected]
    for row, (_, _, pct) in zip(queens.itertuples(), expected):
        assert row.change_pct == pytest.approx(pct)
