# Outlet Prioritisation Rules

## Purpose

The prioritisation engine ranks outlets for a BDM using only supplied CSV data. It does not infer GPS presence, purchases, payments, or formal assignments that are not present in the data.

## Historical Reference Date

The engine uses **2026-07-31**, the end of the supplied historical visit period. The billing extract ends at 2026-07-01 and the visit extract ends at 2026-07-31.

Newly recorded visits are handled elsewhere and must use their actual date/time; they must not be added to historical recommendations as if they were in the supplied CSV.

## Territory Mapping

Because there is no outlet-to-BDM assignment field, an outlet is relevant to a BDM when its normalized outlet-town territory matches the BDM territory. Town aliases are documented in `DATA_ANALYSIS.md`.

This is a territorial approximation, not proof of an exclusive or contractual assignment.

## Scoring Model

The score is a sum of independently explainable rules. It is not a percentage or a probability.

| Rule | Points |
|---|---:|
| Latest billing row explicitly reports zero | 25 |
| Month-on-month decline of at least 30% | 25 |
| Month-on-month decline of 10% to under 30% | 15 |
| Latest positive billing at least 35% below observed average | 15 |
| Top-quartile historical billing contribution among positive-total outlets | 20 |
| Historical contribution at or above the median among positive-total outlets | 10 |
| Last billing row is at least two calendar months before the reference month | 20 |
| Outlet has no billing history in the extract | 10 |
| Status is inactive, dormant or hold | 15 |
| Last visit is at least 60 days before the reference date | 20 |
| Last visit is 31 to 59 days before the reference date | 10 |
| No historical visit record exists in the extract | 5 |

The engine does not add points for a missing billing month. Missing monthly records remain separate from explicit zero records.

## Priority Levels

| Level | Score |
|---|---|
| High | 70 or above |
| Medium | 40 to 69 |
| Low | 0 to 39 |

These are operational bands, not a predicted probability of churn or an estimate of revenue risk.

## Threshold Assumptions

- A 30% decline is treated as a material negative change.
- A 10% to 29.9% decline is treated as a moderate negative change.
- The latest positive month being at least 35% below the outlet's observed average indicates meaningful deterioration.
- Top quartile and median are calculated across outlet totals with positive total billing.
- Two or more calendar months between the last billing row and the reference month is an inactivity signal. A one-month gap is not automatically labelled inactivity because the extract is sparse.
- Visit gaps are measured from the historical reference date.
- Missing visit history adds only 5 points; it is not treated as proof of a visit gap.
- Missing outlet status adds no status points.
- Missing billing history adds only 10 points; it cannot by itself create a High priority.

## Billing Semantics

- A row with `Value = 0` is an explicit confirmed-zero billing record.
- An absent outlet-month row is missing data, not zero billing.
- An outlet with no rows in the extract is described as having no billing history.
- The engine compares the latest two available months for month-on-month change.
- A previous value of zero or the latest value of zero is not used to calculate a percentage change with an invalid denominator.
- Negative or duplicate billing inputs are prevented by loader or engine validation.

## Output

Each recommendation includes:

- Outlet code and master details.
- Integer priority score and priority level.
- Specific recommendation reasons.
- Latest billing status, month, value, units and month-on-month change.
- Observed billing average and historical contribution.
- Last historical visit and reference-date gap.
- A deterministic suggested business action.

## Manual Verification Examples

The following actual outlets can be inspected directly after running the module:

| Outlet | Territory | Main observed condition |
|---|---|---|
| `OA0006` | Trichy | Active; June 2026 billing was 372,000 versus 1,161,000 in May |
| `OA0038` | Tirupur | Active; explicit July 2026 billing value of zero after 158,000 in June |
| `OA0443` | Salem | Inactive; no billing history in the supplied extract |

These examples cover a positive-to-positive decline, an explicit zero, and missing billing data.

Manual execution of the implementation produced:

- `OA0006`: score 50, Medium; latest observed billing 372,000 in 2026-06, down 67.96% from 1,161,000 in 2026-05.
- `OA0038`: score 50, Medium; latest observed billing is an explicit zero in 2026-07, down 100% from 158,000 in 2026-06.
- `OA0443`: score 25, Low; no billing history and inactive status, with a 2026-07-26 historical visit record.
