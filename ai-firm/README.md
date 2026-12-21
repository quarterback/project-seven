# Autonomous Business Reporting Standard
## Working draft 0.1.0 • Core exchange specification

This draft defines how a business can report delegated activity to a public examiner. It applies equally to ordinary firms using automation and to firms managed by software. The reporting entity remains identifiable even when the software changes. The format makes no finding about personhood, intent, fault or legal authority.

See the [research history](research/README.md), [Delaware proposal](research/delaware-aic-draft-2026-06-02.pdf) and [section-by-section comparison](research/delaware-crosswalk.md) for the origins of this draft.

Start with examples/summary.json. Compare its counts with examples/examination.json. Find action x, follow decision d back to grant, then compare the action time with stop. The vendor's contract reference supports the report that an action occurred. It says nothing about permission to act.

### Run the reference implementation

Use Python 3.10 or later from this directory.

    python -m pip install -r requirements.txt
    python validate.py examples/examination.json
    python -m unittest -v

Exit 0 means the filing passed the implemented structural checks. Exit 1 indicates an invalid or unreadable filing. Review findings never block intake. Run python build.py to regenerate the schema and synthetic examples. No network service or simulator is required for validation.

### 1. Exchange rules

The normative artifacts are filing.schema.json (JSON Schema Draft 2020-12) and sections 1–4 here. The schema governs field names, required fields and types. These sections govern meaning and cross-record checks. Implementers should report disagreements between them. The Python code is a reference implementation. The examples are illustrative. This is an independent proposal with no official adoption or endorsement.

A sender MUST use UTF-8 JSON with unique object keys and the exact version and profile. Reject unknown fields. Use UTC timestamps to whole seconds. Intervals include the start and exclude the end. The end cannot follow submission. Use integer minor units and three uppercase currency letters. The sender and recipient must agree on currency codes and scales before exchange. Examples use USD cents. Do not sum different currencies.

The reporting entity issues opaque IDs unique within its records. A filing ID identifies one immutable submission. A correction MUST have a new filing ID and name the replaced filing in replaces. Otherwise use null. A correction supplies the complete corrected package. Preserve earlier versions. A change reports new facts, while a correction revises an earlier claim. Neither link may point to the submission itself. A recipient with history must check entity continuity and detect cycles across submissions.

Each record carries an ID, kind, event time (at), capture time (recorded), source_ref identifying the producing system, and typed data. Event time must precede end and cannot follow capture. Capture cannot follow submission. Earlier records may travel as supporting history. Record order carries no meaning. Reuse unchanged records under the same IDs across filings. Within a filing all record IDs must be unique and all internal references must resolve to the required kind. No record may reference itself. The envelope entity must identify a party with role entity.

External references ending in _ref are opaque identifiers resolved through a separately authorized source directory. They are never instructions to fetch URLs. Keep the directory, raw artifacts and personal identifiers out of routine returns. Null indicates no reference supplied. Missing approval evidence does not prove that approval never occurred.

### 2. Five filings

| Type | Required meaning |
|---|---|
| registration | Identify the reporting party and supply the initial inventory of parties, deployments and grants within scope. |
| change | Name the previous filing and include changed records and dependencies. A new grant does not implicitly revoke an old one. |
| periodic | Count records by kind whose event time falls within the period, once per ID, including zero counts. Summary carries only the reporting party record. Full includes the counted population and supporting history. |
| incident | List at least one incident ID and supply its supporting records. A suspected impact can be reported before verification. |
| examination | Supply the records requested under request_ref and all internal dependencies. The request defines the population. |

A full return MUST reconcile to its counts. A summary cannot establish completeness. Compare it against a separately obtained full return for the same entity, period and scope. A sample examination cannot establish population totals. The examples show alternative views of one synthetic case, not a required filing sequence.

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
| intervention | Party, target record and measure taken. A pause does not encode formal revocation. |
| incident | Target record, category and reported level of impact. |
| remedy | Response by a party to an incident. Completion describes the response, not proof of restitution. |
| evidence | A source party's artifact supports, contradicts or is inconclusive about a target record. |
| attestation | A party's assertion about a target with an external proof reference. |
| gap | Known interruption from at until a strictly later time, with a reason code. |

A target can reference any other record. Every by, grantor, operator, counterparty and evidence source refers to a party. Other named internal links refer to the corresponding record kind. Open codes such as operation and category use exact case-sensitive equality. A receiving authority should publish its code lists and materiality thresholds separately.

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

Approval cannot cure revocation. At equal timestamps a revocation takes precedence. The draft cannot order individual events inside one second. An examiner must investigate ambiguous timing, actual signing authority, approval reuse and disputed sources separately.

### 5. Implementation boundaries

This draft covers exchange and single-filing checks. It does not authenticate a filer, verify signatures, enforce retention, prove coverage, resolve external evidence or determine liability. A production authority must specify those controls, confidentiality, access, correction deadlines and appeal procedures. Compare independently sourced records with company assertions. Keep the original filing and examiner findings separate.

The first version focuses on single-currency monetary operations per grant. Multi-party delegation, nonmonetary permissions, cumulative limits, liability valuation, cross-filing validation and independent recorder certification remain open. Version changes require new fixtures and a migration note. A jurisdiction should identify its own profile and version rather than changing the meaning of core fields.

### Reuse

Permission is granted to anyone to use, copy, implement, modify, publish and distribute this specification, code and examples for any purpose, including commercial use, without fee. Provided as is, without warranty.
