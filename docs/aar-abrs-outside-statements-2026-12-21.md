# Agent Action Record: outside statements and the Delaware comparison (21 December 2026)

**Accountable human:** Ron Bronson
**Agent:** Claude (cloud session)

## 1. Intent
Two gaps remained after ABRS 0.2.0. The Delaware comparison still described 0.1.0. Every check read only what the company chose to report, so an action left out of every filing passed all of them.

## 2. Action
- Added `ai-firm/statement.schema.json`, the format for a statement that a vendor, a bank or another outside party sends straight to the state.
- Added `ai-firm/reconcile.py`, which compares statements with a firm's filings and returns five findings: `unreported_activity`, `amount_mismatch`, `status_mismatch`, `unconfirmed_reference` and `other_firm`.
- Added `receive_statement()` and `reconcile()` to the simulated desk in `history.py`.
- Extended `demo.py`. The vendors and the bank now keep their own books. On day 150 the agent places a $60,000 order without going through the recorder. On day 185 the bank and both vendors send statements. The desk flags the order from the vendor's statement.
- Added `conformance/statements.json` with 10 cases and the findings a desk must return for each.
- Added three tests. 23 tests pass.
- Added section 7 to the README and updated the boundaries section.
- Updated `research/delaware-crosswalk.md` to describe 0.2.0. Ten rows changed and one row was added for § 8009.

## 3. Judgment
- A statement is a separate document from a filing. The filing schema did not change, so every 0.2.0 filing still validates and the version stays 0.2.0.
- A statement line matches a filing through the evidence record: the same reference, cited from a party with the sender's registry reference. The demo's vendors and bank now carry registry references for that reason.
- A line counts as unreported only for time covered by a full periodic return or a closing report. Other filing types hold part of the record, so a missing line there proves nothing.
- Refused, failed and cancelled lines are not reported as missing. Only a completed line is a commitment.

## 4. Deviation
None.

## 5. Risk
- The check finds nothing when the outside party sends no statement or leaves the same action out.
- The desk does not confirm who sent a statement. A false statement would produce a false finding against a company.
- Matching depends on both sides using the same reference. A company that cites its own order number will be flagged for an order it did report.
- The line range given for § 8009 in the comparison (312 to 348) was read from a text extraction of the archived PDF.
- The portal's own tests were not run. No portal file changed.

## 6. Next
- Decide who must send statements and how often. That belongs in the state rule sheet, which has no rule for it yet.
- Decide how the desk confirms a sender.

**Trace:** none reconciled; this record is from the session transcript.
