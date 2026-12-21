# Agent Action Record: gates and notes for outside statements (21 December 2026)

**Accountable human:** Ron Bronson
**Agent:** Claude (cloud session)

## 1. Intent
The comparison between a company's filings and outside statements had four limits and none of them had a gate or left a record when it applied.

## 2. Action
All changes are inside `ai-firm/`, plus this record.

- A state can give the desk a list of registered senders. A statement from anyone else is rejected with `unknown_sender`.
- A statement now has a `signed_ref`. A rule sheet can require it with `statement_signed`. A missing one returns `unsigned_statement`.
- A rule sheet can name the party roles that owe statements with `statement_roles`. The desk returns `no_statement` for a party the company dealt with that has not sent one, and `unidentified_party` for a party the company reported without a registry reference.
- When a company and a sender use different numbers for one deal, the desk returns `reference_mismatch` with both numbers, in place of `unreported_activity`.
- The README now states that a company must cite the sender's number exactly as issued.
- The Delaware rule sheet sets both new rules and marks them assumed.
- Added eight cases to `conformance/statements.json`, for 18 in all, and one example filing. 23 tests pass.

## 3. Judgment
- The reference recorder already copies the sender's number from the tool's response and never accepts one from the agent. That is the gate against drift at the source. The new finding covers drift that happens anyway.
- Two numbers are treated as one deal only when the sender, the amount and the currency match and the times are within 24 hours. The window is fixed in `reconcile.py` as `DRIFT_WINDOW`.
- `no_statement` looks only at time the company has reported in full, the same boundary the other statement checks use.

## 4. Deviation
None.

## 5. Risk
- One limit has no gate. A sender that leaves an action out of its own statement reveals nothing. A second outside party to the same deal, such as the bank, is the only check.
- `signed_ref` is carried and not verified.
- Two separate deals with the same sender for the same amount inside 24 hours, one reported under a wrong number and one hidden, would produce one `reference_mismatch` and one `unreported_activity`. The pairing between them is by order of appearance.
- The statement schema gained a required field. Statements written earlier today need `signed_ref` added.
- The portal's own tests were not run. No portal file changed.

## 6. Next
Decide whether the desk should verify signatures, and against what.

**Trace:** none reconciled; this record is from the session transcript.
