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
| 1. Ridership trend | Q1 Trips Jan–Sep by year, 2023–2026, and % change | Line, one point per year (`charts.trend_line`) | Change over time; the fall reads at a glance | 2026 trips (vs 2025) · 2026 vs 2023 · Latest 3 months' average change (vs 3 before, "speeding up" or not) · September 2026 change |
| 1. Ridership trend | Q2 Monthly year-over-year change, Jan 2024–Sep 2026 | Line, 33 months (`charts.trend_line`, kind percent) | Shows whether the decline is worsening or easing | (shared with Q1) |
| 2. Neighborhoods | Q3 Top 10 neighborhoods by trips lost, with revenue lost | Two ranked bars side by side, trips lost and revenue lost, in red (`charts.ranked_bar`) | Ranked list; red marks a loss; both losses at a glance | Biggest loser (trips lost) · Best held up (revenue % change) · Neighborhoods flagged · Company revenue per mile |
| 2. Neighborhoods | Q4 Top 10 qualifying neighborhoods by revenue % change | Ranked bars (`charts.ranked_bar`, kind percent) | Ranked list | (shared) |
| 2. Neighborhoods | Q5 Qualifying neighborhoods ≤ 85% of company revenue per mile | Table: neighborhood · revenue per mile · % below company (`st.dataframe`); `charts.nothing_to_show` when none | Short list of exact values | (shared) |
| 3. Hours and days | Q6 Average trips per day by hour | Line across hours 0–23 (`charts.trend_line`, kind count) | Shape of the day | Busiest hour (trips a day) · Busiest weekday (vs quietest) · Hours flagged · Company revenue per mile |
| 3. Hours and days | Q7 Average trips per day by weekday | Ranked bars (`charts.ranked_bar`, kind count) | Busiest day at the top | (shared) |
| 3. Hours and days | Q8 Hours ≤ 85% of company revenue per mile | Table: hour · revenue per mile · % below company (`st.dataframe`) | Two rows of exact values | (shared) |
| 4. Congestion fee | Q9 Lower Manhattan vs elsewhere, yearly % change 2024–2026 | Table: year · lower Manhattan · elsewhere · gap (points) · verdict, with a note that it does not prove the fee caused it (`st.dataframe`) | Every required number and the verdict in one place | 2026 lower Manhattan change (vs elsewhere) · 2026 gap and verdict · Share of trips 2026 (vs 2024) · Share of revenue 2026 (vs 2024) |
| 4. Congestion fee | Q10 Lower Manhattan share of trips and revenue, 2024 and 2026 | Percent bars, four bars (`charts.ranked_bar`, kind percent) | Shares of a whole: bars, not a pie | (shared) |

---

## Make it yours

<What your team made its own, and why, in a few sentences, in your own words. Written at the end of /dashkit:make-it-yours.>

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
  needs no takeaway, headline numbers, or filters. How it looks is the
  team's, from Make it yours.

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
  with separators (1,234); percentages to one decimal (12.3%).
- Bars start at zero.

### Color

- One accent color for what the headline is about; neutral gray for
  everything else; red only for a loss or a miss.
- A category keeps the same color on every chart.
- Color never carries a meaning alone: the headline or a label says it too.
- Nothing decorative: no 3-D, no background images, gridlines only where
  reading a value needs them.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart.
