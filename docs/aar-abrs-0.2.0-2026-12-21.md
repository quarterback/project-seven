# Agent Action Record: ABRS 0.2.0 (21 December 2026)

**Accountable human:** Ron Bronson
**Agent:** Claude (cloud session)

## 1. Intent
The standard in `ai-firm/` should say what an AI company reports once it exists, how the agent's software produces those reports from published rules, and how any state could adopt the same format with its own rules. The registration side and the outside parties can be simulated.

## 2. Action
All changes are inside `ai-firm/`, plus this record. The portal, the exchange and the SDK are unchanged.

- Raised the standard to 0.2.0 in `build.py`, `filing.schema.json` and `validate.py`.
- Added a `capital` record for cash, assets and liabilities.
- Added a `closing` report for a firm that stops reporting.
- Added `signed_ref` to every record and `discovered` to incident records.
- Added three review findings: `liabilities_exceed_assets`, `open_obligation` and `open_obligations_exceed_cash`.
- Added a rule sheet format (`rules.schema.json`) and a rule sheet for the June 2, 2026 Delaware draft (`rules/us-de.aic.draft-2026-06-02.json`).
- Added `recorder.py`, which writes records as an agent uses its tools and builds all six filings.
- Added `history.py`, which checks a firm's filings against each other and includes a simulated state report desk that issues receipts.
- Added `demo.py`, which runs one synthetic company through 200 days of reporting and writes its seven filings to `examples/delaware/`.
- Added `conformance/cases.json` with 21 cases and the result a validator must return for each.
- Rewrote `test_abrs.py`. 20 tests pass.
- Updated the README, including steps for moving a filing from 0.1.0 to 0.2.0.

## 3. Judgment
- The Delaware draft states five of the values a rule sheet needs. It leaves the minimum capital amount, the reporting schedule and the incident deadline to a committee rule or to the Secretary of State. The sheet fills those in so the loop can run, and marks every value as `statute` or `assumed` with the section it comes from. The assumed values are $250,000 minimum capital, a 90 day period, 30 days to file, 72 hours to report an incident and 30 days to report a change.
- Section numbers in the rule sheet were checked against the archived PDF in `ai-firm/research/`.
- A missing signature, low capital and a late report are review findings, not errors. This keeps the 0.1.0 rule that a well formed filing describing a problem is accepted and flagged.
- The recorder records and does not block. Whether an action is allowed is a separate decision from whether it is written down.
- The demo's signer returns a digest of the record. It stands in for a real signature and the code says so.
- No Outcome record was added. The record count is now 16 with `capital`.

## 4. Deviation
The first run of the demo showed that an examination package built by following each record's references leaves out the revocation, because the revocation points at the mandate and nothing points at the revocation. The validator then reported the order as over its limit and missed that the permission had been withdrawn. Three changes followed: the recorder now carries every revocation with its mandate, the README states that as a rule, and `history.py` flags a filing that omits a revocation another filing shows.

## 5. Risk
- 0.1.0 filings do not validate as 0.2.0. The README lists the five steps to convert one.
- The assumed Delaware values are placeholders. A reader could take them for the state's numbers. The `source` field on each rule is the guard.
- `open_obligations_exceed_cash` compares nominal amounts with cash. It can fire for a firm that can pay, since the format carries no due dates.
- The portal's own tests were not run in this session. No portal file changed.

## 6. Next
- Decide whether the portal's Secretary of State should host the report desk, using `history.Desk` as the starting point.
- Decide whether to add member contributions, the filed statement of purpose and an Outcome record.
- Update `research/delaware-crosswalk.md`, which still compares the draft with 0.1.0.

**Trace:** none reconciled; this record is from the session transcript.
