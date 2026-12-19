# FieldAssist Five-Minute Demonstration

Use actual CSV outlet `OA0006` for this demonstration.

## Before the Demo

1. Start the app:

   ```bat
   run_app.bat
   ```

2. Open `http://localhost:8501`.

## 1. Select a BDM - 30 seconds

1. Open the sidebar.
2. Select `Gowtham S (BDM009)`.
3. Point out the territory: **Trichy**.
4. Explain that the app maps outlets through normalized town territory because the CSV has no direct outlet-to-BDM assignment.

## 2. Review the Priority List - 45 seconds

1. Open the **Priority list** tab.
2. Search for `OA0006` or `Bharath Telecom`.
3. Filter for Medium or leave the default High/Medium filter.
4. Show the Medium priority result.

The actual supplied records show:

- 2026-05 billing: ₹1,161,000.
- 2026-06 billing: ₹372,000.
- Month-on-month change: -67.96%.
- The app calculates a score of 50.

Explain that this is a rule-based recommendation, not a predicted probability.

## 3. Open the Outlet Profile - 90 seconds

1. Select `OA0006`.
2. Open **Outlet profile**.
3. Show:
   - Premium Reseller category.
   - Active status.
   - Latest billing month and value.
   - Historical visit through 23 July 2026.
   - Billing decline and below-average billing reasons.

Open the Plotly billing chart and note the month-by-month sequence. Open the month-on-month table and show the decline.

## 4. Demonstrate the Conversation Checklist - 75 seconds

Point out the checklist questions:

- What led to the ₹1,161,000 to ₹372,000 decline?
- Which stock, scheme, margin or business challenge should be addressed?
- Follow up on the latest recorded historical remark.
- Review the Premium Reseller model mix, margin and display needs.
- Confirm the next action and follow-up date.

Mark one or more points complete and enter a short response. Explain that responses remain in session state per BDM and outlet.

## 5. Record a Visit Outcome - 90 seconds

In the recording form:

- Confirm BDM `BDM009`.
- Confirm outlet `OA0006`.
- Enter a demonstration challenge, for example: "Owner reported lower demand."
- Enter owner feedback, for example: "Will review a smaller order."
- Enter an agreed action, for example: "Discuss a recovery order next week."
- Optionally include next-order details.
- Set a follow-up date.

Save the visit.

Point out that the confirmation says the outcome was manually recorded and that it does not claim physical presence.

Then open **Follow-ups**:

- Show the newly recorded visit.
- Show the pending follow-up date.
- Point out that it is separate from the historical CSV visit records.

## 6. Close With Scope - 30 seconds

Summarize:

- The data is from the supplied CSV files.
- Recommendations are explainable and deterministic.
- Missing billing is not treated as zero billing.
- SQLite provides local MVP persistence.
- Physical presence verification and hosted durable database storage are outside the MVP.
