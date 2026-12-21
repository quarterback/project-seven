# Delaware proposal and ABRS 0.2.0

[Research history](README.md) · [June 2 draft](delaware-aic-draft-2026-06-02.pdf) · [Exchange rules](../README.md) · [Schema](../filing.schema.json) · [Delaware rule sheet](../rules/us-de.aic.draft-2026-06-02.json)

Use the printed line numbers in the PDF. The second column summarizes selected provisions of a proposed law. The last two columns give the project’s interpretation of what a state could examine. Delaware did not prescribe these fields, filing types or tests. This comparison does not certify compliance.

The comparison was first written against 0.1.0. It now describes 0.2.0, which added a capital record, a closing report, a signature reference on every record, a discovery time on incidents, state rule sheets and checks across a firm's filings. The Delaware rule sheet marks each value as stated in the draft or assumed.

## State supervision

| Draft section and lines | What the proposal asks for | What the draft standard can carry | What an examiner would still need |
| --- | --- | --- | --- |
| § 8003, 95–99 | Time-limited access to a testing program | Filing periods and entity IDs | Admission decision, authorized scope and participation dates. Filing periods alone cannot establish eligibility. |
| § 8005(c)(9)–(10), 171–183 | Evidence of capital, sworn commitments and access to records | Registration, party and attestation references. A capital record states cash, assets and liabilities and names its source. | Financial statements behind the capital record, verified signatory and proof that records can be produced. |
| § 8005(c)(10), 184–189 | Prompt adverse-event notice under committee rules and periodic reports | Incident report and periodic summary or full return. Incident records carry a discovery time. A rule sheet sets the hours allowed to report and the days allowed to file. | Reportable thresholds and receipt by the administrator. The draft says “promptly” and sets no schedule, so the rule sheet's deadlines are assumed. The report desk in this folder is simulated. |
| § 8005(c)(10), 190–193 | Ability to terminate the agent at exit or on suspension or revocation | Revocations, interventions and later actions. A filing that shows a mandate must show its revocations, and a check across filings flags one that leaves a revocation out. | Shutdown test, acknowledgement from every executing service and checks for queued or delegated work. Revoking a grant does not prove shutdown. |
| § 8010(a), 349–352 | Keep ordinary business records relating to the test for at least two years after participation ends | Record times, sources and declared gaps. A closing report gives the date the firm says it stopped. The rule sheet carries the retention period. | The administrator's own record of the participation end date, preservation controls and retrieval tests. A transaction date cannot start this retention clock. |
| § 8010(b)–(c), 353–358 | Report early failure and steps to protect counterparties. Send breach notices to designated authorities. | Incidents, remedies and supporting evidence. The rule sheet lists failed_test and security_breach as incident categories. | Delivery receipts, applicable deadlines and independent confirmation of remediation. |
| § 8009, 312–348 | Give notice at least 30 days before the test period ends and wind down within 60 days. The administrator may suspend or revoke. | Closing report with a reason, a capital record and a finding for each commitment still owed. The rule sheet carries the 30 and 60 day periods. | The notice itself, the administrator's order and who takes over continuing duties. One filing cannot show whether notice was on time. |
| § 8011, 359–385 | Restrict public access to program records and specify disclosures | Opaque artifact references and a summary option reduce routine disclosure | Legal authority to share, recipient controls, redaction and access history. An open format does not make the records public. |
| § 8012, 386–394 | Set periodic requirements by rule, inspect records on request and make regulatory agreements | Periodic counts, examination request ID and linked evidence. A rule sheet is where a committee rule would be written down. Checks across filings find changed records, uncovered periods and summaries that disagree with full returns. | Scope of the request, secure transfer and agreements governing reuse. An action the firm left out of every filing is found only when an outside party sends its own statement. |
| § 8013, 395 onward | Report program findings and recommendations | Counts can support analysis of activity | Applicant population, outcomes, costs, confidentiality review and a method for comparing participants. |

## Company governance

| Draft section and lines | What the proposal addresses | What the draft standard can carry | Limit of the evidence |
| --- | --- | --- | --- |
| § 81-102(1), 420–427 | Capital adequacy includes liquidity, ability to pay, contingent liabilities and minimum capital | Obligation histories and capital records. Findings compare capital with the rule sheet's minimum and compare commitments still owed with cash. | Reported totals cannot establish solvency. Obtain due dates, contingencies and the statements behind the figures. § 81-102(19), line 466, leaves the minimum amount to the Secretary of State, so the rule sheet's figure is assumed. |
| §§ 81-102, 460–476 and 81-204, 694–696 | Membership, manager-specific use of person and company powers | Distinct party, agent and operator IDs | The principal field does not prove ownership. Check formation records and control relationships. |
| § 81-103(d)–(f), 503–510 | Presumptions concerning notice, knowledge, intent and foreseeable consequences | Context access states, decision references and execution records | Access records cannot resolve what a system could derive from training. Keep legal conclusions separate from observations. |
| § 81-205(c), 703–705 | Describe agent structure, abilities and training. Some changes can occur without amending the agreement. | Deployment release and change filing | Preserve the relevant agreement, configurations and version history to reconstruct the system operating at the time. |
| §§ 81-301 and 81-404, 744–751 and 801–802 | Manager and member each document actions in signed records | Actions, interventions and attestation references. Every record has a signature reference. The rule sheet lists the kinds that must carry one, and a missing one is a review finding. | The format does not verify signatures. Member actions outside the modeled operations need their own coverage. |
| § 81-303, 757–771 | Company debts, member protections and exceptions, including conduct outside the stated purpose | Mandates, scope mismatches and reported commitments | Compare actual conduct with the filed purpose. A mandate breach alone cannot determine member liability. |
| §§ 81-402–403, 789–800 | Member contributions and creditor enforcement | References to financial evidence. A capital record gives totals. | Track capital calls, contributions received and outstanding claims separately. The format has no record for a contribution. |

## Questions for an independent review

1. Can an examiner identify a missing action when both a company’s summary and its detailed return omit it? Compare a separately obtained counterparty ledger with the return.
2. Can a company demonstrate that a stop instruction reached every service that could still commit funds? Test an order queued before suspension and executed afterward.
3. Can the state reproduce a past examination after an agent changes providers? Request a dated deployment record, the grant then in force and independently accessible artifacts.
4. What does an examination cost the state? Measure staff time, requests for further evidence, unresolved discrepancies and verified remedies. Keep those measures separate from filing acceptance rates.

These are proposed tests. No state pilot or empirical results are claimed.

demo.py runs a synthetic version of question 2. An order is decided, the buying permission is withdrawn and the vendor completes the order afterward. The first examination package built for that order left out the withdrawal. demo.py also runs a synthetic version of question 1. The agent places an order without going through the recorder. Every company filing passes. The vendor then sends the state its own statement and the comparison in reconcile.py returns the order as unreported. The method depends on the outside party sending a statement, listing the action and using a reference the firm also uses.
