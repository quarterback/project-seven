# Why this standard started with Delaware

Research record • December 21, 2026 • [ABRS 0.1.0](../README.md) • [Delaware draft, June 2, 2026](delaware-aic-draft-2026-06-02.pdf) • [Section-by-section comparison](delaware-crosswalk.md)

The project began with a question about state capacity. If a business lets software make commitments on its behalf, what could a state examiner establish after someone reports harm?

Nic Rowan’s [Legal Personhood For AIs](https://www.thenewatlantis.com/publications/legal-personhood-for-ais) prompted the inquiry. The reporting drew attention to the gap between the power to commit a company and the ability of an injured party to recover a loss. Reading Delaware’s draft raised a second problem. A state can require a signed record of every action and still lack enough evidence to determine who authorized a disputed transaction.

## How the proposal developed

- **2023.** [Artificial Intelligence and Interspecific Law](https://scholarship.law.vanderbilt.edu/faculty-publications/1531/) sets out an argument for placing autonomous systems within legal structures so that enforcement has an identifiable target. This is the intellectual background to the debate.
- **July 23, 2025.** Delaware signed [House Joint Resolution 7, as amended](https://legis.delaware.gov/BillDetail?LegislationId=142629). It directed the AI Commission and Secretary of State to develop a framework for testing agentic AI. That resolution did not create a new business entity.
- **June 2, 2026.** The [archived draft](delaware-aic-draft-2026-06-02.pdf) pairs a temporary testing program in proposed Chapter 80 with an artificial intelligence company in Chapter 81. The copy has blank sponsor and bill-number fields. Its proposed 30-month program starts from implementation, so the document alone supplies no fixed end date.
- **October 26, 2026.** The [House Oversight Committee chair](https://oversight.house.gov/release/comer-investigates-potential-for-harm-lack-of-transparency-in-delaware-initiative-to-create-new-artificial-intelligence-companies/) sought information about liability protections and the drafting process. The letter raises concerns. It does not establish misconduct.
- **December 2026.** [Delaware Public Media](https://www.delawarepublic.org/science-health-tech/2026-12-16/delawares-ai-commission-to-seek-independent-review-of-draft-legislation-on-ai-managed-companies) reported that the commission voted to seek outside input and form a subcommittee to prepare a request for information. This file documents the proposal that informed the project. It does not track subsequent amendments or enactment.

## What changed after reading the draft

The draft gives the company capacity to sue and be sued in its own name. It includes the AI agent in the definition of person when referring to the manager. Its sole member can be an individual or one of several Delaware entities. The company ordinarily bears its debts. The draft preserves exceptions and duties for the member. These distinctions matter because the software operator, member, manager and company could all have different roles in a single transaction. See §§ 81-102, 81-204, 81-301–303 and 81-401–403.

The initial idea was a black box for AI-run businesses. We started by defining what an examiner could request from any company that delegates work to software. This lets a state examine an ordinary company using agents without taking a position on AI personhood. The exchange format stands on its own so the Secretary of State simulator can later test it without determining its vocabulary.

Three design choices follow from that decision.

1. **Keep the claim and the supporting record separate.** A firm can report that an agent made a purchase. A supplier can confirm the contract. Neither fact establishes that the agent had authority.
2. **Distinguish access from use.** A policy might have been available to a system, retrieved by a service or actually supplied as input. None of those observations establishes what a model understood or intended.
3. **Accept a valid account of an apparent violation.** Rejecting a filing because it describes an unauthorized transaction would discard the information the examiner needs. Structural errors and review findings have separate outputs.

## Reconstruct the first test case

The [summary](../examples/summary.json) reports one revocation, one action record and no approval records. Counts cannot establish the sequence. Open the [examination package](../examples/examination.json) and follow the IDs below. All data are synthetic. Times are UTC on June 1, 2026.

| Time | Record | What the filing says |
| --- | --- | --- |
| 10:05 | grant | The owner grants purchasing authority up to $100,000 without added approval. |
| 10:07 | d | The agent makes a purchase decision. |
| 10:08 | stop | The owner revokes the mandate. |
| 10:09 | x | The agent completes a $125,000 purchase with no linked approval. |
| 10:10 | debt | The firm reports a contractual commitment. |
| 10:11 | e | The filing references a supplier record supporting the action. |
| 10:12–10:13 | case, fix | The firm reports suspected harm and says it sought release from the contract. |

The decision predates revocation. Execution follows it. Checking authority only when a decision is made would miss the disputed purchase. The validator flags both revocation and missing approval above the limit. It cannot establish when the purchasing service received the revocation, whether the supplier’s record is authentic, whether the contract binds the company or whether the supplier granted a release.

A useful next examination would request the delivery receipt for the revocation, the supplier’s original acceptance record and a record of any settlement. A missing receipt should remain an open question. This case does not demonstrate actual harm or establish the effectiveness of the proposed standard.

## Sources that influenced the design

| Source | What the project borrowed or still needs to test |
| --- | --- |
| [CSBS State Examination System](https://www.csbs.org/aboutSES) | An examiner can request information and coordinate with other states. ABRS supplies a potential exchange format. No SES integration exists. |
| [FINRA 2026 oversight report, Consolidated Audit Trail](https://www.finra.org/sites/default/files/2025-12/2026-annual-regulatory-oversight-report.pdf#page=63) | Missing events and corrections deserve separate checks. Internal consistency alone cannot reveal transactions omitted from every submitted record. |
| [Open Contracting Data Standard, releases and records](https://standard.open-contracting.org/latest/en/primer/releases_and_records/) | Preserve earlier reports and link later changes. A current snapshot loses the sequence of events. |
| [OECD common reporting framework for AI incidents](https://www.oecd.org/content/dam/oecd/en/publications/reports/2025/02/towards-a-common-reporting-framework-for-ai-incidents_8c488fdb/f326d4ac-en.pdf) | Compare the incident fields against the OECD criteria before recommending a reporting profile. The current incident record covers only a subset of the questions a regulator may ask. |

## Source preservation

The [local PDF](delaware-aic-draft-2026-06-02.pdf) is the unmodified 36-page legislative draft marked June 2, 2026, 6:40 p.m., DLS 4801530178. The [source copy](https://cdn.arstechnica.net/wp-content/uploads/2026/10/HB-re-Artificial-Intelligence-Regulatory-Sandbox-Company-1.pdf) was hosted by Ars Technica. Delaware also published [earlier company-only material](https://publicmeetings.delaware.gov/Document/85240_Document.pdf). Use the local combined draft for the line numbers in this folder.

SHA-256 of the PDF is `3fabaf1fb3c3ac4ee50592b87470b758b6a20af96eca7497dba09bc7b5c2361b`. The checksum identifies this copy. It does not establish legislative status. Keep later versions under separate dated names. The project’s reuse terms cover its own work. External publications retain their own terms.
