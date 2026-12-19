# FieldAssist Data Analysis

## Scope

This document records the results of the Phase 1 inspection of the four supplied CSV files. It describes only observed data, not projected or fabricated values. The original CSV files are preserved unchanged.

## Source Files

| File | Records | Unique entity |
|---|---:|---|
| `data/bdms.csv` | 12 | 12 BDM codes |
| `data/outlets.csv` | 820 | 820 outlet codes |
| `data/billing-monthly.csv` | 2,142 | 492 billed outlet codes |
| `data/visit-log.csv` | 5,904 | 5,904 visit IDs; 819 outlet codes |

There are no duplicate full records in any file. The only valid expected keys are unique:

- BDM: `BDM Code`
- Outlet: `Outlet Code`
- Visit: `Visit ID`
- Billing: composite `(Outlet Code, Month)`

No BDM, outlet, or visit primary-key duplicates were found. There are no duplicate billing `(Outlet Code, Month)` records. A full-record duplicate count and composite-key duplicate count were validated by the loader.

## Actual Columns and Types

Pandas infers or explicitly loads the following data types:

### `bdms.csv`

| Column | Loaded type |
|---|---|
| `BDM Code` | string |
| `Name` | object |
| `Territory` | object |
| `Phone` | string |
| `Joined` | object |

### `outlets.csv`

| Column | Loaded type |
|---|---|
| `Outlet Code` | string |
| `Outlet Name` | object |
| `Type` | object |
| `Town` | object |
| `Owner Name` | object |
| `Phone` | string |
| `Onboarded` | object |
| `Credit Days` | object |
| `Latitude` | float64 |
| `Longitude` | float64 |
| `Status` | object |

### `billing-monthly.csv`

| Column | Loaded type |
|---|---|
| `Outlet Code` | string |
| `Month` | object, parsed to month start |
| `Units` | int64 |
| `Value` | int64 |

### `visit-log.csv`

| Column | Loaded type |
|---|---|
| `Visit ID` | string |
| `BDM Code` | string |
| `BDM Name` | object |
| `Outlet Code` | string |
| `Outlet Name` | object |
| `Visit Date` | object, parsed with mixed formats |
| `Check In` | object |
| `Duration (mins)` | float64 |
| `Purpose` | object |
| `Remarks` | object |

The loader adds parsed date columns and normalized territory/status columns. It does not overwrite source columns or source files.

## Missing Values

| Dataset | Missing values |
|---|---|
| BDMs | Phone: 1 |
| Outlets | Outlet Name: 9; Phone: 57; Credit Days: 108; Latitude: 108; Longitude: 108; Status: 77 |
| Billing | No missing values |
| Visits | Outlet Name: 231; Check In: 14; Duration: 811; Purpose: 534; Remarks: 2,262 |

Missing outlet status is preserved as `unknown`, not converted into a positive or negative business condition. Missing billing and actual zero billing are handled separately.

## Relationships and Joins

- `billing-monthly.csv.Outlet Code` joins to `outlets.csv.Outlet Code`.
- `visit-log.csv.Outlet Code` joins to `outlets.csv.Outlet Code`.
- `visit-log.csv.BDM Code` joins to `bdms.csv.BDM Code`.
- All 2,142 billing rows reference known outlets.
- All 5,904 visits reference known outlets and known BDM codes.
- The data has no outlet-to-BDM assignment column.

## BDM-to-Outlet Mapping

Mapping is feasible only through normalized outlet town and BDM territory. The loader normalizes punctuation/case and aliases common town spellings, including:

| Alias examples | Canonical territory |
|---|---|
| Madras, Chennai | Chennai |
| Mdu, Madurai | Madurai |
| Tiruppur, Tirupur | Tirupur |
| Cbe, Coimbatore | Coimbatore |
| Tiruchirappalli, Trichy | Trichy |
| Nellai, Tirunelveli | Tirunelveli |
| Tanjore, Thanjavur | Thanjavur |

All 820 outlets were assigned to one of the 12 canonical territories. Territory outlet counts are:

| Territory | Outlets |
|---|---:|
| Chennai | 61 |
| Coimbatore | 85 |
| Dindigul | 64 |
| Erode | 70 |
| Karur | 81 |
| Madurai | 67 |
| Salem | 67 |
| Thanjavur | 51 |
| Tirunelveli | 66 |
| Tirupur | 55 |
| Trichy | 73 |
| Vellore | 80 |

This is a documented territorial approximation. It is not evidence of a formal or exclusive outlet assignment. Some historical visits (286 of 5,904) are in a territory not matching the assigned BDM territory. The application must therefore treat these visits as historical records and not silently reassign outlets.

## Billing Date Range and Sparsity

Billing records span:

- First month: `2026-02-01`
- Last month: `2026-07-01`
- Months: 6

| Month | Billing rows | Positive-billing outlets | Zero-billing rows |
|---|---:|---:|---:|
| 2026-02 | 466 | 457 | 9 |
| 2026-03 | 421 | 413 | 8 |
| 2026-04 | 362 | 356 | 8 |
| 2026-05 | 322 | 314 | 8 |
| 2026-06 | 286 | 282 | 4 |
| 2026-07 | 285 | 279 | 6 |

Across all billing rows, 2,101 have positive `Value` and 41 have value `0`. There are 328 outlets with no billing row in any month. A later-month absence is not equivalent to confirmed zero billing because the dataset is sparse and contains explicit zero rows. It can indicate **no recorded billing** in the six-month billing extract, not a verified payment or sales fact.

## Visit Date Range

Historical visits span `2026-05-01` through `2026-07-31`. Dates using `DD/MM/YYYY`, `YYYY-MM-DD`, and `YYYY-M-D`-style values were parsed successfully. There are no invalid visit dates.

The historical purpose field is inconsistent in capitalization and spacing. Observed values include `Routine visit`, `routine`, `Follow up`, `followup`, and `New onboarding`. Recommendations and checklists must normalize these values before use.

## Outlet Categories and Statuses

### Categories

| Category | Outlets |
|---|---:|
| General Trade | 444 |
| Mobile Specialist | 222 |
| Premium Reseller | 111 |
| Multi-Yard | 43 |

### Normalized statuses

| Status | Outlets |
|---|---:|
| Active | 421 |
| Dormant | 170 |
| Hold | 79 |
| Unknown/missing | 77 |
| Inactive | 73 |

There are four status values plus missing status. Values are normalized to lowercase by the loader. Unknown status is not assumed to mean inactive.

## Data Quality Issues Affecting Recommendations

1. The outlet-master and BDM datasets do not contain a direct BDM/outlet assignment.
2. Town names vary in spelling and case; alias normalization is necessary.
3. 286 of 5,904 historical visits are outside the assigned territory implied by the outlet town. These may reflect historical cross-territory work or mapping noise.
4. 328 outlets have no billing history.
5. 41 billing rows are explicit zero values; absence of a billing row is not the same as zero.
6. 77 outlet statuses are missing.
7. 108 outlets lack coordinates and credit terms; these fields must not drive recommendations.
8. Visit purpose and outlet status contain inconsistent formatting.
9. 811 visits lack duration and 2,262 lack remarks.
10. Outlet names and phone fields have missing values.
11. Billing history ends in July 2026; it is stale relative to later execution dates. A supplied-data reference date must be used for historical analysis.
12. Historical visits do not prove future outlet state and must not be presented as live GPS-verifiable visits.

## Supported Requested Features

The available data supports:

- BDM selection and territory display.
- Territory-based outlet discovery, with clearly documented assumptions.
- Priority rules based on status, billing presence, recent billing, billing trend, historical contribution, and visit recency.
- Monthly billing charting and month-on-month changes.
- Historical billing insights with missing versus zero distinction.
- Historical visit remarks and purposes.
- Deterministic category/status/performance-based conversation checklists.
- Recording newly reported visit outcomes in SQLite.
- Follow-up lists using newly recorded data and historical follow-up context.

The data does not support independently verified:

- GPS presence or visit authentication.
- Payment balances or credit exposure.
- Exact route optimization.
- Formal outlet ownership or assigned territory without a direct field.
- Real-time stock or inventory levels.
- Phone or email outreach because some fields are missing.

## Reference-Date Assumption

Historical recommendations should use the end of the supplied visit period, **2026-07-31**, as the reference date. That avoids using the real current date to falsely infer an outlet was inactive for a long period when the supplied data simply ends earlier.

Newly recorded visits should use the actual local date and time in SQLite.
