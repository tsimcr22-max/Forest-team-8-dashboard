"""Every headline, number tile, and chart on the dashboard, in one house style.

design.md states the style rules in words; this module is where they live in
code. Views call these helpers instead of drawing charts directly, so a view
built by any teammate, in any session, looks like the rest of the dashboard.
To change the look, change the rule in design.md and the matching line here
(and the theme in .streamlit/config.toml), never one view at a time.
In Make it yours the look is the team's to change: change it here and in
design.md in the same commit.

Number kinds: "money" ($1,234, or $5.65 under $10), "count" (1,234),
"rate" (108.7, an average such as trips a day), "percent" (12.3%, from a
fraction such as 0.123), "points" (-5.4 points, a difference between two
percentages, given in points).
"""

import base64
import html
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# The accent marks what the headline is about; everything else is neutral.
# Red is kept for a loss or a miss. The accent matches primaryColor in
# .streamlit/config.toml.
ACCENT = "#1B4A9C"
NEUTRAL = "#B4BAC1"
NEGATIVE = "#B23B3B"
TEXT = "#1F2933"

# The Streetfare brand (Make it yours, #25): taxi yellow and night navy frame
# the page (sidebar, checker stripe, cover). Yellow is never text on white,
# and never carries data; charts keep the accent, neutral and red above.
TAXI_YELLOW = "#F7B500"
NIGHT_NAVY = "#14213D"
ACCENT_TINT = "#DDE5F3"
CHECKER = (f"repeating-conic-gradient({NIGHT_NAVY} 0 25%, {TAXI_YELLOW} 0 50%) "
           "0 0 / 12px 12px")

# d3 formats for chart labels, Python formats for headline numbers. Money
# under $10 keeps its cents: a $5.65 average order must not read as $6.
_D3 = {"money": "$,.0f", "count": ",.0f", "rate": ",.1f", "percent": ".1%", "points": ",.1f",
       "cents": "$,.2f"}
_PY = {"money": "${:,.0f}", "count": "{:,.0f}", "rate": "{:,.1f}", "percent": "{:.1%}",
       "points": "{:,.1f} points", "cents": "${:,.2f}"}


def _kind(kind: str, largest: float) -> str:
    return "cents" if kind == "money" and abs(largest) < 10 else kind


def fmt(value, kind: str) -> str:
    """One number written the house way, for headlines and captions."""
    return _PY[_kind(kind, float(value))].format(float(value))


def headline(takeaway: str, note: str = "") -> None:
    """A section's headline: the takeaway as a sentence, then what it measures.

    takeaway: the answer, with its number ("The South earns 35% of sales").
    note: the metric, its period, and its filters, from the spec.
    """
    st.subheader(takeaway)
    if note:
        st.caption(note)


def kpi_row(tiles: list[dict]) -> None:
    """A row of headline numbers, each against a comparison.

    Each tile is {"label", "value", "kind"} plus, optionally, "delta" (the
    change against the comparison, written to the same precision as the
    value), "delta_kind" (when the change is another kind, such as "points"
    between two percentages), "versus" (what it is compared with, such as "vs
    last year"), "signed" (True writes a plus on a gain) and "unit" (words
    written after the value, such as "hours" or "trips/day"). Kind "text"
    shows the value as written ("5 a.m. and 6 a.m."), for a tile that names
    things instead of counting them.
    """
    for column, tile in zip(st.columns(len(tiles)), tiles):
        delta = None
        if tile.get("delta") is not None:
            sign = "+" if float(tile["delta"]) >= 0 else "-"
            precision = tile.get("delta_kind") or _kind(tile["kind"], float(tile["value"]))
            delta = sign + _PY[precision].format(abs(float(tile["delta"])))
            if tile.get("versus"):
                delta += f" {tile['versus']}"
        unit = f" {tile['unit']}" if tile.get("unit") else ""
        if tile["kind"] == "text":
            column.metric(tile["label"], str(tile["value"]) + unit, delta, delta_color="off")
            continue
        plus = "+" if tile.get("signed") and float(tile["value"]) > 0 else ""
        # Gray comparisons: the house colors have no green, and the sign says the direction.
        column.metric(tile["label"], plus + fmt(tile["value"], tile["kind"]) + unit, delta,
                      delta_color="off")


def ranked_bar(
    df: pd.DataFrame,
    label: str,
    value: str,
    kind: str = "money",
    highlight: str | list[str] | None = None,
    top: int = 10,
    order: list[str] | None = None,
) -> go.Figure:
    """Items ranked by size: horizontal bars, largest at the top.

    The highlighted item (the largest, unless named; a list for a tie) gets the accent color;
    the rest stay neutral. Each bar carries its value, so the chart needs no
    axis numbers or gridlines. When some percentages are negative, gains carry
    a plus, and the chart leaves room on the left for the labels.

    order: the items to show, top to bottom, in place of ranking by this chart's own
    values, so a chart beside another can keep that chart's rows (Issue #53). It must
    name items that are in df, each once, and it overrides top: every item named is drawn.
    """
    if order is None:
        data = df.nlargest(top, value)
    else:
        data = df.set_index(label).loc[order].reset_index()
    focus = highlight if highlight is not None else data.loc[data[value].idxmax(), label]
    focus = [focus] if isinstance(focus, str) else list(focus)
    colors = [ACCENT if item in focus else NEUTRAL for item in data[label]]
    d3 = _D3[_kind(kind, data[value].abs().max())]
    low, high = min(0, data[value].min()), max(0, data[value].max())
    if low < 0 and kind == "percent":
        d3 = "+" + d3
    fig = px.bar(data, x=value, y=label, orientation="h")
    fig.update_traces(
        marker_color=colors,
        texttemplate=f"%{{x:{d3}}}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate=f"%{{y}}: %{{x:{d3}}}<extra></extra>",
    )
    if order is None:
        fig.update_yaxes(categoryorder="total ascending", title=None)
    else:  # Plotly draws the first category at the bottom, so the list goes in reversed.
        fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(order)), title=None)
    fig.update_xaxes(visible=False, rangemode="tozero")
    if low < 0:
        # Dollar and count labels run longer than percentages.
        pad = (0.12 if kind == "percent" else 0.3) * (high - low)
        fig.update_xaxes(range=[low - pad, high + (pad if high > 0 else 0)])
    return _house(fig, height=max(240, 34 * len(data) + 60))


def trend_line(
    df: pd.DataFrame, date: str, value: str, kind: str = "money", label: str = "last",
    zero_line: bool = False,
) -> go.Figure:
    """Change over time: one line in the accent color.

    label: which values are written on the line: "last" (the latest), "peak"
    (the highest), or "all" (every point, for a handful of points).
    zero_line: stretch the scale to include 0 and draw a gray line across at 0,
    so a reader sees at once which side of zero every point sits on.
    """
    data = df.sort_values(date)
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.line(data, x=date, y=value)
    fig.update_traces(
        line={"color": ACCENT, "width": 3},
        hovertemplate=f"%{{x}}: %{{y:{d3}}}<extra></extra>",
    )
    end = len(data) - 1
    marked = {"last": [end], "peak": [int(data[value].to_numpy().argmax())],
              "all": range(len(data))}[label]
    for i in marked:
        point = data.iloc[i]
        place = ({"xanchor": "left", "xshift": 8} if i == end
                 else {"xanchor": "center" if label == "peak" and i else "left", "yshift": 14})
        fig.add_annotation(
            x=point[date], y=point[value], text=fmt(point[value], kind),
            showarrow=False, font={"color": ACCENT, "size": 14}, **place,
        )
    fig.update_xaxes(title=None, showgrid=False)
    axis = ",.1~f" if kind == "rate" else d3  # 100, not 100.0, on the axis
    fig.update_yaxes(title=None, tickformat=axis, gridcolor="#ECEEF1")
    if zero_line:
        fig.update_yaxes(rangemode="tozero")
        fig.add_hline(y=0, line={"color": MUTED, "width": 1})
    fig = _house(fig, height=320)
    if label != "last":
        fig.update_layout(margin_t=30)  # room for a label above the highest point
    return fig


def show(fig: go.Figure) -> None:
    """Put a chart on the page, full width, without the toolbar."""
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def nothing_to_show(what: str = "these filters", note: str = "") -> None:
    """The note shown when a filter leaves no rows.

    note: replaces the standard wording when an empty list is itself the answer.
    """
    st.info(note or f"No data for {what}. Widen the filters to see results.")


def _house(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 10, "r": 90, "t": 20, "b": 10},
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": TEXT, "size": 14},
        showlegend=False,
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def screen_selector_style():
    """The Streetfare frame: navy sidebar with the wordmark, screens as cab-yellow
    choices, and a checker stripe along the top of every page."""
    st.html(f"""<style>
    [data-testid="stSidebar"] [data-testid="stElementContainer"]:has([role="radiogroup"]),
    [data-testid="stSidebar"] .stRadio,
    [data-testid="stSidebar"] .stRadio > div {{ width: 100% !important; }}
    [data-testid="stSidebar"] [role="radiogroup"] {{
        gap: 0.55rem; width: 100%; align-items: stretch;
        padding: 0 0.35rem; box-sizing: border-box;
    }}
    /* hide the round dot: the part of each choice that holds no text */
    [data-testid="stSidebar"] [role="radiogroup"] label div:not(:has(p)) {{ display: none; }}
    [data-testid="stSidebar"] [role="radiogroup"] label {{
        width: 100%; box-sizing: border-box; margin: 0;
        padding: 0.8rem 0.9rem; cursor: pointer;
        background: transparent; border: 1px solid #3A4A6B; border-radius: 6px;
        transition: transform 0.15s ease, background 0.15s ease;
    }}
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {{
        transform: scale(1.03); background: #22345C;
    }}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{
        border: 2px solid {TAXI_YELLOW}; background: {TAXI_YELLOW};
    }}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {{ color: {NIGHT_NAVY}; }}
    [data-testid="stSidebar"] [role="radiogroup"] label p {{
        font-weight: 700; font-size: 1.05rem; line-height: 1.25; white-space: normal;
    }}
    /* Number tiles: long labels and values wrap instead of ending in "..." */
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] *,
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] *,
    [data-testid="stMetricDelta"], [data-testid="stMetricDelta"] * {{
        white-space: normal !important; overflow: visible !important;
        text-overflow: clip !important; overflow-wrap: anywhere;
    }}
    [data-testid="stMetricLabel"] p {{ font-size: 0.95rem; line-height: 1.3; }}
    [data-testid="stMetricValue"] {{ font-size: 1.75rem; line-height: 1.15; }}
    /* Headlines wrap cleanly and keep a little air under them */
    [data-testid="stMainBlockContainer"] h1 {{ line-height: 1.15; overflow-wrap: break-word; }}
    [data-testid="stMainBlockContainer"] h3 {{ line-height: 1.3; overflow-wrap: break-word;
        padding-bottom: 0.2rem; }}
    [data-testid="stHeader"]::after {{
        content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 12px;
        background: {CHECKER};
    }}
    </style>""")
    st.sidebar.html(f"""
    <div style="padding: 0.2rem 0 1rem 0;">
      <div style="height: 12px; background: {CHECKER}; margin-bottom: 0.7rem;"></div>
      <div style="font-size: clamp(1.3rem, 2.1vw, 1.9rem); font-weight: 700; letter-spacing: 0.05em;
                  color: #FFFFFF; line-height: 1.1; white-space: nowrap;">STREET<span style="color: {TAXI_YELLOW};">FARE</span></div>
      <div style="font-size: 0.95rem; color: #C9D1E0; margin-top: 0.35rem;">
        Cabs · Ridership review, 2023–2026</div>
    </div>""")


# Where each borough's title sits on the map (longitude, latitude).
BOROUGH_LABELS = {
    "Bronx": (-73.865, 40.852), "Brooklyn": (-73.950, 40.645),
    "Manhattan": (-73.985, 40.780), "Queens": (-73.815, 40.710),
    "Staten Island": (-74.150, 40.580),
}


def borough_svg(selected=None):
    """The five boroughs as a titled drawing; the selected one is marked."""
    shapes = json.loads((Path(__file__).parent / "boroughs.geojson").read_text())
    squeeze = 0.758  # cos(40.7 degrees): keeps New York's proportions true

    def point(lon, lat):
        return (lon + 74.27) * squeeze * 1000, (40.93 - lat) * 1000

    areas, titles = [], []
    for feature in shapes["features"]:
        name = feature["properties"]["boroname"]
        path = "".join(
            "M" + "L".join("{:.1f},{:.1f}".format(*point(*p)) for p in polygon[0]) + "Z"
            for polygon in feature["geometry"]["coordinates"])
        x, y = point(*BOROUGH_LABELS[name])
        chosen = " chosen" if name == selected else ""
        areas.append(f'<g class="boro{chosen}" data-name="{name}" tabindex="0" role="button">'
                     f'<path d="{path}"/><text x="{x:.1f}" y="{y:.1f}">{name}</text></g>')
    return f'<svg viewBox="-20 -20 480 470" width="100%">{"".join(areas)}</svg>'


_MAP_CSS = """
.frame { background: #FFFFFF; border: 1px solid #CBD2D9; border-radius: 6px; padding: 0.6rem; }
svg { display: block; width: 100%; height: 440px; overflow: hidden; }
.boro { cursor: pointer; outline: none; transform-box: fill-box; transform-origin: center;
        transition: transform 0.15s ease; }
.boro path { fill: #CBD2D9; stroke: #FFFFFF; stroke-width: 1.5; vector-effect: non-scaling-stroke;
             transition: fill 0.15s ease; }
.boro text { font-weight: 700; fill: #000000; text-anchor: middle; pointer-events: none; }
.boro.chosen path { fill: #1B4A9C; }
.boro:hover, .boro:focus-visible { transform: scale(1.05); }
.boro:hover path, .boro:focus-visible path { fill: #7FA8D6; }
.boro:hover text, .boro:focus-visible text { fill: #000000; }
/* Last, so it also holds on hover: a white edge keeps the name readable past the borough's shape. */
.boro.chosen text { fill: #14213D; stroke: #FFFFFF; stroke-width: 0.33em; stroke-linejoin: round;
                    paint-order: stroke; }
"""

_MAP_JS = """
const FULL = [-20, -20, 480, 470];

export default function ({ data, parentElement, setStateValue }) {
    let frame = parentElement.querySelector(".frame");
    if (!frame) {
        frame = document.createElement("div");
        frame.className = "frame";
        parentElement.appendChild(frame);
    }
    frame.innerHTML = data.svg;
    const svg = frame.querySelector("svg");

    // The view that frames one borough, with a little room around it.
    const around = (area) => {
        const box = area.querySelector("path").getBBox();
        const pad = Math.max(box.width, box.height) * 0.08;
        return [box.x - pad, box.y - pad, box.width + 2 * pad, box.height + 2 * pad];
    };
    // Draws a view, keeping the titles the same size on screen at any zoom.
    const draw = (view) => {
        frame.view = view;
        svg.setAttribute("viewBox", view.join(" "));
        const unit = Math.max(view[2] / (svg.clientWidth || 700), view[3] / 440);
        svg.querySelectorAll("text").forEach((t) => (t.style.fontSize = 15 * unit + "px"));
    };
    const zoom = (target, done) => {
        cancelAnimationFrame(frame.timer);
        const from = frame.view || FULL;
        const start = performance.now();
        const step = (now) => {
            const t = Math.min(Math.max((now - start) / 700, 0), 1);
            const ease = t * t * (3 - 2 * t);
            draw(from.map((v, i) => v + (target[i] - v) * ease));
            if (t < 1) frame.timer = requestAnimationFrame(step);
            else if (done) done();
        };
        frame.timer = requestAnimationFrame(step);
    };

    draw(frame.view || FULL);
    const chosen = svg.querySelector(".boro.chosen");
    zoom(chosen ? around(chosen) : FULL);

    svg.querySelectorAll(".boro").forEach((area) => {
        const choose = () => {
            svg.querySelectorAll(".boro").forEach((b) => b.classList.toggle("chosen", b === area));
            zoom(around(area), () => setStateValue("borough", area.dataset.name));
        };
        area.onclick = choose;
        area.onkeydown = (e) => { if (e.key === "Enter") choose(); };
    });
}
"""


def borough_filter():
    """A map on the screen that zooms into the clicked borough. Returns the choice."""
    key = "borough_map"
    selected = st.session_state.get(key, {}).get("borough")
    component = st.components.v2.component("borough_map", css=_MAP_CSS, js=_MAP_JS)
    st.html("""<style>
    .st-key-show_all_boroughs button { padding: 0.7rem 1.4rem; }
    .st-key-show_all_boroughs button p { font-size: 1.15rem; font-weight: 700; }
    </style>""")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(f"Showing {selected or 'all boroughs'}. Click a borough to zoom in.",
                   width="content")
        if selected:
            st.button("Show all boroughs", key="show_all_boroughs",
                      on_click=_clear_borough, args=(key,))
    component(key=key, data={"svg": borough_svg(selected)},
              default={"borough": None}, on_borough_change=lambda: None)
    return selected or "All boroughs"


def _clear_borough(key):
    del st.session_state[key]


def hero_number(eyebrow: str, value: str, meaning: str, detail: str = "", loss: bool = False) -> None:
    """The cover's one big number, with what it means written under it.

    eyebrow: a small line above (who and what this is about).
    value: the number, already written the house way ("-35.3%").
    meaning: the sentence that says what the number is.
    detail: the figures it comes from, in small type.
    loss: True draws the number in the loss red.
    """
    color = NEGATIVE if loss else ACCENT
    st.markdown(
        f"""
<div style="padding: 2.5rem 0 1.5rem 0;">
  <div style="font-size: 0.95rem; letter-spacing: 0.12em; text-transform: uppercase;
              color: #5F6B76;">{html.escape(eyebrow)}</div>
  <div style="font-size: clamp(4rem, 12vw, 10rem); font-weight: 700; line-height: 1.05; white-space: nowrap;
              color: {color}; margin: 0.4rem 0 0.6rem 0;">{html.escape(value)}</div>
  <div style="font-size: clamp(1.2rem, 2vw, 1.6rem); font-weight: 500; line-height: 1.35; color: {TEXT};">{html.escape(meaning)}</div>
  <div style="font-size: 1rem; color: #5F6B76; margin-top: 0.4rem;">{html.escape(detail)}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def brief_card(title: str, text: str) -> None:
    """A stakeholder brief shown word for word, line breaks kept, in a framed card.

    Drawn with st.html, not st.markdown: Markdown ends an HTML block at a blank
    line, which dropped the blank line after the subject line.
    """
    st.markdown(f"#### {title}")
    st.html(
        f"""<div style="background: #F4F6F8; border-left: 4px solid {ACCENT};
            padding: 1.2rem 1.5rem; white-space: pre-wrap; font-size: 1rem;
            line-height: 1.55; color: {TEXT};">{html.escape(text.strip())}</div>"""
    )




def _taxi_picture() -> str:
    """The cab, drawn as an SVG and packed into an image (st.html removes bare SVG)."""
    svg = f"""<svg width="150" height="62" viewBox="0 0 150 62" xmlns="http://www.w3.org/2000/svg">
        <rect x="0" y="40" width="30" height="3" rx="1.5" fill="#CBD2D9"/>
        <rect x="-10" y="48" width="22" height="3" rx="1.5" fill="#CBD2D9"/>
        <rect x="62" y="6" width="26" height="9" rx="2" fill="{TEXT}"/>
        <text x="75" y="13.5" font-size="7" font-weight="700" fill="{TAXI_YELLOW}"
              text-anchor="middle" font-family="sans-serif">TAXI</text>
        <path d="M44 28 L56 15 H98 L114 28 Z" fill="{TAXI_YELLOW}"/>
        <path d="M60 18 H75 V27 H50 Z M79 18 H96 L107 27 H79 Z" fill="#DCEBFA"/>
        <rect x="26" y="27" width="110" height="20" rx="6" fill="{TAXI_YELLOW}"/>
        <rect x="30" y="35" width="102" height="4" fill="{TEXT}" opacity="0.85"/>
        <rect x="132" y="30" width="5" height="5" rx="1" fill="#FFF3C4"/>
        <circle cx="52" cy="49" r="8" fill="{TEXT}"/><circle cx="52" cy="49" r="3" fill="#B4BAC1"/>
        <circle cx="112" cy="49" r="8" fill="{TEXT}"/><circle cx="112" cy="49" r="3" fill="#B4BAC1"/>
      </svg>"""
    return base64.b64encode(svg.encode("utf-8")).decode("ascii")


def taxi_drive_by(run: int) -> None:
    """A yellow cab drives across the top of the page, once, then is gone.

    run: a number that changes on every screen change, so the page redraws
    the cab and its drive plays again. It is decoration only: it carries no
    data, never covers a click, and stays still for viewers who ask their
    computer for less motion.
    """
    # The motion goes in its own style block (a block with only styles is kept
    # as written); the cab carries its placement on itself, so a cleaned-up
    # copy of the page still draws it.
    st.html("""<style>
    @keyframes taxi-drive {
        0%   { transform: translateX(-180px); opacity: 1; }
        85%  { opacity: 1; }
        100% { transform: translateX(calc(100vw + 40px)); opacity: 0; }
    }
    @media (prefers-reduced-motion: reduce) { .taxi-drive-by { display: none !important; } }
    </style>""")
    st.html(f"""
    <div class="taxi-drive-by" id="taxi-{run}" aria-hidden="true"
         style="position: fixed; top: 4rem; left: 0; z-index: 999990; pointer-events: none;
                transform: translateX(-180px); animation: taxi-drive 1.4s ease-in-out forwards;">
      <img src="data:image/svg+xml;base64,{_taxi_picture()}" width="150" height="62" alt="">
    </div>""")


def finding_card(title: str, sections: list[tuple[str, list[str]]], tone: str = "accent") -> None:
    """One card of findings: a title, then short labeled lists of items.

    sections: (label, items) pairs, each item a line already written the
    house way ("West Concourse  +34.5%"). tone: "accent" (held up), "loss"
    (lost), or "neutral" (below the company figure); it colors the card's
    edge only, and the title says what the card means.
    """
    edge = {"accent": ACCENT, "loss": NEGATIVE, "neutral": NEUTRAL}[tone]
    body = "".join(
        f'<div style="font-size: 0.85rem; letter-spacing: 0.08em; text-transform: uppercase;'
        f' color: #5F6B76; margin-top: 0.9rem;">{html.escape(label)}</div>'
        + "".join(f'<div style="font-size: 1rem; line-height: 1.35; margin-top: 0.3rem; overflow-wrap: anywhere;">{html.escape(item)}</div>'
                  for item in items)
        for label, items in sections
    )
    st.markdown(
        f"""<div style="border-top: 6px solid {edge}; background: #F4F6F8; padding: 1rem 1.2rem 1.2rem;
            min-height: 100%; color: {TEXT};">
            <div style="font-size: 1.2rem; font-weight: 700; line-height: 1.3;">{html.escape(title)}</div>{body}</div>""",
        unsafe_allow_html=True,
    )


def scroll_to_top(run: int) -> None:
    """Take the viewer to the top of the page, once, when they change screen.

    Streamlit keeps the scroll position between screens; this short script
    puts it back to the top. run: changes on every screen change, so the
    script runs again each time.
    """
    # The script is fixed text (only `run`, a whole number, goes in), never
    # anything a viewer typed, so it is safe to let it run.
    st.html(f"""<script data-run="{int(run)}">
    (function () {{
        const places = [document.querySelector('[data-testid="stMain"]'),
                        document.querySelector('[data-testid="stAppViewContainer"]'),
                        document.scrollingElement];
        for (const place of places) {{ if (place) place.scrollTo({{ top: 0, behavior: "instant" }}); }}
        window.scrollTo(0, 0);
    }})();
    </script>""", unsafe_allow_javascript=True)


# ---------------------------------------------------------------------------
# Borough map (Make it yours, #25), drawn after the nyc-map.html prototype:
# no street map, gray boroughs, the chosen one in the accent, others faded.
# ---------------------------------------------------------------------------

# The five boroughs merged from the TLC taxi zones by tools/make_taxi_zones.py.
BOROUGHS_PATH = Path(__file__).resolve().parent / "taxi_boroughs.geojson"
LAND = "#E3E6EA"   # every borough's fill until one is chosen
MUTED = "#6B7480"  # small gray words
RULE = "#E3E6EA"   # thin lines and empty bar tracks
ALL_NYC = "All NYC"
# Pill order, as the prototype lists them.
BOROUGH_ORDER = ["Manhattan", "Queens", "Brooklyn", "Bronx", "Staten Island"]


@st.cache_data
def borough_outlines() -> dict:
    """The five borough outlines, read once: properties borough, label_lon, label_lat."""
    return json.loads(BOROUGHS_PATH.read_text())


def _points(coords):
    if isinstance(coords[0], (int, float)):
        yield coords
    else:
        for c in coords:
            yield from _points(c)


def borough_bounds(borough: str | None, pad: float = 0.04) -> tuple[list, list]:
    """Longitude and latitude ranges that fit the borough (or all five) plus padding."""
    pts = [p for f in borough_outlines()["features"]
           if borough is None or f["properties"]["borough"] == borough
           for p in _points(f["geometry"]["coordinates"])]
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    dlon, dlat = max(lons) - min(lons), max(lats) - min(lats)
    return ([min(lons) - pad * dlon, max(lons) + pad * dlon],
            [min(lats) - pad * dlat, max(lats) + pad * dlat])


def borough_map(selected: str | None) -> go.Figure:
    """The five boroughs on a blank ground, named at their centres; the chosen
    one in the accent and zoomed to, the others faded."""
    features = borough_outlines()["features"]
    names = [f["properties"]["borough"] for f in features]
    on = [name == selected for name in names]
    fig = go.Figure(go.Choropleth(
        geojson=borough_outlines(), locations=names, featureidkey="properties.borough",
        z=[1 if o else 0 for o in on], zmin=0, zmax=1,
        colorscale=[[0, LAND], [1, ACCENT]], showscale=False,
        marker={"line": {"color": "white", "width": 1.5},
                "opacity": [1 if selected is None or o else 0.45 for o in on]},
        customdata=names,
        hovertemplate="%{customdata}<extra></extra>",
    ))
    shown = [i for i, o in enumerate(on) if selected is None or o]
    fig.add_trace(go.Scattergeo(
        lon=[features[i]["properties"]["label_lon"] for i in shown],
        lat=[features[i]["properties"]["label_lat"] for i in shown],
        text=[names[i] for i in shown], mode="text", hoverinfo="skip",
        textfont={"size": 22 if selected else 15, "family": "Clash Grotesk, sans-serif",
                  "weight": 700, "shadow": "auto",
                  "color": ["white" if on[i] else TEXT for i in shown]},
    ))
    lon_range, lat_range = borough_bounds(selected)
    fig.update_geos(visible=False, projection_type="mercator", bgcolor="rgba(0,0,0,0)",
                    lonaxis_range=lon_range, lataxis_range=lat_range)
    fig.update_layout(height=560, margin={"l": 0, "r": 0, "t": 0, "b": 0},
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      showlegend=False, dragmode=False, font={"color": TEXT})
    return fig


def panel_tiles(tiles: list[tuple[str, str, str]]) -> None:
    """Four number tiles in a 2 x 2 grid, each with a small gray note under it.

    tiles: (label, value already written the house way, note).
    """
    cells = "".join(
        f'<div class="sf-kpi"><span>{html.escape(label)}</span>'
        f'<strong>{html.escape(value)}</strong><em>{html.escape(note)}</em></div>'
        for label, value, note in tiles)
    st.html(f"""<style>
    .sf-kpis {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px;
               background: {RULE}; border: 1px solid {RULE}; margin: 4px 0 18px; }}
    .sf-kpi {{ background: #FFFFFF; padding: 12px 14px; }}
    .sf-kpi span {{ display: block; font-size: 13px; color: {MUTED}; }}
    .sf-kpi strong {{ display: block; font-size: 30px; font-weight: 700; line-height: 1.15;
                     letter-spacing: -0.02em; color: {TEXT}; white-space: nowrap; }}
    .sf-kpi em {{ font-style: normal; font-size: 13px; color: {MUTED}; }}
    </style><div class="sf-kpis">{cells}</div>""")


def hour_bars(df: pd.DataFrame, value: str = "trips_per_day") -> go.Figure:
    """24 thin bars, one per pickup hour; the busiest hour in the accent, the rest gray."""
    peak = int(df.loc[df[value].idxmax(), "hour"])
    fig = go.Figure(go.Bar(
        x=df["hour"], y=df[value],
        marker_color=[ACCENT if int(h) == peak else NEUTRAL for h in df["hour"]],
        customdata=[f"{int(h) % 12 or 12} {'a.m.' if int(h) < 12 else 'p.m.'}" for h in df["hour"]],
        hovertemplate="%{customdata}: %{y:,.1f} trips a day<extra></extra>",
    ))
    fig.update_xaxes(tickvals=[0, 6, 12, 18, 23],
                     ticktext=["12 a.m.", "6 a.m.", "12 p.m.", "6 p.m.", "11 p.m."],
                     range=[-0.6, 23.6], ticklabeloverflow="allow", showgrid=False,
                     showline=True, linecolor=TEXT, tickfont={"color": MUTED})
    fig.update_yaxes(visible=False)
    fig.update_layout(bargap=0.12, height=170, margin={"l": 18, "r": 18, "t": 4, "b": 0},
                      plot_bgcolor="white", paper_bgcolor="white", showlegend=False,
                      font={"color": TEXT, "size": 13})
    return fig


def zone_list(df: pd.DataFrame, name: str = "zone_name", value: str = "trips") -> None:
    """Up to five pickup zones, busiest first, each with its trips and a thin bar."""
    top = df.head(5)
    largest = float(top[value].max())
    rows = "".join(
        f'<li><span>{html.escape(str(row[name]))}</span><b>{fmt(row[value], "count")}</b>'
        f'<span class="sf-bar"><i style="width:{float(row[value]) / largest * 100:.1f}%">'
        f'</i></span></li>'
        for _, row in top.iterrows())
    st.html(f"""<style>
    .sf-zones {{ list-style: none; margin: 0 !important; padding: 0 !important; }}
    .sf-zones li {{ margin: 0 !important; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 12px;
                   padding: 6px 0; border-bottom: 1px solid {RULE}; font-size: 15px;
                   color: {TEXT}; }}
    .sf-zones b {{ font-weight: 500; white-space: nowrap; font-variant-numeric: tabular-nums; }}
    .sf-bar {{ grid-column: 1 / -1; height: 6px; background: {RULE}; }}
    .sf-bar i {{ display: block; height: 100%; background: {ACCENT}; }}
    </style><ul class="sf-zones">{rows}</ul>""")


def ink_rule() -> None:
    """The prototype's 2-pixel dark line across the top of the map and of the panel."""
    st.html(f'<div style="border-top: 2px solid {TEXT}; margin: 0 0 2px;"></div>')


def pills_style(key: str) -> None:
    """Round pills; the chosen one filled in the accent with white words."""
    st.html(f"""<style>
    .st-key-{key} button {{ border-radius: 999px; min-height: 36px; padding: 6px 14px; }}
    .st-key-{key} button[aria-checked="true"] {{
        background: {ACCENT} !important; border-color: {ACCENT} !important;
        color: #FFFFFF !important; }}
    .st-key-{key} button[aria-checked="true"] p {{ color: #FFFFFF !important; }}
    </style>""")
