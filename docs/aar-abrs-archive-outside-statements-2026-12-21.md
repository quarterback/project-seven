# Agent Action Record: outside statements moved to an archive (21 December 2026)

**Accountable human:** Ron Bronson
**Agent:** Claude (cloud session)

## 1. Intent
ABRS covers what an AI company reports under a state's rules. Reports from vendors and banks go past that. The Delaware draft asks only the company to report, and states do not ask this of ordinary companies. The work stays in the repository for later and leaves the active standard.

## 2. Action
- Moved the statement schema, the comparison check, its 18 cases, one example filing, the three outside reports from the demo, and the versions of `demo.py` and `history.py` that used them into `ai-firm/archive/outside-statements/`, with a README.
- Restored `build.py`, `demo.py`, `history.py`, `test_abrs.py` and the README to the state they had when 0.2.0 was first merged, then regenerated the schemas, the Delaware rule sheet and the examples.
- Removed the two rules `statement_roles` and `statement_signed` from the rule sheet format and from the Delaware rule sheet.
- Added a short section to the README that points to the archive.
- Kept the Delaware comparison at 0.2.0 and changed its two sentences about outside statements.

20 tests pass. The demo again runs seven filings over 200 days.

## 3. Judgment
- The archive is a snapshot and is not kept running. Its README names commit `888be76`, where every archived file worked as it was.
- The filing format never changed for outside statements, so no filing is affected by moving them.
- Work on state issued deal numbers was not merged at any point and was dropped.

## 4. Deviation
None.

## 5. Risk
The archived files will stop matching the standard as it changes. Bringing them back means starting from the named commit.

## 6. Next
None.

**Trace:** none reconciled; this record is from the session transcript.
