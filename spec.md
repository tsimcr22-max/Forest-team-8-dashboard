# Dashboard spec

## Stakeholder and decision

- **Reader:** Ellen Langley
- **Role:** VP of Operations, Streetfare Cabs
- **Decision:** Ellen will recommend, at the December 9 strategy review, which neighborhoods and hours Streetfare Cabs should prioritize over the next year and beyond to reverse the decline in trips, and which are not worth the effort.
- **Constraint:** about 10 minutes on the agenda, so only what is vital to the recommendation appears.

## Framed questions

"Ridership" means number of trips, not passengers. Years are compared on January–September, the months 2026 has data for.

1. How many trips did we run in January–September of each year from 2023 to 2026, and what was the percentage change each year, and 2026 against 2023?
2. Is the decline speeding up: for each month since January 2024, what was the percentage change in trips from the same month a year earlier, and is the average for the latest three months worse than for the three months before them?
3. Which 10 pickup neighborhoods lost the most trips, January–September 2026 against January–September 2023, and how much revenue did each lose?
4. Among pickup neighborhoods with at least 1,000 trips in January–September 2023, which 10 held up best in revenue (percentage change, January–September 2026 against 2023)?
5. Among those same neighborhoods, which are not worth the effort: revenue per mile 15% or more below the company-wide average in January–September 2026?
6. Which pickup hours are busiest: average trips per day for each hour of the day, January–September 2026?
7. Which days of the week are busiest: average trips per day for each weekday, January–September 2026?
8. Which hours are not worth the effort: revenue per mile 15% or more below the company-wide average in January–September 2026?
9. Did trips ending in lower Manhattan fall faster than trips ending elsewhere: percentage change for each group, January–September, for 2024, 2025 and 2026 against the year before? (Lower Manhattan: the 38 Manhattan taxi zones where most trips have been charged the congestion fee, roughly south of 60th Street, counted by where the trip ends.)
10. How much of our business is at stake: what share of trips and of revenue ended in lower Manhattan in January–September of 2024 and 2026?

## Metric definitions

Terms used in the table:

- **Counted trip:** a record with `total_amount` above 0. Dates are by `pickup_at`.
- **Revenue:** `fare_amount + extra`, added over all records so reversals cancel the original charge. Tips, tolls, taxes and surcharges are left out.
- **Estimated revenue for Myle Technologies (`vendor_id` 6):** its fares are mostly not recorded in `fare_amount`, so its revenue is `total_amount − tip_amount − tolls_amount − mta_tax − improvement_surcharge − congestion_surcharge − cbd_congestion_fee`, with empty values counted as 0. This assumes the unassigned money is fare, which the database cannot confirm. Wherever the table says revenue, it includes this estimate, and every screen showing revenue says part of it is estimated. Myle's data appears only from 2025 onward, so those screens also carry the label *"Includes Myle revenue estimate from 2025 onward; earlier years exclude Myle."*, so the 2025 revenue jump is not read as real growth.
- **Distance record:** `total_amount` above 0 and `distance_miles` above 0 and no more than 100.
- **Named neighborhood:** a pickup zone whose borough is not `N/A` or `Unknown`. Company totals include every record.
- **Qualifying neighborhood:** a named neighborhood with at least 1,000 counted trips in January–September 2023.
- **Lower Manhattan:** drop-off zone IDs 4, 12, 13, 45, 48, 50, 68, 79, 87, 88, 90, 100, 107, 113, 114, 125, 137, 144, 148, 158, 161, 162, 163, 164, 170, 186, 209, 211, 224, 229, 230, 231, 232, 233, 234, 246, 249, 261. Fixed list: Manhattan zones (`zone.borough` = `Manhattan`) where over half of drop-offs since January 5, 2025 carried `cbd_congestion_fee`. Every other record is "elsewhere".

| Metric | Formula | Granularity | Filters | Source |
|---|---|---|---|---|
| Trips (Q1, Q3, Q9) | Count of records | One row per year, neighborhood or destination group | Counted trip; Jan–Sep of each year | trip.trip_id, pickup_at, total_amount |
| Year-over-year change in trips (Q1, Q9) | (trips this year ÷ trips year before − 1) × 100; Q1 also 2026 against 2023 | One row per year (Q9: per year and destination group) | Counted trip; Jan–Sep | trip.pickup_at, total_amount, dropoff_zone_id |
| Monthly year-over-year change (Q2) | (trips in month ÷ trips in same month a year earlier − 1) × 100 | One row per month, Jan 2024–Sep 2026 | Counted trip | trip.pickup_at, total_amount |
| Speeding-up test (Q2) | Simple average of the monthly change for Jul–Sep 2026 minus that for Apr–Jun 2026; below 0 means speeding up | One row | Counted trip | trip.pickup_at, total_amount |
| Trips and revenue lost (Q3) | 2026 minus 2023, for trips and for revenue; top 10 by most trips lost | One row per pickup neighborhood | Named neighborhood; Jan–Sep; trips use counted trip, revenue uses all records | trip.pickup_zone_id, pickup_at, total_amount, fare_amount, extra, vendor_id, tip_amount, tolls_amount, mta_tax, improvement_surcharge, congestion_surcharge, cbd_congestion_fee; zone.zone_id, zone_name, borough |
| Revenue change (Q4) | (2026 revenue ÷ 2023 revenue − 1) × 100; top 10, highest first | One row per pickup neighborhood | Qualifying neighborhood; Jan–Sep | trip.pickup_zone_id, pickup_at, fare_amount, extra, vendor_id, tip_amount, tolls_amount, mta_tax, improvement_surcharge, congestion_surcharge, cbd_congestion_fee, total_amount; zone.zone_id, zone_name, borough |
| Revenue per mile (Q5, Q8) | sum of revenue ÷ sum of distance_miles | One row per pickup neighborhood or pickup hour | Distance record; Jan–Sep 2026; Q5 qualifying neighborhoods | trip.pickup_zone_id, pickup_at, distance_miles, fare_amount, extra, vendor_id, tip_amount, tolls_amount, mta_tax, improvement_surcharge, congestion_surcharge, cbd_congestion_fee, total_amount |
| Not worth the effort (Q5, Q8) | Flag when revenue per mile ≤ 85% of company revenue per mile | One row per qualifying neighborhood or hour | Company figure: all distance records, Jan–Sep 2026, every neighborhood | Same as revenue per mile |
| Average trips per day by hour (Q6) | trips in the hour ÷ 273 calendar days | One row per pickup hour (0–23) | Counted trip; Jan–Sep 2026 | trip.pickup_at, total_amount |
| Average trips per day by weekday (Q7) | trips on the weekday ÷ number of those weekdays in the period | One row per weekday | Counted trip; Jan–Sep 2026 | trip.pickup_at, total_amount |
| Fee verdict (Q9) | Gap = unrounded lower Manhattan change − elsewhere change, in percentage points; below −2: "fell faster", above +2: "fell less", otherwise "about the same" | One row per year, 2024–2026 | Counted trip; Jan–Sep | trip.pickup_at, total_amount, dropoff_zone_id |
| Lower Manhattan share of trips (Q10) | lower Manhattan trips ÷ all trips × 100 | One row per year (2024, 2026) | Counted trip; Jan–Sep | trip.dropoff_zone_id, pickup_at, total_amount |
| Lower Manhattan share of revenue (Q10) | lower Manhattan revenue ÷ all revenue × 100 | One row per year (2024, 2026) | All records; Jan–Sep | trip.dropoff_zone_id, pickup_at, fare_amount, extra, vendor_id, tip_amount, tolls_amount, mta_tax, improvement_surcharge, congestion_surcharge, cbd_congestion_fee, total_amount |

## Data sources

Database `streetfare`, data from January 1, 2023 to September 30, 2026.

| Table | Columns used |
|---|---|
| trip | trip_id, pickup_at, pickup_zone_id, dropoff_zone_id, distance_miles, fare_amount, extra, total_amount, vendor_id, tip_amount, tolls_amount, mta_tax, improvement_surcharge, congestion_surcharge, cbd_congestion_fee (also used to build the lower Manhattan list) |
| zone | zone_id, zone_name, borough |

## Screens and interactions

| Screen | Framed questions | Shows | Filters |
|---|---|---|---|
| 1. Ridership trend | 1, 2 | Size of the decline by year, and whether it is speeding up | None |
| 2. Neighborhoods | 3, 4, 5 | Where trips were lost, where revenue held up, which neighborhoods are not worth the effort | Borough (clickable map with titled boroughs, default "All boroughs") |
| 3. Hours and days | 6, 7, 8 | Busiest hours and weekdays, which hours are not worth the effort | None |
| 4. Congestion fee | 9, 10 | Lower Manhattan against elsewhere, and the share of business at stake | None |

The borough map's outlines come from NYC Open Data (Borough Boundaries), saved in `dashboard/boroughs.geojson`; a button returns to "All boroughs". The borough filter limits the three neighborhood lists to the chosen borough (up to 10 rows for questions 3 and 4). The 1,000-trip minimum and the company-wide revenue per mile do not change with the filter.

## Acceptance criteria

Percentages are rounded to one decimal, revenue to the nearest dollar, revenue per mile to the cent.

- **AC-1** (question 1): Given the data from January 2023 to September 2026, when Ellen opens Ridership trend, then it shows January–September trips of 590,169 (2023), 495,706 (2024), 444,532 (2025) and 381,870 (2026).
- **AC-2** (question 1): Given the data from January 2023 to September 2026, when Ellen opens Ridership trend, then it shows changes of -16.0% (2024), -10.3% (2025) and -14.1% (2026), and -35.3% for 2026 against 2023.
- **AC-3** (question 2): Given the data from January 2023 to September 2026, when Ellen opens Ridership trend, then it shows 33 monthly year-over-year changes, January 2024 to September 2026, with September 2026 at -4.7%.
- **AC-4** (question 2): Given the data from January 2023 to September 2026, when Ellen opens Ridership trend, then it shows an average change of -10.4% for the latest three months against -14.9% for the three before, labeled "not speeding up".
- **AC-5** (question 3): Given the data from January 2023 to September 2026, when Ellen opens Neighborhoods with "All boroughs", then the losses list has 10 neighborhoods, East Harlem South first at -27,035 trips and -$396,384 revenue.
- **AC-6** (question 4): Given the data from January 2023 to September 2026, when Ellen opens Neighborhoods with "All boroughs", then the held-up list has 10 neighborhoods, each with at least 1,000 trips in January–September 2023, from West Concourse (+34.5%) to Upper East Side North (-23.1%).
- **AC-7** (question 5): Given the data from January 2023 to September 2026, when Ellen opens Neighborhoods with "All boroughs", then exactly 6 neighborhoods are flagged not worth the effort, Washington Heights North lowest at $4.27 per mile against the company's $6.12.
- **AC-8** (question 3, 4, 5): Given the data from January 2023 to September 2026, when Ellen clicks Queens on the borough map, then Forest Hills leads the losses (-12,867 trips), Jamaica leads the held-up list (-5.0%), no neighborhoods are flagged and the screen says so, and the company figure stays $6.12.
- **AC-9** (question 6): Given the data from January 2023 to September 2026, when Ellen opens Hours and days, then it shows 24 hours, with the 5 p.m. hour busiest at 108.7 trips a day.
- **AC-10** (question 7): Given the data from January 2023 to September 2026, when Ellen opens Hours and days, then it shows 7 weekdays, Thursday highest at 1,600.6 trips a day and Sunday lowest at 1,111.3.
- **AC-11** (question 8): Given the data from January 2023 to September 2026, when Ellen opens Hours and days, then only the 5 a.m. and 6 a.m. hours are flagged not worth the effort.
- **AC-12** (question 9): Given the data from January 2023 to September 2026, when Ellen opens Congestion fee, then lower Manhattan shows -15.7%, -10.1% and -19.1% for 2024, 2025 and 2026, and elsewhere shows -16.0%, -10.3% and -13.6%.
- **AC-13** (question 10): Given the data from January 2023 to September 2026, when Ellen opens Congestion fee, then lower Manhattan's share shows as 9.0% of trips in 2024 and 8.5% in 2026, and 14.8% and 14.2% of revenue.
- **AC-14** (question 9): Given the data from January 2023 to September 2026, when Ellen opens Congestion fee, then it shows gaps of +0.3 points (2024, "about the same"), +0.2 (2025, "about the same") and -5.4 (2026, "fell faster"), with a note that this does not prove the fee caused it.
- **AC-15** (question 3): Given the data from January 2023 to September 2026, when Ellen opens Neighborhoods with "All boroughs", then the revenue-lost bars list the same 10 neighborhoods in the same order as the trips-lost bars, with Morningside Heights fourth in both at -16,563 trips and -$277,009.
- **AC-16** (question 4): Given the data from January 2023 to September 2026, when Ellen opens Neighborhoods with "All boroughs", then the held-up headline says how many of the 10 grew revenue: only West Concourse (+34.5%), with the next best, Jamaica, at -5.0%; and when she clicks Queens, where none grew, it says none grew and Jamaica fell least (-5.0%).
- **AC-17** (question 2): Given the data from January 2023 to September 2026, when Ellen opens Ridership trend, then the monthly change chart's scale includes 0% with a reference line drawn at 0%, and all 33 months, September 2026 at -4.7% included, sit below it.
- **AC-18** (question 8): Given the data from January 2023 to September 2026, when Ellen opens Hours and days, then the flagged-hours table shows how far each hour is below the company as a negative percentage, as the Neighborhoods table does: 5 a.m. at -19.6% and 6 a.m. at -18.0%.
- **AC-19** (question 3): Given the data from January 2023 to September 2026, when Ellen opens Borough map on All NYC, then the top pickup zones headline names the leader with its number, "East Harlem North leads pickups: 99,181 trips", and only that zone's bar is in the accent color, with the other four in gray.
- **AC-20** (question 3): Given the data from January 2023 to September 2026, when Ellen clicks Staten Island on the Borough map, then its share shows as "under 0.1%" of the city's trips beside its 78 trips, and the peak hour's trips a day show to two decimals, never as 0.0.
- **AC-21** (question 1, 3): Given the data from January 2023 to September 2026, when Ellen opens the cover, then it refers to "the screens on the left" without a count, and when she opens Borough map on All NYC, the average fare shows in whole dollars, $21.

## Out of scope

The dashboard does not include:

- Profit or costs. It shows revenue only (fare plus extras, estimated for one vendor).
- Forecasts of future trips or revenue.
- Proof of why trips declined, including whether the congestion fee caused a change. It only compares the two groups.
- Competitors, weather, drivers or vehicles.
- Passenger counts or tips. "Ridership" means trips.
- Periods the reader picks. January–September is fixed, and the only filter is borough.
- Hours or weekdays broken down by neighborhood.
- A recommendation page. Ellen draws the recommendation from the four screens.
- Months after September 2026.
- Any map other than the borough filter on Neighborhoods. (Changed from "A map"; approved by Karis Avant, Spec Lead, 2026-12-02.)
