# FieldAssist Independent Development Audit

Audit date: 2026-12-19

## Scope

This audit reviewed:

- The original four CSV files.
- Data loading and joins.
- Billing and prioritisation calculations.
- Conversation checklist generation.
- Streamlit state and navigation.
- SQLite persistence and duplicate handling.
- Follow-up retrieval.
- Hardcoded paths and values.
- Existing and newly added automated tests.

The live Streamlit application was checked over HTTP after the corrections.

## Executive Summary

The core data relationships, billing totals and primary-key joins are internally consistent. No inflated billing joins or duplicate billing composite keys were found. A genuine month-on-month gap defect was found and corrected: missing intermediate billing months could be compared as if they were adjacent months. The follow-up repository also omitted overdue records; it was corrected to retrieve all pending follow-ups, including overdue ones.

The audit also corrected two UI/state concerns:

- The "Open outlet profile" button did not change Streamlit tabs, so it was renamed and given an explicit selection instruction.
- Checklist state keys were expanded to include both BDM and outlet, preventing state from leaking across BDM selections.

No fabricated data, secret, or machine-specific absolute path was found in application source.

## Validation Results

- Final automated test result: **30 passed**.
- Python compilation: `app.py`, `src`, and `tests` compiled successfully.
- Live Streamlit HTTP check: `200 OK` on `http://127.0.0.1:8501`.
- SQLite integrity: `ok`.
- Current SQLite database visit count before test inserts: `0`.

## Dataset Integrity

### Joins

Validated relationships:

- `outlets.Outlet Code` is the master key.
- `billing-monthly.Outlet Code` joins to the outlet master.
- `visit-log.Outlet Code` joins to the outlet master.
- `visit-log.BDM Code` joins to `bdms.BDM Code`.

Evidence:

- 820 unique outlet codes.
- 492 distinct outlets with billing records.
- 819 distinct outlets in visit history.
- 2,142 billing rows reference known outlets.
- 5,904 visits reference known outlets and known BDM codes.
- No duplicate outlet, BDM or visit primary-key records.
- No duplicate `(Outlet Code, Month)` billing records.

No join was found that would multiply billing or visit rows.

### Billing Totals

- The billing engine sums only one row per outlet/month after duplicate-key rejection.
- No billing row is duplicated in the supplied CSV.
- The latest month has 285 rows: 279 positive and 6 explicitly zero.
- 328 outlets have no billing row in the supplied extract.
- Missing billing remains distinct from explicit zero billing.

No inflated billing total or unjustified zero conversion was found.

### Month-on-Month Calculations

Genuine issue corrected:

- Root cause: prioritisation and billing comparison logic could select the previous available record even if an intermediate month was absent.
- Evidence: 30 missing-month gaps occurred across 29 outlets.
- Example: `OA0098` has 2026-05 billing followed by 2026-07 billing, with no 2026-06 row.

Correction:

- Month-on-month changes are now calculated only when the two recorded months are exactly one calendar month apart.
- If a month is absent, the change and percentage are returned as `None`/missing instead of a false comparison.
- Prioritisation, conversation prompts and business insights use the same calendar-gap rule.
- The billing chart uses a timeline that preserves missing months as gaps rather than inventing a value.

Verification:

- Added `test_missing_intermediate_month_is_not_treated_as_mom`.
- Added `test_missing_intermediate_month_does_not_create_mom_recommendation`.
- Both pass.

### Missing Data

Handling is consistent:

- Missing outlet status becomes `unknown` and does not add inactive status points.
- Missing billing history produces a low number of data-gap indicators but is not labelled confirmed zero.
- Missing visit history adds a small visit-history point only.
- Missing outlet names are presented as "Name unavailable."
- Missing coordinates and credit terms are not used in recommendations.

No fabricated payment, balance, GPS or inventory information was found.

## Territory Mapping

Each outlet is assigned to a canonical territory using the outlet town and normalized aliases. All 820 outlets mapped to a canonical territory.

There is no direct outlet-to-BDM assignment field. The implementation clearly treats territory mapping as an approximation and does not claim formal assignment.

Historical visit mismatch analysis found 286 of 5,904 visit records where outlet territory differed from the recorded BDM territory. These records are retained as historical visit data; they do not reassign the outlet or rewrite the CSV.

No incorrect territory join was found in the BDM ranking path. Ranking selects outlets whose normalized town territory matches the selected BDM territory.

## Prioritisation

The engine uses the documented additive weights and historical reference date:

- 2026-07-31 is derived from and consistent with the end of supplied visit history.
- It is not replaced with the present date.
- Confirmed zero billing is distinct from missing billing.
- Percentage changes use only valid positive previous denominators.
- The six-month total is summed from unique billing keys.
- Historical top-quartile and median calculations are based on positive outlet totals.
- Missing status and missing billing do not produce automatic high priority.

An example audit trace confirmed:

- `OA0006` latest 2026-06 billing: ₹1,161,000 to ₹372,000.
- Correct MoM change: -67.9587%.
- Priority: 50, Medium.
- The existing unit test and manual trace agree.

No arbitrary business logic or false payment inference was found.

## Historical Dates

Evidence:

- Billing range: 2026-02-01 through 2026-07-01.
- Visit range: 2026-05-01 through 2026-07-31.
- Visit dates were parsed with mixed formats and no invalid dates remained.
- Newly recorded visits use `datetime.now().isoformat(timespec="seconds")`.
- Follow-up dates are compared against the local recording date.

No historical recommendation uses the real current date as a substitute for the supplied-data reference date.

## Conversation Checklist

The checklist module produces at most five unique deterministic points. It varies by:

- Billing decline.
- Explicit zero billing.
- Missing billing history.
- Outlet status.
- Historical visit purpose or remark.
- Outlet category.

Actual values are included for `OA0006` and `OA0038`. There are no outstanding-balance or unsupported stock claims.

Explicit-zero logic is evaluated before general decline logic. This prevents `OA0038` from being described only as a decline and ensures it gets restart-the-relationship questions.

Existing checklist tests and the new actual-profile tests pass.

## SQLite and Visit Recording

Verified behavior:

- `recorded_visits` uses `visit_id` as primary key.
- `submission_key` is unique.
- Inserts use parameterized SQL.
- `visit_id` and `submission_key` duplicate attempts return unsuccessful insertion rather than duplicate rows.
- Recorded timestamps use actual local application time.
- Recorded visits remain available after repository restart.
- JSON stores completed items and checklist responses.
- Optional order units and values reject negative values.
- Follow-up dates cannot precede the recording date.

Genuine follow-up issue corrected:

- Root cause: `get_pending_followups` filtered for follow-up dates at or after the reference date, hiding overdue actions.
- Correction: it now returns every non-null follow-up for the selected BDM, ordered by due date.
- The UI labels each item as due today, due in N days or overdue.

Verification:

- Added and passed `test_overdue_followup_remains_pending`.
- Existing persistence, duplicate and workflow tests pass.
- A separate database instance reopened successfully and found its inserted records.
- SQLite `integrity_check` returned `ok`.

## Streamlit State and Navigation

Genuine issue corrected:

- The priority-list button set a profile session value but did not change the Streamlit tab. It has been renamed to "Select for outlet profile" and gives an explicit instruction to open the profile tab.
- Checklist session keys now include BDM code and outlet code, not only outlet code.
- Confirmation is shown from session state only after successful insertion, then cleared.
- Submission keys are regenerated after successful insertion.
- Re-selecting an outlet updates the profile via the outlet selectbox.

The following were verified as safe:

- BDM selection resets a selected outlet that is outside the newly selected territory.
- Newly recorded visits are displayed separately from historical CSV visits.
- Every success confirmation explicitly says manual recording does not claim physical presence.

No duplicate visit submission path was found in the repository or UI workflow.

## Manual End-to-End Trace: OA0006

1. Original outlet master record:
   - Code: `OA0006`
   - Name: `Bharath Telecom`
   - Town: `trichy`
   - Territory: `Trichy`
   - Category: `Premium Reseller`
   - Status: `active`

2. Original billing records:
   - 2026-02: ₹1,161,000
   - 2026-03: ₹682,000
   - 2026-04: ₹1,428,000
   - 2026-05: ₹1,161,000
   - 2026-06: ₹372,000

3. Priority calculation:
   - Latest month: 2026-06
   - Latest-to-previous MoM: -67.9587%
   - Score: 50
   - Level: Medium

4. Checklist:
   - Billing-change explanation.
   - Decline recovery action.
   - Historical follow-up remark.
   - Premium Reseller-specific prompt.
   - Next-action prompt.

5. Visit recording test:
   - BDM: `BDM009`
   - Outlet: `OA0006`
   - Unique temporary visit ID: `FA-OA0006-AUDIT`
   - Result: inserted and retrieved using the SQLite repository.

The test used a temporary database, not the live `data/fieldassist.db`.

## Mobile and Usability

Positive observations:

- Streamlit layout is responsive.
- Priority cards use large readable text and compact details.
- Search and priority filtering are available in one screen.
- Profile details are organized into sections instead of a crowded dashboard.
- Plotly chart is configured to use container width.

This audit did not claim a physical mobile-device visual test. The mobile breakpoint CSS was present, but visual verification on actual iOS/Android devices was not completed.

## Dependency Audit

Direct dependencies are necessary for the implemented stack:

- `pandas`
- `streamlit`
- `plotly`
- `pytest`

No paid service, API key or unnecessary ML framework is present.

## Hardcoded Values and Paths

- No machine-specific absolute path is used in source.
- Application paths are resolved from `Path(__file__).resolve().parent`.
- The SQLite database is stored relative to the application workspace.
- The historical reference date is a data-derived documented constant, not a current runtime substitution.
- Actual outlet names and billing values are read from CSV files.
- UI tests and documentation include representative values, but application code does not hardcode them.

## Remaining Limitations

- Territory mapping is approximate because no direct outlet-BDM assignment column exists.
- Historical visit territory mismatches should be retained as data quality limitations.
- Missing billing is not confirmed inactivity.
- The supplied billing extract ends in July 2026.
- Historical visits do not prove live or current physical presence.
- The follow-up feature has no separate completion/status field; it currently treats every non-null follow-up date as pending. This is adequate for the MVP but should become explicit follow-up completion/status in a later phase.
- No QR, GPS, authentication or route optimisation was implemented.
- Visual testing on real mobile devices remains recommended but was outside this code audit.
