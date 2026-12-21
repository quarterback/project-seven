# Delaware proposal and ABRS 0.1.0

[Research history](README.md) · [June 2 draft](delaware-aic-draft-2026-06-02.pdf) · [Exchange rules](../README.md) · [Schema](../filing.schema.json)

Use the printed line numbers in the PDF. The second column summarizes selected provisions of a proposed law. The last two columns give the project’s interpretation of what a state could examine. Delaware did not prescribe these fields, filing types or tests. This comparison does not certify compliance.

## State supervision

| Draft section and lines | What the proposal asks for | What the draft standard can carry | What an examiner would still need |
| --- | --- | --- | --- |
| § 8003, 95–99 | Time-limited access to a testing program | Filing periods and entity IDs | Admission decision, authorized scope and participation dates. Filing periods alone cannot establish eligibility. |
| § 8005(c)(9)–(10), 171–183 | Evidence of capital, sworn commitments and access to records | Registration, party and attestation references | Financial statements, verified signatory and proof that records can be produced. |
| § 8005(c)(10), 184–189 | Prompt adverse-event notice under committee rules and periodic reports | Incident report and periodic summary or full return | Reportable thresholds, discovery time, submission schedule and receipt by the administrator. |
| § 8005(c)(10), 190–193 | Ability to terminate the agent at exit or on suspension or revocation | Revocations, interventions and later actions | Shutdown test, acknowledgement from every executing service and checks for queued or delegated work. Revoking a grant does not prove shutdown. |
| § 8010(a), 349–352 | Keep ordinary business records relating to the test for at least two years after participation ends | Record times, sources and declared gaps | Participation end date, preservation controls and retrieval tests. A transaction date cannot start this retention clock. |
| § 8010(b)–(c), 353–358 | Report early failure and steps to protect counterparties. Send breach notices to designated authorities. | Incidents, remedies and supporting evidence | Delivery receipts, applicable deadlines and independent confirmation of remediation. |
| § 8011, 359–385 | Restrict public access to program records and specify disclosures | Opaque artifact references and a summary option reduce routine disclosure | Legal authority to share, recipient controls, redaction and access history. An open format does not make the records public. |
| § 8012, 386–394 | Set periodic requirements by rule, inspect records on request and make regulatory agreements | Periodic counts, examination request ID and linked evidence | Scope of the request, completeness checks, secure transfer and agreements governing reuse. |
| § 8013, 395 onward | Report program findings and recommendations | Counts can support analysis of activity | Applicant population, outcomes, costs, confidentiality review and a method for comparing participants. |

## Company governance

| Draft section and lines | What the proposal addresses | What the draft standard can carry | Limit of the evidence |
| --- | --- | --- | --- |
| § 81-102(1), 420–427 | Capital adequacy includes liquidity, ability to pay, contingent liabilities and minimum capital | Obligation histories | Commitments alone cannot establish solvency. Obtain assets, due dates, contingencies, cash and the applicable threshold. |
| §§ 81-102, 460–476 and 81-204, 694–696 | Membership, manager-specific use of person and company powers | Distinct party, agent and operator IDs | The principal field does not prove ownership. Check formation records and control relationships. |
| § 81-103(d)–(f), 503–510 | Presumptions concerning notice, knowledge, intent and foreseeable consequences | Context access states, decision references and execution records | Access records cannot resolve what a system could derive from training. Keep legal conclusions separate from observations. |
| § 81-205(c), 703–705 | Describe agent structure, abilities and training. Some changes can occur without amending the agreement. | Deployment release and change filing | Preserve the relevant agreement, configurations and version history to reconstruct the system operating at the time. |
| §§ 81-301 and 81-404, 744–751 and 801–802 | Manager and member each document actions in signed records | Actions, interventions and attestation references | The schema neither requires a signature for every act nor verifies signatures. Member actions outside the modeled operations need their own coverage. |
| § 81-303, 757–771 | Company debts, member protections and exceptions, including conduct outside the stated purpose | Mandates, scope mismatches and reported commitments | Compare actual conduct with the filed purpose. A mandate breach alone cannot determine member liability. |
| §§ 81-402–403, 789–800 | Member contributions and creditor enforcement | References to financial evidence | Track capital calls, contributions received and outstanding claims separately. |

## Questions for an independent review

1. Can an examiner identify a missing action when both a company’s summary and its detailed return omit it? Compare a separately obtained counterparty ledger with the return.
2. Can a company demonstrate that a stop instruction reached every service that could still commit funds? Test an order queued before suspension and executed afterward.
3. Can the state reproduce a past examination after an agent changes providers? Request a dated deployment record, the grant then in force and independently accessible artifacts.
4. What does an examination cost the state? Measure staff time, requests for further evidence, unresolved discrepancies and verified remedies. Keep those measures separate from filing acceptance rates.

These are proposed tests. No state pilot or empirical results are claimed.
