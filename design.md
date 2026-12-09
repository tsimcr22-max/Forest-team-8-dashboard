# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md` and builds
`mockup.py`; `/dashkit:review-dashboard` checks the finished app against this
file. The rules live in code in `dashboard/charts.py` and
`.streamlit/config.toml`; change a rule here and there together. Once the
dashboard is finished, the team makes the look its own in Make it yours
(`/dashkit:make-it-yours`).

---

## Screens

### Charts and headline numbers

| Screen | Framed question | Chart | Why | Tiles |
|---|---|---|---|---|
| 1. Ridership trend | Q1 Trips Jan–Sep by year, 2023–2026, and % change | Line, one point per year, every point labeled, scale from zero (`charts.trend_line`, label all) | Change over time; the fall reads at a glance | 2026 trips (vs 2025) · 2026 vs 2023 · Latest 3 months' average change (vs 3 before, "speeding up" or not) · September 2026 change |
| 1. Ridership trend | Q2 Monthly year-over-year change, Jan 2024–Sep 2026 | Line, 33 months (`charts.trend_line`, kind percent) | Shows whether the decline is worsening or easing | (shared with Q1) |
| 2. Neighborhoods | Q3 Top 10 neighborhoods by trips lost, with revenue lost | Two ranked bars side by side, trips lost and revenue lost (`charts.ranked_bar`); the top loser in the accent color | Ranked list; both losses at a glance | Biggest loser (trips lost) · Best held up (revenue % change) · Neighborhoods flagged · Company revenue per mile |
| 2. Neighborhoods | Q4 Top 10 qualifying neighborhoods by revenue % change | Ranked bars (`charts.ranked_bar`, kind percent) | Ranked list | (shared) |
| 2. Neighborhoods | Q5 Qualifying neighborhoods ≤ 85% of company revenue per mile | Table: neighborhood · borough · revenue per mile · % below company (`st.dataframe`); `charts.nothing_to_show` when none | Short list of exact values | (shared) |
| 3. Hours and days | Q6 Average trips per day by hour | Line across the 24 hours, the peak labeled (`charts.trend_line`, kind rate, label peak) | Shape of the day | Busiest hour (trips a day) · Busiest weekday (vs quietest) · Flagged hours, by name · Company revenue per mile |
| 3. Hours and days | Q7 Average trips per day by weekday | Ranked bars (`charts.ranked_bar`, kind rate) | Busiest day at the top | (shared) |
| 3. Hours and days | Q8 Hours ≤ 85% of company revenue per mile | Table: hour · revenue per mile · % below company (`st.dataframe`) | Two rows of exact values | (shared) |
| 4. Congestion fee | Q9 Lower Manhattan vs elsewhere, yearly % change 2024–2026 | Table: year · lower Manhattan · elsewhere · gap (points) · verdict, with a note that it does not prove the fee caused it (`st.dataframe`) | Every required number and the verdict in one place | 2026 lower Manhattan change (vs elsewhere) · 2026 gap and verdict · Share of trips 2026 (vs 2024) · Share of revenue 2026 (vs 2024) |
| 4. Congestion fee | Q10 Lower Manhattan share of trips and revenue, 2024 and 2026 | Percent bars, four bars (`charts.ranked_bar`, kind percent) | Shares of a whole: bars, not a pie | (shared) |

### Cover (where the app opens)

```
┌──────────────────────────────────────────────────────────────────────┐
│ STREETFARE CABS · DATABASE STREETFARE · STRATEGY REVIEW, DECEMBER 9  │
│ -35.3%                                     (very large, loss red)    │
│ fewer trips in January–September 2026 than in 2023.                  │
│ 590,169 trips in 2023 → 381,870 in 2026.                             │
├──────────────────────────────────────────────────────────────────────┤
│ The question we were asked                                           │
│ ▌ Ellen's email, word for word                                       │
│   charts.hero_number · charts.brief_card                             │
└──────────────────────────────────────────────────────────────────────┘
```

### Screen 1: Ridership trend

```
┌──────────────────────────────────────────────────────────────────────┐
│ Ridership trend                                       (no filters)   │
│ Trips fell 35.3% from 2023 to 2026, but the drop is not speeding up. │
├─────────────────┬─────────────────┬─────────────────┬────────────────┤
│ Trips, Jan–Sep  │ 2026 vs 2023    │ Latest 3 months │ September 2026 │
│ 2026: 381,870   │ -35.3%          │ -10.4%          │ -4.7%          │
│ -62,662 vs 2025 │                 │ +4.5 points     │ vs Sep 2025    │
│                 │                 │ vs 3 before;    │                │
│                 │                 │ not speeding up │                │
├─────────────────┴─────────────────┴─────────────────┴────────────────┤
│ Trips fell every year: -16.0%, -10.3% and -14.1%, to 381,870 in 2026 │
│ Counted trips, January–September of each year                        │
│   590,169 495,706 444,532                 (all labeled, from zero)   │
│   ●───────●──────●──────● 381,870         [line, 2023–2026]          │
│   Q1 · charts.trend_line                                             │
├──────────────────────────────────────────────────────────────────────┤
│ The decline is not speeding up: -10.4% lately against -14.9% before  │
│ Change in trips from the same month a year earlier, Jan 2024–Sep 2026│
│ Below 0% means fewer trips than a year earlier. Lately is the        │
│ average for Jul–Sep 2026; before is Apr–Jun 2026.                    │
│   ╲╱╲__╱╲___╱‾╲_╱‾‾ -4.7%                [line, 33 months]           │
│   Q2 · charts.trend_line (percent)                                   │
└──────────────────────────────────────────────────────────────────────┘
```

### Screen 2: Neighborhoods

```
┌ Sidebar ─────────┐┌──────────────────────────────────────────────────────┐
│ Borough          ││ Neighborhoods                                        │
│                  ││ East Harlem South lost the most trips; 6 neighbor-   │
│                  ││ hoods earn too little per mile to be worth the effort│
│                  │├─────────────┬─────────────┬────────────┬────────────┤
│                  ││ Trips       │ Revenue     │ Not worth  │ Company    │
│                  ││ vs 2023     │ vs 2023     │ the effort │ revenue/mi │
│                  ││ E Harlem S  │ W Concourse │ 6          │ $6.12      │
│                  ││ -27,035     │ +34.5%      │ neighbor-  │            │
│                  ││             │             │ hoods      │            │
│                  │├─────────────┴─────────────┴────────────┴────────────┤
│                  ││ East Harlem South lost 27,035 trips and $396,384     │
│                  ││ Jan–Sep 2026 against 2023; part of revenue estimated │
│                  ││  Trips lost          │  Revenue lost                 │
│                  ││  ████████ E Harlem S │  ████████ ...                 │
│                  ││  ██████   ...        │  ██████   ...        (top 10) │
│                  ││  Q3 · two charts.ranked_bar side by side             │
│                  │├──────────────────────────────────────────────────────┤
│                  ││ West Concourse held up best: revenue +34.5%; only 1  │
│                  ││ of 10 neighborhoods grew revenue, and the next best, │
│                  ││ Jamaica, changed -5.0%                               │
│                  ││  (none grew → "None of the 10 neighborhoods in       │
│                  ││  Queens grew revenue; Jamaica fell least: -5.0%")    │
│                  ││ Revenue change, Jan–Sep 2026 vs 2023, neighborhoods  │
│                  ││ with ≥1,000 trips in 2023; part estimated            │
│                  ││  ████████ West Concourse +34.5%                      │
│                  ││  ...      Upper East Side North -23.1%    (top 10)   │
│                  ││  Q4 · charts.ranked_bar (percent)                    │
│                  │├──────────────────────────────────────────────────────┤
│                  ││ 6 neighborhoods earn 15%+ below the company's $6.12  │
│                  ││ Revenue per mile, Jan–Sep 2026; part estimated       │
│                  ││ Neighborhood | Borough | Revenue/mile | Below company│
│                  ││ Washington Heights North | Manhattan | $4.27 | -30.3%│
│                  ││  (none flagged → headline says so, then             │
│                  ││   charts.nothing_to_show note)                       │
│                  ││  Q5 · st.dataframe                                   │
└──────────────────┘└──────────────────────────────────────────────────────┘
```

Borough filter: a map of the five boroughs, each titled, in place of a dropdown. It sits on
the screen itself, under the title (not in the sidebar), and zooms into the clicked borough.
Hovering names the borough, clicking filters the screen (the chosen one in the
accent color, its name in navy with a white edge), and "Show all boroughs"
resets it. `charts.borough_filter`.
Approved by Karis Avant (Spec Lead), 2026-12-02.

### Screen 3: Hours and days

```
┌──────────────────────────────────────────────────────────────────────┐
│ Hours and days                                        (no filters)   │
│ The 5 p.m. hour and Thursdays are busiest; 5–6 a.m. earn too little. │
├─────────────────┬─────────────────┬─────────────────┬────────────────┤
│ Busiest hour    │ Busiest day     │ Hours earning   │ Company        │
│ 5 p.m.          │ Thursday        │ 15%+ below      │ revenue/mile   │
│ 108.7 trips/day │ 1,600.6/day     │ company rev/mile│ $6.12          │
│                 │ vs Sun 1,111.3  │ 5 a.m. and 6 a.m│                │
├─────────────────┴─────────────────┴─────────────────┴────────────────┤
│ Trips peak at 5 p.m., 108.7 a day                                    │
│ Average trips per day by pickup hour, Jan–Sep 2026                   │
│   __/‾‾‾\__/‾‾‾‾‾\_                       [line, 5 p.m. labeled]     │
│   Q6 · charts.trend_line (rate)                                      │
├──────────────────────────────────────────────────────────────────────┤
│ Thursday is busiest at 1,600.6 trips a day; Sunday quietest          │
│ Average trips per day by weekday, Jan–Sep 2026                       │
│   ████████ Thursday 1,600.6                                          │
│   ...      Sunday 1,111.3                   (7 bars)                 │
│   Q7 · charts.ranked_bar (rate)                                      │
├──────────────────────────────────────────────────────────────────────┤
│ Only 5 a.m. and 6 a.m. earn 15%+ below the company's $6.12 a mile    │
│ Revenue per mile by pickup hour, Jan–Sep 2026; part estimated        │
│   Hour | Revenue per mile | Below company                            │
│   5 a.m. | ... | ...                                                 │
│   6 a.m. | ... | ...                                                 │
│   Q8 · st.dataframe                                                  │
└──────────────────────────────────────────────────────────────────────┘
```

### Screen 4: Congestion fee

```
┌──────────────────────────────────────────────────────────────────────┐
│ Congestion fee                                        (no filters)   │
│ In 2026, trips into lower Manhattan fell 5.4 points faster than      │
│ elsewhere; lower Manhattan is 8.5% of trips but 14.2% of revenue.    │
├─────────────────┬─────────────────┬─────────────────┬────────────────┤
│ Lower Manhattan │ Gap, 2026       │ Share of trips  │ Share of       │
│ 2026: -19.1%    │ -5.4 points     │ 2026: 8.5%      │ revenue 2026:  │
│ -5.4 points     │ "fell faster"   │ -0.5 points     │ 14.2%          │
│ vs elsewhere    │                 │ vs 2024         │ -0.6 points    │
│                 │                 │                 │ vs 2024        │
├─────────────────┴─────────────────┴─────────────────┴────────────────┤
│ Lower Manhattan fell 5.4 points faster than elsewhere in 2026        │
│ Change in counted trips, Jan–Sep, against the year before, by where  │
│ the trip ends                                                        │
│   Year | Lower Manhattan | Elsewhere | Gap   | Verdict               │
│   2024 | -15.7%          | -16.0%    | +0.3  | About the same        │
│   2025 | -10.1%          | -10.3%    | +0.2  | About the same        │
│   2026 | -19.1%          | -13.6%    | -5.4  | Fell faster           │
│   Note: this compares the two groups; it does not prove the fee      │
│   caused the change.                                                 │
│   Q9 · st.dataframe                                                  │
├──────────────────────────────────────────────────────────────────────┤
│ 14.2% of revenue is at stake in lower Manhattan                      │
│ Share of trips and revenue ending in lower Manhattan, Jan–Sep;       │
│ part of revenue estimated                                            │
│   ████████ Revenue 2024 14.8%                                        │
│   ███████  Revenue 2026 14.2%                                        │
│   ████     Trips 2024   9.0%                                         │
│   ████     Trips 2026   8.5%                                         │
│   Q10 · charts.ranked_bar (percent)                                  │
└──────────────────────────────────────────────────────────────────────┘
```

### Screen 5: Borough map (Make it yours, #25)

Drawn after the team's `nyc-map.html` design prototype: map 3/5 left,
metrics 2/5 right, one accent (house blue, not the prototype's teal), every
other mark gray. No street map: the five boroughs, merged from the TLC taxi
zones, on a blank ground.

```
┌──────────────────────────────────────────────────────────────────────┐
│ Borough map                                                          │
│ Queens: 23.6% of the city's trips, 90,095 in January–September 2026, │
│ down 42.5% since 2023.                                               │
│ ════════════════════════════════════  ══════════════════════════════ │
│ All NYC › Queens                       [Trips      ] [Average fare ] │
│  [boroughs gray, white borders;        [Avg distance] [Tip rate     ] │
│   the chosen one in the accent and      notes: "vs NYC average"      │
│   zoomed to; others faded; names        (All NYC: what each counts)  │
│   at each borough's centre]            Trips by hour of day · peak   │
│  charts.borough_map                     [24 gray bars, peak in       │
│                                          accent] charts.hour_bars    │
│ (All NYC)(Manhattan)(Queens)(Brooklyn) Top pickup zones              │
│ (Bronx)(Staten Island)  st.pills        5 rows, thin accent bars     │
│                                          charts.zone_list            │
└──────────────────────────────────────────────────────────────────────┘
```

A click on a borough picks it; a click on the picked one, or All NYC,
returns to the city. "Average fare" is fare and extras per counted trip,
with the Myle estimate; "NYC average" is the whole company. Outlines:
`tools/make_taxi_zones.py` writes `dashboard/taxi_boroughs.geojson`.

### At a glance (last screen)

Findings, not a recommendation. Every figure is one another screen's metric
already gives.

```
┌──────────────────────────────────────────────────────────────────────┐
│ At a glance                                           (no filters)   │
│ Where the business held up, and where it didn't                      │
├──────────────────────┬──────────────────────┬────────────────────────┤
│ Held up              │ Lost the most        │ Below company revenue  │
│ (accent edge)        │ (red edge)           │ per mile (gray edge)   │
│ Top 3 by revenue     │ Top 3 by trips lost, │ Neighborhoods and      │
│ change; busiest day; │ with the revenue     │ hours 15% or more      │
│ 3 busiest hours      │ each lost            │ below                  │
├──────────────────────┴──────────────────────┴────────────────────────┤
│ Lower Manhattan, 2026: share of trips and revenue, and the gap       │
│   three charts.finding_card side by side                             │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Make it yours

We wanted Ellen to feel the stakes the moment the dashboard opens, so it now
opens on one number: trips are down 35.3% since 2023, with her own email
underneath, word for word, so every screen that follows reads as an answer to
what she asked. We dressed the dashboard as Streetfare's own tool rather than a
class project: a night-navy sidebar with the STREETFARE name, a taxi-yellow
checker stripe like the one on a cab door, and a yellow cab that drives across
the page each time she changes screen. Yellow frames the page but never carries
a number, so the charts read exactly as before. We added an "At a glance"
screen that puts the strongest and weakest findings side by side (where
revenue held up, where trips were lost, and which neighborhoods and hours earn
15% or more below the company's revenue per mile), worded as findings, because
the recommendation is Ellen's to make. We added a Borough map, after our
`nyc-map.html` design, so Ellen can see the city by borough: she clicks a
borough, or one of the buttons under the map, and it zooms in while the panel
beside it shows that borough's trips, average fare, average distance and tip
rate against the NYC average, its trips by hour with the peak marked, and its
five busiest pickup zones. Last, we polished for a ten-minute slot:
labels wrap instead of cutting off, the Hours tile names 5 a.m. and 6 a.m.
instead of counting them, and every new screen opens at its top. We tried a
"meeting mode" with Back and Next buttons and dropped it.

---

## Style rules

These are the house style. Until Make it yours, change a rule only for a
reason the stakeholder gives; in Make it yours the look is the team's to
change, with this file updated in the same commit.

### Page

- Each screen opens with one sentence stating the main takeaway, then a row
  of three or four headline numbers (`charts.kpi_row`), each shown against a
  comparison: last year, a target, or the average.
- Then one section per framed question, in the order the stakeholder's
  decision needs them.
- Filters sit in the sidebar and apply to the whole screen. Their defaults
  show the most recent complete period.
- The cover page, where the app opens, is the exception to the rules above:
  it shows the database's name and the stakeholder brief, word for word, and
  needs no takeaway, headline numbers, or filters. Ours opens on one large
  number, the change in trips since 2023.
- At a glance, the last screen, is the other exception: cards of findings in
  place of headline numbers and charts.
- Every page carries the Streetfare frame: a navy sidebar with the STREETFARE
  name, and a navy and yellow checker stripe (`charts.screen_selector_style`).
- Changing screen opens the new one at its top, and a cab drives by once. It
  is hidden for viewers who ask their computer for less motion.
- Number tile labels and values wrap; they never end in "...".

### Choosing a chart

| The question compares | Chart | Helper |
|---|---|---|
| Items ranked by size | Horizontal bars, largest at the top | `charts.ranked_bar` |
| Change over time | A line | `charts.trend_line` |
| Shares of a whole (up to five parts) | Horizontal bars of percentages, not a pie | `charts.ranked_bar(kind="percent")` |
| Exact values someone will look up | A table | `st.dataframe` |

Anything else (a distribution, two measures against each other): agree on
the chart with the team before building it, and add a row here.

### Words

- Every section's headline states its takeaway with the number, computed
  from the data: "The South earns 35% of sales", not "Sales by region"
  (`charts.headline`).
- Under the headline, one caption: the metric, its period, and its filters,
  as `spec.md` defines them.
- Labels in plain words, never column names: "Revenue", not
  `total_revenue`. Sentence case.

### Numbers

- Money in whole dollars ($1,234), with cents under $10 ($5.65); counts
  with separators (1,234); averages per day to one decimal (108.7), as
  `spec.md` states them; percentages to one decimal (12.3%); a difference
  between two percentages in points (-5.4 points), never with a % sign.
- Bars start at zero.
- A line labels its latest value, or the point its headline is about (the
  peak), or every point when there are only a handful.

### Color

- One accent color (blue, #1B4A9C) for what the headline is about; neutral
  gray for everything else; red only for a loss or a miss.
- Night navy (#14213D) and taxi yellow (#F7B500) are the brand. They frame the
  page; yellow never carries data and is never text on white.
- A category keeps the same color on every chart.
- A map draws every area in one light gray with thin white borders; only the
  chosen area takes the accent, and the others fade. No street map beneath.
- Color never carries a meaning alone: the headline or a label says it too.
- Nothing decorative on a chart: no 3-D, no background images, gridlines only where
  reading a value needs them.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart. When an empty list is itself the
  answer (nothing flagged), the note says so.
