# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | #8 |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | #9, #10, #11, #12, #13, #14, #15, #16, #17 |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | #18, #19, #20, #21, #53, #54, #55, #56 |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | #22 |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | #23, #24 |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | #25, #57, #58, #59 |

## Critical path

Each line reads "this Issue needs these merged first."

- **#8** Connect and hello-world deploy: blocks everything.
- **#9** Shared rules (counted trip, revenue with the Myle estimate) and yearly trips: needs #8; blocks every other data-layer task.
- **#10** monthly change, **#11** neighborhood losses, **#12** revenue held up, **#13** revenue per mile, **#14** trips per day, **#16** lower Manhattan change, **#17** lower Manhattan shares: each needs #9, and they can be built in any order.
- **#15** Hours not worth the effort: needs #13.
- **#18** Ridership trend screen and the page list: needs #9, #10; blocks the other screens.
- **#19** Neighborhoods screen: needs #11, #12, #13, #18. **#20** Hours and days screen: needs #14, #15, #18. **#21** Congestion fee screen: needs #16, #17, #18.
- **#22** Borough filter: needs #19.
- **#23** Polish: needs #20, #21, #22. **#24** Final deploy: needs #23.
- **#25** Make it yours: needs #23, #24.

Longest chain: #8 → #9 → #13 → #15 → #20 → #23 → #24 → #25.

---

## Dashboard review

When the dashboard is finished, Chris Tsimbinos runs the final review (in place of the Pitch Lead). Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

- 2026-12-08: fixes in #53, #54, #55, #56, #57, #58, #59
- 2026-12-08: review completed by Andrew Nguyen; every fix (#53–#59) is closed. The dashboard is complete.
