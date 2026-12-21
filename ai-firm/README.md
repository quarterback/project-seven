# Autonomous Business Reporting Standard
## Working draft 0.2.0 • Core exchange specification

This draft defines how a business can report delegated activity to a public examiner. It applies equally to ordinary firms using automation and to firms managed by software. The reporting entity remains identifiable even when the software changes. The format makes no finding about personhood, intent, fault or legal authority.

See the [research history](research/README.md), [Delaware proposal](research/delaware-aic-draft-2026-06-02.pdf) and [section-by-section comparison](research/delaware-crosswalk.md) for the origins of this draft.

Start with examples/summary.json. Compare its counts with examples/examination.json. Find action x, follow decision d back to grant, then compare the action time with stop. The vendor's contract reference supports the report that an action occurred. It says nothing about permission to act.

Then run demo.py. It follows one synthetic AI company through 200 days of reporting under a Delaware rule sheet, from its first filing to its closing report, and prints the receipt a state desk sends back for each one. The company leaves one order out of every report. All of its reports pass. The order is found when the vendor sends the state its own statement.

### What is in this folder

| File | What it does |
|---|---|
| filing.schema.json | The shape of a filing and of every record in it. |
| rules.schema.json | The shape of a state rule sheet. |
| rules/us-de.aic.draft-2026-06-02.json | A rule sheet for the June 2, 2026 Delaware draft. |
| statement.schema.json | The shape of a statement an outside party sends to the state. |
| validate.py | Checks one filing, with or without a rule sheet. |
| history.py | Checks a firm's filings against each other. Includes a simulated state report desk. |
| reconcile.py | Compares a firm's filings with statements from vendors, banks and other outside parties. |
| recorder.py | Writes records as an agent works and builds the filings. |
| demo.py | A simulated company, agent, bank, vendors and state desk. |
| conformance/cases.json | Filings with the result any validator must return for each. |
| conformance/statements.json | Outside statements with the findings any desk must return for each. |
| examples/ | One small case shown as each filing type, and the demo's filings and outside statements under examples/delaware/. |
| build.py | Regenerates the schemas, the rule sheet, the examples and the conformance cases. |

### Run the reference implementation

Use Python 3.10 or later from this directory.

    python -m pip install -r requirements.txt
    python validate.py examples/examination.json
    python validate.py examples/delaware/03-incident.json --rules rules/us-de.aic.draft-2026-06-02.json
    python demo.py
    python -m unittest -v

Exit 0 means the filing passed the implemented structural checks. Exit 1 indicates an invalid or unreadable filing. Review findings never block intake. Run python build.py to regenerate the schemas, the rule sheet, the synthetic examples and the conformance cases. No network service is required.

### 1. Exchange rules

The normative artifacts are filing.schema.json, rules.schema.json and statement.schema.json (JSON Schema Draft 2020-12) and sections 1 to 7 here. The schemas govern field names, required fields and types. These sections govern meaning and cross-record checks. Implementers should report disagreements between them. The Python code is a reference implementation. The examples are illustrative. This is an independent proposal with no official adoption or endorsement.

A sender MUST use UTF-8 JSON with unique object keys and the exact version. Reject unknown fields. Use UTC timestamps to whole seconds. Intervals include the start and exclude the end. The end cannot follow submission. Use integer minor units and three uppercase currency letters. The sender and recipient must agree on currency codes and scales before exchange. Examples use USD cents. Do not sum different currencies.

The profile field names the rule sheet the filing was prepared under. Use core when no rule sheet applies. Section 5 describes rule sheets.

The reporting entity issues opaque IDs unique within its records. A filing ID identifies one immutable submission. A correction MUST have a new filing ID and name the replaced filing in replaces. Otherwise use null. A correction supplies the complete corrected package. Preserve earlier versions. A change reports new facts, while a correction revises an earlier claim. Neither link may point to the submission itself. A recipient with history must check entity continuity and detect cycles across submissions.

Each record carries an ID, kind, event time (at), capture time (recorded), source_ref identifying the producing system, signed_ref and typed data. Event time must precede end and cannot follow capture. Capture cannot follow submission. Earlier records may travel as supporting history. Record order carries no meaning. Reuse unchanged records under the same IDs across filings. Within a filing all record IDs must be unique and all internal references must resolve to the required kind. No record may reference itself. The envelope entity must identify a party with role entity.

signed_ref points to a signature over the record, held outside the filing. Null means no signature was supplied. The format carries the reference. It does not verify the signature.

External references ending in _ref are opaque identifiers resolved through a separately authorized source directory. They are never instructions to fetch URLs. Keep the directory, raw artifacts and personal identifiers out of routine returns. Null indicates no reference supplied. Missing approval evidence does not prove that approval never occurred.

### 2. Six filings

| Type | Required meaning |
|---|---|
| registration | Identify the reporting party and supply the initial inventory of parties, deployments and grants within scope. |
| change | Name the previous filing and include changed records and dependencies. A new grant does not implicitly revoke an old one. |
| periodic | Count records by kind whose event time falls within the period, once per ID, including zero counts. Summary carries only the reporting party record. Full includes the counted population and supporting history. |
| incident | List at least one incident ID and supply its supporting records. A suspected impact can be reported before verification. |
| examination | Supply the records requested under request_ref and all internal dependencies. The request defines the population. |
| closing | Name the previous filing and give the reason the firm stopped reporting: period_end, voluntary, suspended, revoked or dissolved. Include at least one capital record. A closing report does not end any commitment the firm still owes. |

A full return MUST reconcile to its counts. A summary cannot establish completeness. Compare it against a separately obtained full return for the same entity, period and scope. A sample examination cannot establish population totals. The files in examples/ show alternative views of one synthetic case. The files in examples/delaware/ show a filing sequence.

A filing that includes a mandate MUST include every revocation of that mandate recorded by the time of submission. Following a record's own references never reaches a revocation, because the revocation points at the mandate. A package assembled only from dependencies would leave it out and hide the fact an examiner most needs.

### 3. Record dictionary

| Kind | Meaning and references |
|---|---|
| party | Entity, principal, provider, reviewer or counterparty. Registry reference may be unavailable. Use separate role records with a common registry reference if needed. |
| agent | Identified software deployment and release operated by a party. Create a new deployment record when its release changes. |
| mandate | Grantor party delegates one operation to an agent from at until expires. Expiry must follow the grant. The limit applies to a single action before additional approval is needed. |
| revocation | A party withdraws a mandate at the recorded event time. A later grant needs a new ID. |
| context | Access state of one referenced item. Accessible means reachable, retrieved means fetched, supplied means passed into the decision input. None proves comprehension. |
| decision | Agent, mandate, operation and zero or more context IDs. An empty array means no items reported. |
| approval | Party approval tied to one decision, amount ceiling and currency. |
| action | One reported attempt or result under a decision. Only completed records represent execution. Approval points to an approval record or is null. Counts describe records, not unique transactions. |
| obligation | Each record states the current nominal amount for one commitment linked to an action and counterparty party. Only created has null prior. Each subsequent state references its unique earlier predecessor and retains action, counterparty and currency. No branches. Never sum successive versions. |
| capital | The firm's statement of cash, total assets and total liabilities at one moment, in one currency. The source_ref names where the figures came from, such as a bank statement. The record states what the firm reports. It does not establish solvency. |
| intervention | Party, target record and measure taken. A pause does not encode formal revocation. |
| incident | Target record, category, reported level of impact and the time the firm discovered it. Event time is when the incident happened. Discovery cannot precede the event or follow capture. |
| remedy | Response by a party to an incident. Completion describes the response, not proof of restitution. |
| evidence | A source party's artifact supports, contradicts or is inconclusive about a target record. |
| attestation | A party's assertion about a target with an external proof reference. |
| gap | Known interruption from at until a strictly later time, with a reason code. |

A target can reference any other record. Every by, grantor, operator, counterparty and evidence source refers to a party. Other named internal links refer to the corresponding record kind. Open codes such as operation and category use exact case-sensitive equality. A receiving authority publishes its code lists and thresholds in a rule sheet.

### 4. Review rules

For each completed action evaluate the grant at execution time. Report each applicable finding independently.

| Code | Condition |
|---|---|
| late_decision | Decision time follows execution. |
| outside_term | Execution precedes the grant or occurs at or after expiry. |
| revoked | A revocation of that grant took effect at or before execution. |
| scope_mismatch | Agent or operation differs from the grant. |
| currency_mismatch | Grant and action use different currencies. Skip the numeric limit test. |
| approval_mismatch | Linked approval falls outside the inclusive decision-to-execution interval, covers another decision or currency, or covers too little. |
| over_limit_no_approval | Same-currency amount exceeds the grant limit and no matching approval is supplied. |
| unexpected_obligation | An obligation points to an action without completed status. |
| recording_gap | A gap was disclosed. |
| conflict | An evidence record contradicts its target. |
| liabilities_exceed_assets | A capital record reports more liabilities than assets. |
| open_obligation | A closing report includes a commitment whose newest state is created, amended, disputed or defaulted. |
| open_obligations_exceed_cash | In a full periodic return or a closing report, commitments still owed add up to more than the cash in the newest capital record of the same currency. |

Approval cannot cure revocation. At equal timestamps a revocation takes precedence. The draft cannot order individual events inside one second. An examiner must investigate ambiguous timing, actual signing authority, approval reuse and disputed sources separately. The two obligation findings count nominal amounts. Due dates and contingencies decide whether a firm can pay, and the format does not carry them.

### 5. State rule sheets

A state publishes one rule sheet. A firm's recorder reads it to learn what to report and when, so nobody has to explain the state's rules to the agent. The shape is in rules.schema.json. A rule sheet names the standard version, its own profile ID, the authority, one currency and a set of rules. Every rule is optional.

| Rule | Meaning | Effect in the validator |
|---|---|---|
| minimum_capital_minor | The least capital a firm must hold. | Review finding below_minimum_capital when assets minus liabilities, or cash, falls under it. |
| periodic_every_days | The longest period one periodic return may cover. | Review finding long_period. |
| periodic_due_days | Days allowed between the end of a period and submission. | Review finding late_filing. |
| periodic_detail | summary or full. | Error profile_detail when a return uses the other. |
| periodic_must_include | Record kinds every periodic return must contain within its period. | Error profile_missing. |
| incident_due_hours | Hours allowed between discovery and the incident report. | Review finding late_incident. |
| signed_kinds | Record kinds that must carry a signature reference. | Review finding unsigned. |
| operations | The allowed operation codes. | Error code. |
| incident_categories | The allowed incident category codes. | Error code. |
| statement_roles | The party roles the state expects an outside statement from: counterparty, provider or both. | None in the validator. The desk returns no_statement and unidentified_party. See section 7. |
| statement_signed | Whether an outside statement must carry a signature reference. | None in the validator. The desk returns unsigned_statement. |
| change_due_days, closing_notice_days, wind_down_days, retention_days, test_window_days | Deadlines a recorder and a state desk track. | None. One filing cannot show them. |

A filing checked against a rule sheet must name that sheet's profile ID, or the validator returns the error profile.

Each rule carries a source and a cite. Source is statute when the law states the value and assumed when it does not. The Delaware sheet marks five values as statute: the 30 day closing notice, the 60 day wind down, the 2 year retention period, the 24 month test window and the signed record requirement. The draft leaves the rest to a committee rule or to the Secretary of State, including the minimum capital amount, the reporting schedule and the meaning of "promptly." The sheet fills those in with assumed values so the whole loop can be tested. A state that adopts the draft would replace them.

### 6. Recording and the reporting loop

recorder.py is a reference recorder. It sits between an agent and the tools the agent uses to spend money or sign a deal.

1. The agent calls act() with the permission it is acting under and the tool to run.
2. The recorder writes the decision, runs the tool and writes the result as an action. A tool that is refused or that breaks is still recorded.
3. When the tool returns another party's reference, such as a vendor's order number, the recorder writes it as evidence. When the tool creates or settles a commitment, the recorder writes the obligation.
4. The recorder signs the record kinds the rule sheet lists, using whatever signer it was given.
5. When recording stops and starts again, the recorder writes a gap.
6. due() reads the rule sheet and says which reports are owed now.
7. registration(), change(), periodic(), incident_report(), examination() and closing() build the filings.

The agent never writes its own history. The recorder records what happened. It does not decide whether an action is allowed.

history.py holds the state's side. Desk.receive() checks a filing against the rule sheet and against every filing the desk already holds, keeps it if it is well formed and returns a receipt. The receipt lists errors, review findings and findings from the firm's history.

| History code | Condition |
|---|---|
| duplicate_filing, unknown_filing, link_order, cycle | Errors. A filing ID is reused, a link names a filing the desk does not hold, a link points forward in time or links form a loop. |
| entity | Error. The filings name more than one reporting entity. |
| changed_record | Error. A record ID appears in two filings with different content and neither filing was replaced by a correction. |
| omitted_revocation | Review. A filing shows a mandate and leaves out a revocation of it that an earlier or later filing shows was already recorded. |
| period_overlap, period_gap | Review. Two full periodic returns overlap, or time between them is not covered. |
| summary_mismatch | Review. A summary and a full return for the same period report different counts. |
| after_closing | Review. A filing arrived after the closing report. |

conformance/cases.json lists filings with the result a validator must return for each: whether the filing is valid, error codes that must appear and the exact list of review findings. Another implementation of the validator can run the same cases. A recorder conforms when the filings it builds pass the validator under the rule sheet it claims.

### 7. Outside statements

Every check above reads what the firm chose to report. A firm that leaves an action out of every filing passes all of them. An outside statement is the one record the firm does not write.

A vendor, a bank or another outside party sends a statement straight to the state. It names the sender by registry reference, names the firm it is about, covers a period and lists what the sender's own system shows: a reference, a time, a kind, a status and an amount for each line. The shape is in statement.schema.json. A statement is not a filing and does not change the filing format.

reconcile.py compares statements with the firm's filings. A line matches when the firm filed an evidence record that cites the same reference and names a party with the sender's registry reference. Desk.receive_statement() runs the comparison and returns a receipt.

| Code | Condition |
|---|---|
| unreported_activity | The statement lists a completed line that no filing cites, at a time a full periodic return or a closing report says it covers. |
| amount_mismatch | The firm reported the action with a different amount or currency. |
| status_mismatch | One side says the action completed and the other does not. |
| unconfirmed_reference | The firm cites a reference from the sender, within the statement's period, that the statement does not list. |
| other_firm | The statement is about a different firm than the filings on hand. |
| reference_mismatch | The statement lists a completed line that no filing cites by number, and the firm reported a completed action with the same sender, the same amount and currency, within 24 hours, under a number the statement does not list. The finding names both numbers. |
| unsigned_statement | The rule sheet requires a signature reference and the statement has none. |
| no_statement | The firm reported dealings with a party, in time it has reported in full, and the desk holds no statement from that party covering that time. Applies to the roles in statement_roles. |
| unidentified_party | The same, for a party the firm reported without a registry reference. No statement can ever be matched to it. |

The reference on a statement line is the sender's own number. A firm MUST cite that number exactly as the sender issued it. The reference recorder never takes the number from the agent or from the firm. It copies it from what the sender's system returned. When the two numbers still differ, the desk returns reference_mismatch in place of unreported_activity, so a naming difference is recorded as a naming difference.

A state may keep a list of registry references allowed to send statements. The desk rejects a statement from a sender that is not on the list with the error unknown_sender.

A line is checked only for time the firm has reported in full. A registration, a change, an incident report and an examination package cover part of the record, so a missing line there proves nothing.

The demo shows the case. On day 150 the agent orders $60,000 of goods without going through the recorder. The company's regular report for that period is well formed and its reports agree with each other. On day 185 the vendor's statement arrives and the desk returns unreported_activity for that order.

### 8. Implementation boundaries

This draft covers exchange, checks on one filing and checks across one firm's filings. It does not authenticate a filer, verify signatures, enforce retention, prove coverage, resolve external evidence or determine liability. A production authority must specify those controls, confidentiality, access, correction deadlines and appeal procedures. Compare independently sourced records with company assertions. Keep the original filing and examiner findings separate.

An action the firm left out of every filing is found only when an outside party that took part in it sends a statement. Each limit of that check now has a gate or leaves a note, except one. A party that sends no statement is named by no_statement. A sender the state has not registered is rejected, and an unsigned statement is flagged. The desk still does not verify a signature. A firm and a sender that use different numbers for one deal get reference_mismatch. The limit with no gate is a party that leaves the same action out of its own statement. The only check on that is a second outside party to the same deal, such as the bank that moved the money.

This version focuses on single-currency monetary operations per grant. Multi-party delegation, nonmonetary permissions, cumulative limits, liability valuation, member contributions, the filed statement of purpose and independent recorder certification remain open. Version changes require new fixtures and a migration note. A jurisdiction should identify its own profile and version rather than changing the meaning of core fields.

### Moving from 0.1.0 to 0.2.0

1. Set version to 0.2.0.
2. Add signed_ref to every record. Use null when there is no signature.
3. Add discovered to every incident record.
4. Add capital to the counts in every periodic return. Use 0 when the period has no capital record.
5. profile now accepts any ID. Keep core when no rule sheet applies.

New in 0.2.0: the capital record, the closing report, three review findings, the rule that a mandate travels with its revocations, rule sheets, the Delaware rule sheet, the recorder, checks across filings, outside statements, the simulated desk and the conformance cases. A 0.1.0 filing does not validate as 0.2.0 until the steps above are done.

### Reuse

Permission is granted to anyone to use, copy, implement, modify, publish and distribute this specification, code and examples for any purpose, including commercial use, without fee. Provided as is, without warranty.
