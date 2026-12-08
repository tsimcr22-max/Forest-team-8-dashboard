"""Issue #16: lower Manhattan against elsewhere, and the fee verdict.

The zone list below is typed out again from spec.md on purpose, so the test
does not share a mistake with dashboard/metrics.py.
"""

import pytest

from dashboard import metrics
from tests.conftest import scalar

LOWER_MANHATTAN = [
    4, 12, 13, 45, 48, 50, 68, 79, 87, 88, 90, 100, 107, 113, 114, 125, 137, 144,
    148, 158, 161, 162, 163, 164, 170, 186, 209, 211, 224, 229, 230, 231, 232,
    233, 234, 246, 249, 261,
]


def _count(engine, year: int, lower: bool) -> int:
    """Independent answer: counted trips Jan-Sep of `year`, by where they end.

    A trip with no drop-off zone is "elsewhere".
    """
    in_list = ", ".join(str(z) for z in LOWER_MANHATTAN)
    test = f"dropoff_zone_id IN ({in_list})"
    cond = test if lower else f"NOT coalesce({test}, false)"
    return scalar(
        engine,
        "SELECT count(*) FROM trip WHERE total_amount > 0 "
        "AND pickup_at >= make_date(:y, 1, 1) AND pickup_at < make_date(:y, 10, 1) "
        f"AND {cond}",
        {"y": year},
    )


def _change(engine, year: int, lower: bool) -> float:
    return (_count(engine, year, lower) / _count(engine, year - 1, lower) - 1) * 100


def test_ac12_lower_manhattan_change_reconciles(engine):
    df = metrics.lower_manhattan_change(engine).set_index(["year", "group"])
    rounded = {
        (y, g): round(df.loc[(y, g), "change_pct"], 1)
        for y in (2024, 2025, 2026)
        for g in ("Lower Manhattan", "Elsewhere")
    }
    assert rounded == {
        (2024, "Lower Manhattan"): -15.7, (2025, "Lower Manhattan"): -10.1,
        (2026, "Lower Manhattan"): -19.1,
        (2024, "Elsewhere"): -16.0, (2025, "Elsewhere"): -10.3,
        (2026, "Elsewhere"): -13.6,
    }
    for y in (2024, 2025, 2026):
        assert df.loc[(y, "Lower Manhattan"), "change_pct"] == pytest.approx(_change(engine, y, True))
        assert df.loc[(y, "Elsewhere"), "change_pct"] == pytest.approx(_change(engine, y, False))
        assert df.loc[(y, "Lower Manhattan"), "trips"] == _count(engine, y, True)
        assert df.loc[(y, "Elsewhere"), "trips"] == _count(engine, y, False)


def test_ac14_gap_and_verdict(engine):
    df = metrics.fee_verdict(engine).set_index("year")
    assert list(df.index) == [2024, 2025, 2026]
    assert {y: round(df.loc[y, "gap_points"], 1) for y in df.index} == {
        2024: 0.3, 2025: 0.2, 2026: -5.4,
    }
    assert df["verdict"].to_dict() == {
        2024: "about the same", 2025: "about the same", 2026: "fell faster",
    }
    # Gap from the unrounded changes, counted separately.
    for y in df.index:
        expected = _change(engine, y, True) - _change(engine, y, False)
        assert df.loc[y, "gap_points"] == pytest.approx(expected)
    assert "does not prove" in metrics.FEE_NOTE


@pytest.mark.parametrize(
    "gap, verdict",
    [(-2.01, "fell faster"), (-2.0, "about the same"), (0.0, "about the same"),
     (2.0, "about the same"), (2.01, "fell less")],
)
def test_verdict_boundaries(gap, verdict):
    assert metrics.verdict_for_gap(gap) == verdict


# ---------------------------------------------------------------------------
# Issue #17: lower Manhattan's share of trips and revenue (AC-13)
# ---------------------------------------------------------------------------

# Revenue typed out again from spec.md: fare plus extra; for Myle (vendor 6),
# total minus tips, tolls, taxes and surcharges. Empty values count as 0.
_REVENUE = """CASE WHEN vendor_id = 6 THEN
    coalesce(total_amount, 0) - coalesce(tip_amount, 0) - coalesce(tolls_amount, 0)
    - coalesce(mta_tax, 0) - coalesce(improvement_surcharge, 0)
    - coalesce(congestion_surcharge, 0) - coalesce(cbd_congestion_fee, 0)
  ELSE coalesce(fare_amount, 0) + coalesce(extra, 0) END"""


def _share(engine, year: int, what: str) -> float:
    """Independent answer: lower Manhattan's share, Jan-Sep of `year`.

    Trips: counted trips. Revenue: all records, Myle estimate included.
    """
    in_list = ", ".join(str(z) for z in LOWER_MANHATTAN)
    if what == "trips":
        value, where = "1", "total_amount > 0 AND "
    else:
        value, where = _REVENUE, ""
    return scalar(
        engine,
        f"SELECT 100.0 * sum(CASE WHEN dropoff_zone_id IN ({in_list}) THEN {value} ELSE 0 END)"
        f" / sum({value}) FROM trip WHERE {where}"
        "pickup_at >= make_date(:y, 1, 1) AND pickup_at < make_date(:y, 10, 1)",
        {"y": year},
    )


def test_ac13_shares_reconcile(engine):
    df = metrics.lower_manhattan_share(engine).set_index("year")
    assert list(df.index) == [2024, 2026]
    assert {y: round(df.loc[y, "trips_share_pct"], 1) for y in df.index} == {2024: 9.0, 2026: 8.5}
    assert {y: round(df.loc[y, "revenue_share_pct"], 1) for y in df.index} == {2024: 14.8, 2026: 14.2}
    for y in (2024, 2026):
        assert df.loc[y, "trips_share_pct"] == pytest.approx(float(_share(engine, y, "trips")))
        assert df.loc[y, "revenue_share_pct"] == pytest.approx(float(_share(engine, y, "revenue")))
