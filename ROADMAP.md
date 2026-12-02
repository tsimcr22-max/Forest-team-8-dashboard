# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | |

## Critical path

<Which Issues block which; filled in from the spec.>

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>

## Task draft

| # | Phase | Task | AC IDs / task criteria | Tests that prove it | Depends on | Assignee |
|---|---|---|---|---|---|---|
| T1 (#8) | 1 | Connect to `streetfare` and deploy a hello-world | App shows the database name locally and on Community Cloud; no secrets in Git | Tests: none new; the full suite stays green | — | nguyenand18 |
| T2 (#9) | 2 | Shared rules (counted trip, revenue incl. Myle estimate); yearly trips and change | AC-1, AC-2 | test_ac1_trips_by_year_reconcile, test_ac2_yearly_change_reconciles, test_revenue_includes_myle_estimate | T1 | nguyenand18 |
| T3 (#10) | 2 | Monthly year-over-year change and speeding-up test | AC-3, AC-4 | test_ac3_monthly_change_reconciles, test_ac4_speeding_up_test | T2 | avank26-source |
| T4 (#11) | 2 | Neighborhood trips and revenue lost (borough parameter) | AC-5 | test_ac5_losses_reconcile | T2 | tsimcr22-max |
| T5 (#12) | 2 | Neighborhood revenue held up, 1,000-trip minimum (borough parameter) | AC-6 | test_ac6_held_up_reconciles | T2 | nguyenand18 |
| T6 (#13) | 2 | Revenue per mile: company figure, flagged neighborhoods (borough parameter) | AC-7 | test_ac7_flagged_neighborhoods_reconcile | T2 | avank26-source |
| T7 (#14) | 2 | Average trips per day by hour and by weekday | AC-9, AC-10 | test_ac9_trips_per_hour_reconcile, test_ac10_trips_per_weekday_reconcile | T2 | tsimcr22-max |
| T8 (#15) | 2 | Hours not worth the effort | AC-11 | test_ac11_flagged_hours_reconcile | T6 | marleygrant |
| T9 (#16) | 2 | Lower Manhattan vs elsewhere, and the verdict | AC-12, AC-14 | test_ac12_lower_manhattan_change_reconciles, test_ac14_gap_and_verdict | T2 | avank26-source |
| T10 (#17) | 2 | Lower Manhattan share of trips and revenue | AC-13 | test_ac13_shares_reconcile | T2 | tsimcr22-max |
| T11 (#18) | 3 | Ridership trend screen and the page list | AC-1, AC-2, AC-3, AC-4 | test_ac1..ac4_*_on_screen | T2, T3 | mica-creo |
| T12 (#19) | 3 | Neighborhoods screen | AC-5, AC-6, AC-7 | test_ac5..ac7_*_on_screen | T4, T5, T6, T11 | mica-creo |
| T13 (#20) | 3 | Hours and days screen | AC-9, AC-10, AC-11 | test_ac9..ac11_*_on_screen | T7, T8, T11 | marleygrant |
| T14 (#21) | 3 | Congestion fee screen | AC-12, AC-13, AC-14 | test_ac12..ac14_*_on_screen | T9, T10, T11 | marleygrant |
| T15 (#22) | 4 | Borough filter on Neighborhoods | AC-8 | test_ac8_queens_filter | T12 | avank26-source |
| T16 (#23) | 5 | Polish: every style rule holds; delete `mockup.py` | Review against `design.md` passes; `mockup.py` is gone | Tests: none new; the full suite stays green | T13, T14, T15 | mica-creo |
| T17 (#24) | 5 | Final deploy and live link in the README | The README's live link opens the app; live numbers match AC-1 | Tests: none new; the full suite stays green | T16 | tsimcr22-max |
| T18 (#25) | 6 | Make it yours | `## Make it yours` in `design.md` on `main` says what the team made its own; the app opens on a cover page with the database's name and the stakeholder brief, word for word; the full suite passes | Any new number on screen gets a reconciliation test; the full suite stays green | T16, T17 | marleygrant |
