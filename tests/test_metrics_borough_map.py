"""Make it yours (#25): the Borough map screen's figures.

Each figure is checked against an independent SQL answer written here: the
borough is matched by joining `zone` (metrics.py uses a sub-query), the
months are picked with date_part and to_char, and averages are rebuilt from
sums and counts rather than AVG. The zone outlines are checked against the
`zone` table.
"""

import json
from pathlib import Path

import pytest

from dashboard import metrics

ROOT = Path(__file__).resolve().parent.parent

# Jan–Sep of one year, written differently from metrics.py.
def _period(year: int) -> str:
    return (f"date_part('year', t.pickup_at) = {year} "
            f"AND to_char(t.pickup_at, 'MM') <= '09'")


REVENUE = """CASE WHEN t.vendor_id = 6 THEN
    coalesce(t.total_amount, 0) - coalesce(t.tip_amount, 0) - coalesce(t.tolls_amount, 0)
    - coalesce(t.mta_tax, 0) - coalesce(t.improvement_surcharge, 0)
    - coalesce(t.congestion_surcharge, 0) - coalesce(t.cbd_congestion_fee, 0)
  ELSE coalesce(t.fare_amount, 0) + coalesce(t.extra, 0) END"""


def _where_borough(borough):
    return "TRUE" if borough is None else f"z.borough = '{borough}'"


def _summary(engine, year, borough=None):
    """Trips, revenue per trip, miles per trip and tip rate, one year."""
    row = metrics.read_sql(engine, f"""
        SELECT
          count(*) FILTER (WHERE t.total_amount > 0) AS trips,
          sum({REVENUE}) AS revenue,  -- all records, so reversals cancel
          sum(t.distance_miles) FILTER (WHERE t.total_amount > 0
              AND t.distance_miles > 0 AND t.distance_miles <= 100) AS miles,
          count(*) FILTER (WHERE t.total_amount > 0
              AND t.distance_miles > 0 AND t.distance_miles <= 100) AS mile_trips,
          sum(t.tip_amount) FILTER (WHERE t.total_amount > 0 AND t.payment_type_id = 1
              AND t.fare_amount > 0) AS tips,
          sum(t.fare_amount) FILTER (WHERE t.total_amount > 0 AND t.payment_type_id = 1
              AND t.fare_amount > 0) AS fares
        FROM trip t LEFT JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE {_period(year)} AND {_where_borough(borough)}
    """).iloc[0]
    return {
        "trips": row["trips"],
        "revenue_per_trip": float(row["revenue"]) / row["trips"],
        "miles_per_trip": float(row["miles"]) / row["mile_trips"],
        "tip_rate": float(row["tips"]) / float(row["fares"]),
    }


def test_distance_rule_matches_metrics():
    # The independent query above spells out the distance rule; keep it in step.
    assert "distance_miles <= 100" in metrics.DISTANCE_RECORD


@pytest.mark.parametrize("borough", [None, "Queens", "Manhattan"])
def test_summary_reconciles(engine, borough):
    df = metrics.borough_map_summary(engine, borough=borough).set_index("year")
    assert list(df.index) == [2023, 2026]
    for year in (2023, 2026):
        expected = _summary(engine, year, borough)
        got = df.loc[year]
        assert got["trips"] == expected["trips"]
        for column in ("revenue_per_trip", "miles_per_trip", "tip_rate"):
            assert got[column] == pytest.approx(expected[column]), (year, column)


def test_summary_all_boroughs_counts_every_trip(engine):
    # "All boroughs" is the whole company: the 2026 trips match the yearly figure.
    df = metrics.borough_map_summary(engine).set_index("year")
    yearly = metrics.yearly_trips(engine).set_index("year")
    assert df.loc[2026, "trips"] == yearly.loc[2026, "trips"]


@pytest.mark.parametrize("borough", [None, "Brooklyn"])
def test_zone_trips_reconcile(engine, borough):
    df = metrics.borough_map_zone_trips(engine, borough=borough)
    independent = metrics.read_sql(engine, f"""
        SELECT z.zone_id, count(*) AS trips
        FROM trip t JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE t.total_amount > 0 AND {_period(2026)} AND {_where_borough(borough)}
          AND z.borough NOT IN ('N/A', 'Unknown', 'EWR')
        GROUP BY z.zone_id
    """).set_index("zone_id")["trips"]
    assert dict(zip(df["zone_id"], df["trips"])) == independent.to_dict()
    if borough:
        assert set(df["borough"]) == {borough}
    # Busiest first.
    assert list(df["trips"]) == sorted(df["trips"], reverse=True)


@pytest.mark.parametrize("borough", ["Manhattan", "Staten Island"])
def test_hourly_by_borough_reconciles(engine, borough):
    df = metrics.trips_per_day_by_hour(engine, borough=borough)
    assert list(df["hour"]) == list(range(24))
    by_hour = metrics.read_sql(engine, f"""
        SELECT date_part('hour', t.pickup_at)::int AS hour, count(*) AS trips
        FROM trip t JOIN zone z ON z.zone_id = t.pickup_zone_id
        WHERE t.total_amount > 0 AND {_period(2026)} AND z.borough = '{borough}'
        GROUP BY 1
    """).set_index("hour")["trips"]
    for _, row in df.iterrows():
        assert row["trips_per_day"] == pytest.approx(by_hour.get(row["hour"], 0) / 273)


def test_borough_outlines_match_zone_table(engine):
    # The map's five boroughs are the zone table's five boroughs, Newark dropped.
    geo = json.loads((ROOT / "dashboard" / "taxi_boroughs.geojson").read_text())
    outlines = sorted(f["properties"]["borough"] for f in geo["features"])
    table = metrics.read_sql(engine, """
        SELECT DISTINCT borough FROM zone
        WHERE borough NOT IN ('N/A', 'Unknown', 'EWR') ORDER BY borough
    """)
    assert outlines == list(table["borough"])
