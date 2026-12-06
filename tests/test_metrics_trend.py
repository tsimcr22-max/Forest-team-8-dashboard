"""Issue #9: the shared rules and the yearly trip counts (Ridership trend).

Each figure is checked two ways: against the numbers the spec's acceptance
criteria give, and against an independent SQL answer written here.
"""

import pytest

from dashboard import metrics
from tests.conftest import scalar


def test_ac1_trips_by_year_reconcile(engine):
    df = metrics.yearly_trips(engine).set_index("year")
    assert list(df.index) == [2023, 2024, 2025, 2026]
    assert df["trips"].to_dict() == {
        2023: 590_169, 2024: 495_706, 2025: 444_532, 2026: 381_870,
    }
    for year in df.index:
        independent = scalar(
            engine,
            "SELECT count(*) FROM trip WHERE total_amount > 0 "
            "AND pickup_at >= make_date(:y, 1, 1) AND pickup_at < make_date(:y, 10, 1)",
            {"y": int(year)},
        )
        assert df.loc[year, "trips"] == independent


def test_ac2_yearly_change_reconciles(engine):
    df = metrics.yearly_trips(engine).set_index("year")
    assert pd_isna(df.loc[2023, "change_pct"])
    assert {y: round(df.loc[y, "change_pct"], 1) for y in (2024, 2025, 2026)} == {
        2024: -16.0, 2025: -10.3, 2026: -14.1,
    }
    assert round(df.loc[2026, "change_vs_2023_pct"], 1) == -35.3
    # Independent answer: straight from the counts.
    t = df["trips"]
    assert df.loc[2025, "change_pct"] == pytest.approx((t[2025] / t[2024] - 1) * 100)
    assert df.loc[2026, "change_vs_2023_pct"] == pytest.approx((t[2026] / t[2023] - 1) * 100)


def test_revenue_includes_myle_estimate(engine):
    df = metrics.yearly_revenue(engine).set_index("year")
    assert list(df.index) == [2023, 2024, 2025, 2026]
    for year in df.index:
        window = "pickup_at >= make_date(:y, 1, 1) AND pickup_at < make_date(:y, 10, 1)"
        others = scalar(
            engine,
            "SELECT coalesce(sum(coalesce(fare_amount, 0) + coalesce(extra, 0)), 0) "
            f"FROM trip WHERE vendor_id IS DISTINCT FROM 6 AND {window}",
            {"y": int(year)},
        )
        myle = scalar(
            engine,
            "SELECT coalesce(sum(coalesce(total_amount, 0)), 0)"
            " - coalesce(sum(coalesce(tip_amount, 0)), 0)"
            " - coalesce(sum(coalesce(tolls_amount, 0)), 0)"
            " - coalesce(sum(coalesce(mta_tax, 0)), 0)"
            " - coalesce(sum(coalesce(improvement_surcharge, 0)), 0)"
            " - coalesce(sum(coalesce(congestion_surcharge, 0)), 0)"
            " - coalesce(sum(coalesce(cbd_congestion_fee, 0)), 0) "
            f"FROM trip WHERE vendor_id = 6 AND {window}",
            {"y": int(year)},
        )
        assert float(df.loc[year, "revenue"]) == pytest.approx(float(others + myle), abs=0.01)
        assert float(df.loc[year, "myle_estimate"]) == pytest.approx(float(myle), abs=0.01)
    # The estimate is really in there: Myle adds revenue in at least one year.
    assert (df["myle_estimate"] > 0).any()


def test_every_year_change_matches_separate_database_count(engine):
    """Fix 1: each year's change, and the change against 2023, from fresh counts."""
    df = metrics.yearly_trips(engine).set_index("year")
    counts = {
        y: scalar(
            engine,
            "SELECT count(*) FROM trip WHERE total_amount > 0 "
            "AND pickup_at >= make_date(:y, 1, 1) AND pickup_at < make_date(:y, 10, 1)",
            {"y": y},
        )
        for y in (2023, 2024, 2025, 2026)
    }
    for y in (2024, 2025, 2026):
        assert df.loc[y, "change_pct"] == pytest.approx((counts[y] / counts[y - 1] - 1) * 100)
        assert df.loc[y, "change_vs_2023_pct"] == pytest.approx((counts[y] / counts[2023] - 1) * 100)
    assert df.loc[2023, "change_vs_2023_pct"] == pytest.approx(0.0)


def _capture_sql(monkeypatch, frame):
    """Replace the database call; remember the SQL sent and hand back `frame`."""
    sent = []

    def fake(engine, sql, params=None):
        sent.append(sql)
        return frame.copy()

    monkeypatch.setattr(metrics, "read_sql", fake)
    return sent


def test_queries_limited_to_2023_through_2026(monkeypatch):
    """Fix 2: both queries name the year range, so stray years never get in."""
    import pandas as pd

    sent = _capture_sql(monkeypatch, pd.DataFrame({"year": [2023], "trips": [1]}))
    metrics.yearly_trips(None)
    sent_rev = _capture_sql(
        monkeypatch, pd.DataFrame({"year": [2023], "revenue": [1.0], "myle_estimate": [0.0]})
    )
    metrics.yearly_revenue(None)
    for sql in sent + sent_rev:
        flat = " ".join(sql.split())
        assert "BETWEEN 2023 AND 2026" in flat


def test_change_vs_2023_uses_the_2023_row_by_name(monkeypatch):
    """Fix 2: a stray earlier year must not become the baseline."""
    import pandas as pd

    frame = pd.DataFrame({"year": [2022, 2023, 2024], "trips": [999, 100, 50]})
    _capture_sql(monkeypatch, frame)
    df = metrics.yearly_trips(None).set_index("year")
    assert df.loc[2024, "change_vs_2023_pct"] == pytest.approx(-50.0)
    assert df.loc[2023, "change_vs_2023_pct"] == pytest.approx(0.0)


def test_no_data_returns_empty_table_not_a_crash(monkeypatch):
    """Fix 3: an empty query result gives an empty table with the same columns."""
    import pandas as pd

    _capture_sql(monkeypatch, pd.DataFrame({"year": [], "trips": []}))
    df = metrics.yearly_trips(None)
    assert df.empty
    assert list(df.columns) == ["year", "trips", "change_pct", "change_vs_2023_pct"]


def _month_count(engine, year: int, month: int) -> int:
    """Independent answer: counted trips picked up in one calendar month."""
    return scalar(
        engine,
        "SELECT count(*) FROM trip WHERE total_amount > 0 "
        "AND pickup_at >= make_date(:y, :m, 1) "
        "AND pickup_at < make_date(:y, :m, 1) + interval '1 month'",
        {"y": year, "m": month},
    )


def _independent_change(engine, year: int, month: int) -> float:
    now = _month_count(engine, year, month)
    before = _month_count(engine, year - 1, month)
    return (now / before - 1) * 100


def test_ac3_monthly_change_reconciles(engine):
    df = metrics.monthly_yoy_change(engine)
    assert len(df) == 33
    assert (df["year"].iloc[0], df["month"].iloc[0]) == (2024, 1)
    assert (df["year"].iloc[-1], df["month"].iloc[-1]) == (2026, 9)
    last = df.iloc[-1]
    assert round(last["change_pct"], 1) == -4.7
    # Every month against a separate count, not just the last one.
    for row in df.itertuples():
        assert row.change_pct == pytest.approx(
            _independent_change(engine, int(row.year), int(row.month))
        )


def test_ac4_speeding_up_test(engine):
    r = metrics.speeding_up_test(engine).iloc[0]
    assert round(r["latest_avg_pct"], 1) == -10.4
    assert round(r["prior_avg_pct"], 1) == -14.9
    assert r["label"] == "not speeding up"
    # Independent answer: simple averages of separately counted months.
    latest = [_independent_change(engine, 2026, m) for m in (7, 8, 9)]
    prior = [_independent_change(engine, 2026, m) for m in (4, 5, 6)]
    assert r["latest_avg_pct"] == pytest.approx(sum(latest) / 3)
    assert r["prior_avg_pct"] == pytest.approx(sum(prior) / 3)
    assert r["difference_pct"] == pytest.approx(sum(latest) / 3 - sum(prior) / 3)


def pd_isna(value) -> bool:
    import pandas as pd

    return bool(pd.isna(value))
