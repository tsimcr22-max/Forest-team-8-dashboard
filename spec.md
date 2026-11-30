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
9. Did trips ending in lower Manhattan fall faster than trips ending elsewhere: percentage change for each group, January–September, for 2024, 2025 and 2026 against the year before? (Lower Manhattan: the 38 taxi zones where most trips have been charged the congestion fee, roughly south of 60th Street, counted by where the trip ends.)
10. How much of our business is at stake: what share of trips and of revenue ended in lower Manhattan in January–September of 2024 and 2026?

## Metric definitions

Terms used in the table:

- **Counted trip:** a record with `total_amount` above 0. Dates are by `pickup_at`.
- **Revenue:** `fare_amount + extra`, added over all records so reversals cancel the original charge. Tips, tolls, taxes and surcharges are left out.
- **Distance record:** `total_amount` above 0 and `distance_miles` above 0 and no more than 100.
- **Named neighborhood:** a pickup zone whose borough is not `N/A` or `Unknown`. Company totals include every record.
- **Qualifying neighborhood:** a named neighborhood with at least 1,000 counted trips in January–September 2023.
- **Lower Manhattan:** drop-off zone IDs 4, 12, 13, 45, 48, 50, 68, 79, 87, 88, 90, 100, 107, 113, 114, 125, 137, 144, 148, 158, 161, 162, 163, 164, 170, 186, 209, 211, 224, 229, 230, 231, 232, 233, 234, 246, 249, 261. Fixed list: zones where over half of drop-offs since January 5, 2025 carried `cbd_congestion_fee`. Every other record is "elsewhere".

| Metric | Formula | Granularity | Filters | Source |
|---|---|---|---|---|
| Trips (Q1, Q3, Q9) | Count of records | One row per year, neighborhood or destination group | Counted trip; Jan–Sep of each year | trip.trip_id, pickup_at, total_amount |
| Year-over-year change in trips (Q1, Q9) | (trips this year ÷ trips year before − 1) × 100; Q1 also 2026 against 2023 | One row per year (Q9: per year and destination group) | Counted trip; Jan–Sep | trip.pickup_at, total_amount, dropoff_zone_id |
| Monthly year-over-year change (Q2) | (trips in month ÷ trips in same month a year earlier − 1) × 100 | One row per month, Jan 2024–Sep 2026 | Counted trip | trip.pickup_at, total_amount |
| Speeding-up test (Q2) | Simple average of the monthly change for Jul–Sep 2026 minus that for Apr–Jun 2026; below 0 means speeding up | One row | Counted trip | trip.pickup_at, total_amount |
| Trips and revenue lost (Q3) | 2026 minus 2023, for trips and for revenue; top 10 by most trips lost | One row per pickup neighborhood | Named neighborhood; Jan–Sep; trips use counted trip, revenue uses all records | trip.pickup_zone_id, pickup_at, total_amount, fare_amount, extra; zone.zone_id, zone_name, borough |
| Revenue change (Q4) | (2026 revenue ÷ 2023 revenue − 1) × 100; top 10, highest first | One row per pickup neighborhood | Qualifying neighborhood; Jan–Sep | trip.pickup_zone_id, pickup_at, fare_amount, extra; zone.zone_id, zone_name, borough |
| Revenue per mile (Q5, Q8) | sum of revenue ÷ sum of distance_miles | One row per pickup neighborhood or pickup hour | Distance record; Jan–Sep 2026; Q5 qualifying neighborhoods | trip.pickup_zone_id, pickup_at, distance_miles, fare_amount, extra, total_amount |
| Not worth the effort (Q5, Q8) | Flag when revenue per mile ≤ 85% of company revenue per mile | One row per qualifying neighborhood or hour | Company figure: all distance records, Jan–Sep 2026, every neighborhood | Same as revenue per mile |
| Average trips per day by hour (Q6) | trips in the hour ÷ 273 calendar days | One row per pickup hour (0–23) | Counted trip; Jan–Sep 2026 | trip.pickup_at, total_amount |
| Average trips per day by weekday (Q7) | trips on the weekday ÷ number of those weekdays in the period | One row per weekday | Counted trip; Jan–Sep 2026 | trip.pickup_at, total_amount |
| Lower Manhattan share of trips (Q10) | lower Manhattan trips ÷ all trips × 100 | One row per year (2024, 2026) | Counted trip; Jan–Sep | trip.dropoff_zone_id, pickup_at, total_amount |
| Lower Manhattan share of revenue (Q10) | lower Manhattan revenue ÷ all revenue × 100 | One row per year (2024, 2026) | All records; Jan–Sep | trip.dropoff_zone_id, pickup_at, fare_amount, extra |

## Data sources

Database `streetfare`, data from January 1, 2023 to September 30, 2026.

| Table | Columns used |
|---|---|
| trip | trip_id, pickup_at, pickup_zone_id, dropoff_zone_id, distance_miles, fare_amount, extra, total_amount, cbd_congestion_fee (to build the lower Manhattan list) |
| zone | zone_id, zone_name, borough |

## Screens and interactions

| Screen | Framed questions | Shows | Filters |
|---|---|---|---|
| 1. Ridership trend | 1, 2 | Size of the decline by year, and whether it is speeding up | None |
| 2. Neighborhoods | 3, 4, 5 | Where trips were lost, where revenue held up, which neighborhoods are not worth the effort | Borough (dropdown, default "All boroughs") |
| 3. Hours and days | 6, 7, 8 | Busiest hours and weekdays, which hours are not worth the effort | None |
| 4. Congestion fee | 9, 10 | Lower Manhattan against elsewhere, and the share of business at stake | None |

The borough filter limits the three neighborhood lists to the chosen borough (up to 10 rows for questions 3 and 4). The 1,000-trip minimum and the company-wide revenue per mile do not change with the filter.

## Acceptance criteria

## Out of scope

