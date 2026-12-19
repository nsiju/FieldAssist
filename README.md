# FieldAssist - Smart BDM Field Assistant

FieldAssist is a mobile-friendly MVP for Business Development Managers (BDMs) who manage Apple iPhone retail outlets across Tamil Nadu.

## Business Problem

The distributor has 800 registered outlets, with about 290 actively purchasing in a typical month. Twelve BDMs manage territories, but manual visit logs are unreliable. Management cannot clearly see which outlets need attention, whether useful conversations occurred or whether BDMs are prioritizing the right outlets.

The application is designed for BDM field use, not only for management reporting.

## Proposed Solution

FieldAssist provides a deterministic end-to-end workflow:

1. Select a BDM and view the assigned territory.
2. Review ranked outlets for that territory.
3. Search outlets and filter by priority.
4. Open an outlet profile with billing, visits and business context.
5. Use a personalized conversation checklist.
6. Record manually reported visit outcomes in SQLite.
7. Review pending follow-ups and recently recorded visits.

The application does not claim that a manual record verifies physical presence.

## Implemented Features

- BDM selection and normalized territory display.
- Territory-based outlet recommendations.
- Explainable High, Medium and Low priority levels.
- Search and priority filtering.
- Outlet profile with owner/outlet master details, monthly billing, month-over-month comparison, historical visits and business insights.
- Plotly billing chart with explicit-zero and missing-data distinctions.
- Deterministic, category-aware conversation checklist with at most five points.
- Per-BDM/per-outlet checklist completion and response state in Streamlit.
- SQLite visit recording with actual local recording timestamps.
- Optional voluntary next-order units and value.
- Pending and overdue follow-up display.
- Separate treatment of newly recorded visits and historical CSV visits.

## Architecture

```text
app.py                         Streamlit UI and session state
src/data_loader.py             CSV loading, parsing and validation
src/prioritisation.py          Explainable BDM recommendation engine
src/outlet_analysis.py         Billing timelines, comparisons and insights
src/conversation_checklist.py  Deterministic discussion prompts
src/visit_repository.py        SQLite persistence and follow-up queries
tests/                         Pytest coverage
data/                          Supplied CSV files and local SQLite database
```

Technology:

- Python
- Streamlit
- Pandas
- Plotly
- SQLite
- Pytest

No external API, machine learning service, authentication service or secret is required.

## Dataset Description

| File | Purpose | Key fields |
|---|---|---|
| `data/bdms.csv` | BDM master | BDM Code, Name, Territory |
| `data/outlets.csv` | Outlet master | Outlet Code, Outlet Name, Type, Town, Status |
| `data/billing-monthly.csv` | Monthly billing extract | Outlet Code, Month, Units, Value |
| `data/visit-log.csv` | Historical visit records | Visit ID, BDM Code, Outlet Code, Visit Date, Purpose, Remarks |

Observed dataset ranges:

- 12 BDMs.
- 820 outlets.
- 2,142 billing rows from 2026-02 through 2026-07.
- 5,904 historical visits from 2026-05-01 through 2026-07-31.
- 492 outlets have at least one billing row.
- 328 outlets have no billing row in the extract.

Original CSV files are read-only in application code and are not modified.

## Recommendation Logic

Historical analysis uses 2026-07-31 as the reference date because the supplied visit period ends on that date and the billing period ends in July 2026.

The explainable integer score is documented in `PRIORITISATION.md`. Main rules:

- Confirmed latest-month zero billing: 25 points.
- Month-on-month decline of at least 30 percent: 25 points.
- Decline of 10 to under 30 percent: 15 points.
- Latest positive month at least 35 percent below the outlet average: 15 points.
- Top-quartile historical contribution: 20 points.
- Above-median historical contribution: 10 points.
- Missing billing history: 10 points.
- Inactive, dormant or hold status: 15 points.
- No or old historical visit: 5 to 20 points.

Priority bands:

- High: 70 or more.
- Medium: 40 to 69.
- Low: 0 to 39.

Month-on-month changes are only calculated for months exactly one calendar month apart. Missing intermediate months are displayed as missing and do not create a false percentage.

## Territory and Join Assumptions

The CSV files do not contain a direct outlet-to-BDM assignment field. The application therefore maps an outlet to a BDM through normalized outlet town and BDM territory.

Common aliases include:

- Madras -> Chennai
- Mdu -> Madurai
- CBE -> Coimbatore
- Tiruchirappalli -> Trichy
- Nellai -> Tirunelveli
- Tanjore -> Thanjavur

This is a territorial approximation, not proof of an exclusive or contractual outlet assignment.

## Missing-Billing Semantics

- `Value = 0` is shown as confirmed zero billing.
- An absent month/outlet combination is missing billing data.
- An outlet with no billing rows has no billing history.
- Missing billing is not automatically converted to confirmed inactivity or zero sales.

## Setup and Execution

Prerequisites:

- Windows 10/11 or a similarly capable development environment.
- Python 3.11 or 3.12.
- Internet access for the first Python package installation.

From the project directory:

```bat
run_app.bat
```

The batch file creates `.venv`, installs `requirements.txt`, and launches Streamlit.

Manual equivalent:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

Open `http://localhost:8501`.

Tests:

```bat
.venv\Scripts\python.exe -m pytest -q
```

## Deployment on Streamlit Community Cloud

Suitable repository settings:

- Main file: `app.py`
- Python: supported current runtime
- Dependencies: `requirements.txt`
- Streamlit configuration: `.streamlit/config.toml`

The repository has not been deployed by this work. Deployment should be performed only after the repository is pushed to a supported GitHub repository and a Streamlit Community Cloud app is created.

### SQLite Limitations in Cloud Hosting

The application stores newly recorded visits in `data/fieldassist.db`. On Streamlit Community Cloud:

- The local filesystem may be ephemeral or reset when the app restarts or is redeployed.
- A SQLite database is not guaranteed to be shared across separate app instances or containers.
- Local SQLite should not be treated as durable multi-user storage.
- Before production use, replace SQLite with hosted PostgreSQL or an equivalent durable database.

For a submission demo, local SQLite persistence and automatic repository restart retrieval are sufficient.

## Known Limitations

- Territory mapping is approximate because no direct outlet-BDM assignment exists.
- Historical visit territory mismatches are possible and are not silently rewritten.
- Billing may be sparse and missing rows are not proof of inactivity.
- The billing and visit data are historical through July 2026.
- The MVP has no authentication or role permissions.
- The follow-up screen treats every non-null follow-up date as pending; it has no separate completed/cancelled status.
- Manual visit recording does not verify physical presence.
- No GPS, QR verification, route optimization or real-time inventory is included.
- Actual mobile-device visual testing was not completed.

## Deliberately Excluded Features

- GPS verification.
- QR/outlet verification.
- Authentication and user accounts.
- Route optimization.
- Complex management analytics.
- ML-based predictions.
- External messaging or payment APIs.
- Live stock or inventory feeds.

## Future Improvements

- Add durable hosted database storage.
- Add explicit follow-up completion and cancellation states.
- Add formal outlet-BDM assignments when available.
- Add audit timestamps and edit history for visit records.
- Add offline data capture and synchronization.
- Add outlet-level alerts and BDM route planning.
- Add role-based access and authentication.
- Replace approximate territory mapping with authoritative assignments.

## Additional Documents

- `DATA_ANALYSIS.md`: source data findings and assumptions.
- `PRIORITISATION.md`: recommendation weights and thresholds.
- `DEVELOPMENT_AUDIT.md`: independent audit findings and corrections.
- `DEMO.md`: five-minute demonstration script.
