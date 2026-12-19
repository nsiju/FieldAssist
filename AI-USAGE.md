# AI Usage Disclosure

## AI Tools Used

AI assistance was used through the GitHub Copilot SDK/VS Code coding assistant in this development session.

The Python fact-grounded coding workflow was loaded for source changes. It directed the use of observable data, executable checks and focused tests before conclusions.

No external LLM API or autonomous runtime AI feature is included in the FieldAssist application.

## Tasks Performed with AI Assistance

AI assistance was used to:

- Inspect and summarize the four supplied CSV files.
- Design the territory alias and validation approach.
- Create the reusable Pandas data loader.
- Implement data validation and join checks.
- Implement the rule-based prioritisation engine.
- Add billing timeline, month-over-month and insight helpers.
- Implement the deterministic conversation checklist.
- Create the Streamlit interface.
- Implement SQLite visit persistence and follow-up queries.
- Identify and correct missing-month, overdue-follow-up and session-state issues during the audit.
- Create pytest coverage.
- Draft setup, architecture, audit and demonstration documentation.

## How AI-Generated Code Was Reviewed

Generated code was reviewed and verified by:

- Running Python compilation checks.
- Running the complete pytest suite.
- Executing the data loader and inspecting returned counts and date ranges.
- Tracing actual outlets from CSV records through prioritisation and checklist modules.
- Checking SQLite integrity and duplicate-insertion behavior.
- Starting Streamlit and verifying HTTP availability.
- Reviewing joins and duplicate keys directly against the supplied CSV files.

The final automated test count was 30 at the time of the audit.

The live app was started locally. This repository does not claim that Streamlit Community Cloud deployment occurred.

## Genuine AI Mistake Identified and Corrected

Use this section for a mistake you personally identified and corrected in the generated work. Leave the entry unchanged until it documents a real personal review finding.

**User-review entry:**

- No genuine AI mistake has been personally identified and documented by the repository owner in this session.
- Do not add an invented issue or falsely claim user verification.
- Record the exact issue, root cause, correction and verification evidence here when a real review is performed.

AI also identified and corrected implementation defects during automated review, including missing-calendar-month month-over-month comparisons and overdue follow-up handling. Those findings are documented in `DEVELOPMENT_AUDIT.md`. This does not claim that the repository owner identified them.
