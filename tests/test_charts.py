"""The house style holds: the chart helpers draw what design.md promises.

These run without the database. They guard the rules every view relies on,
so a change to dashboard/charts.py that breaks one shows up here first.
"""

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard import charts

REGIONS = pd.DataFrame(
    {"region": ["North", "South", "East", "West"], "sales": [80.0, 830.0, 380.0, 260.0]}
)


def test_numbers_are_written_the_house_way():
    assert charts.fmt(1234.4, "money") == "$1,234"
    assert charts.fmt(5.65, "money") == "$5.65"  # small amounts keep their cents
    assert charts.fmt(1234, "count") == "1,234"
    assert charts.fmt(0.1234, "percent") == "12.3%"


def test_ranked_bar_puts_the_largest_on_top_in_the_accent():
    fig = charts.ranked_bar(REGIONS, "region", "sales")
    bar = fig.data[0]
    assert fig.layout.yaxis.categoryorder == "total ascending"  # largest drawn on top
    assert list(bar.y) == ["South", "East", "West", "North"]
    assert list(bar.marker.color) == [charts.ACCENT] + [charts.NEUTRAL] * 3


def test_ranked_bar_can_highlight_another_item():
    fig = charts.ranked_bar(REGIONS, "region", "sales", highlight="North")
    colors = dict(zip(fig.data[0].y, fig.data[0].marker.color))
    assert colors["North"] == charts.ACCENT
    assert colors["South"] == charts.NEUTRAL


def test_ranked_bar_keeps_only_the_top_items():
    fig = charts.ranked_bar(REGIONS, "region", "sales", top=2)
    assert list(fig.data[0].y) == ["South", "East"]


def drawn_order(spec: dict) -> list[str]:
    """A ranked bar chart's labels as the viewer reads them, top to bottom.

    spec is the chart as JSON ({"data": ..., "layout": ...}). Plotly draws the
    first category at the bottom of a horizontal bar chart.
    """
    from tests.test_screen_ridership import numbers

    bars, yaxis = spec["data"][0], spec["layout"].get("yaxis", {})
    labels, sizes = numbers(bars["y"]), numbers(bars["x"])
    how = yaxis.get("categoryorder", "trace")
    if how == "array":
        return list(reversed(yaxis["categoryarray"]))
    if how == "total ascending":
        return [name for name, _ in sorted(zip(labels, sizes), key=lambda p: -p[1])]
    return list(reversed(labels))


def test_ac15_ranked_bar_keeps_a_given_order():
    import json

    order = ["West", "South", "North", "East"]  # not the order of sales
    fig = charts.ranked_bar(REGIONS, "region", "sales", order=order)
    assert drawn_order(json.loads(fig.to_json())) == order


def test_trend_line_labels_the_latest_value():
    months = pd.DataFrame(
        {"month": pd.to_datetime(["2026-02-01", "2026-01-01"]), "orders": [120, 100]}
    )
    fig = charts.trend_line(months, "month", "orders", kind="count")
    assert fig.layout.annotations[0].text == "120"


def test_kpi_row_shows_each_tile_with_its_comparison():
    def page():
        from dashboard import charts

        charts.kpi_row(
            [
                {"label": "Revenue", "value": 2328.6, "kind": "money", "delta": 12.9, "versus": "vs last year"},
                {"label": "Customers", "value": 59, "kind": "count"},
            ]
        )

    app = AppTest.from_function(page).run()
    assert [m.value for m in app.metric] == ["$2,329", "59"]
    assert app.metric[0].delta == "+$13 vs last year"


def test_kpi_row_writes_a_unit_after_the_value():
    def page():
        from dashboard import charts

        charts.kpi_row(
            [
                {"label": "Not worth the effort", "value": 2, "kind": "count", "unit": "hours"},
                {"label": "Busiest hour", "value": 108.66, "kind": "rate", "unit": "trips/day"},
                {"label": "Customers", "value": 59, "kind": "count"},
            ]
        )

    app = AppTest.from_function(page).run()
    assert [m.value for m in app.metric] == ["2 hours", "108.7 trips/day", "59"]


def test_averages_and_points_have_their_own_formats():
    assert charts.fmt(1600.6, "rate") == "1,600.6"
    assert charts.fmt(-5.44, "points") == "-5.4 points"


def test_trend_line_labels_the_peak_or_every_point():
    hours = pd.DataFrame({"hour": [0, 1, 2], "trips": [10.0, 108.7, 58.0]})
    peak = charts.trend_line(hours, "hour", "trips", kind="rate", label="peak")
    assert [a.text for a in peak.layout.annotations] == ["108.7"]
    every = charts.trend_line(hours, "hour", "trips", kind="rate", label="all")
    assert [a.text for a in every.layout.annotations] == ["10.0", "108.7", "58.0"]


def test_ranked_bar_leaves_room_for_negative_labels():
    changes = pd.DataFrame({"place": ["A", "B"], "change": [0.345, -0.231]})
    fig = charts.ranked_bar(changes, "place", "change", kind="percent")
    assert fig.layout.xaxis.range[0] < -0.231
    assert "+.1%" in fig.data[0].texttemplate


def test_borough_map_titles_all_five_boroughs_and_marks_the_choice():
    from dashboard.charts import borough_svg

    drawing = borough_svg("Queens")
    for name in ["Bronx", "Brooklyn", "Manhattan", "Queens", "Staten Island"]:
        assert f">{name}</text>" in drawing
    assert drawing.count("boro chosen") == 1
    assert 'class="boro chosen" data-name="Queens"' in drawing
