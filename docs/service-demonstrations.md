# Service demonstrations: reinstatement and county onboarding

Open `/#/demonstrations` directly, from the home page, or from the last step of the guided demo. The six steps share a browser-session case record. **Start the demonstration over** clears only that record, never the shared registry.

## Policy basis

Absaroka is fictional. The current registry uses a five-year limit, $100 reinstatement fee and $35 per missed report (including late fee). The prototype retains those values and proposes the additional rules below. It does not modify the existing SOS rule engine.

| Source | Relevant precedent |
|---|---|
| [Washington RCW 23.95.615](https://app6.leg.wa.gov/rcw/default.aspx?cite=23.95.615) and [online filing instructions](https://www.sos.wa.gov/corporations-charities/business-entities/online-filing-instructions/reinstate-llc-pllc-profit-or-professional-service-corporation-online) | Five-year limit, missed fees, name eligibility, correction of grounds, registered agent. |
| [South Carolina §33-44-811](https://www.scstatehouse.gov/code/t33c044) | Two-year LLC deadline; tax clearance from Revenue. |
| [Oregon ORS 63.654 and 63.657](https://www.oregonlegislature.gov/bills_laws/ors/ors063.html) and [reinstatement guidance](https://sos.oregon.gov/business/register/pages/reinstate-a-business.aspx) | Routine online reinstatement, name amendment, five-year waiver on evidence of continued existence, written denial and appeal. |
| [Florida §605.0715](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0600-0699/0605/Sections/0605.0715.html) | LLC reinstatement at any time, fees and penalties, authorized representative and registered agent signatures. |
| [Iowa Code §489.710](https://www.legis.iowa.gov/docs/code/2026/489.html) | LLC reinstatement at any time; new name eligibility after five years. |

The proposed Absaroka rule applies in this prototype to domestic corporations and LLCs dissolved for missing annual reports. Before the second anniversary, the registry can approve a complete routine filing. From the second anniversary through the fifth, a filing examiner reviews the application; an additional $75 fee is proposed. The original name is reserved for two years; if another entity has taken the name, reinstatement requires a distinguishable new name. An applicant not listed in the registry must establish legal authority. After the fifth anniversary, no reinstatement is available in this policy model. The owner may form a new legal entity with a new identifier, but does not erase existing liabilities.

An alternative worth considering is Oregon's waiver for businesses that demonstrate continued existence after the normal deadline. The prototype deliberately uses the hard deadline already implemented in the registry instead of adding a waiver. The two-year examination threshold, examination fee and name-reservation period are policy proposals, not requirements copied from the listed states. The model does not require Revenue clearance as a condition of state standing, preserving the existing independent-agency rule.

## Demonstration script

1. **High Plains Welding:** review the missed 2026 annual report, confirm the registered agent and certify authority. Submit the $135 assessed filing; the simulated registry approves immediately.
2. **Solstice Machine:** dissolved October 27, 2023. The original name was taken after the two-year reservation period. Enter a new LLC name and choose an applicant not listed in the registry. Leave evidence unchecked and submit the $315 assessed filing. State standing is not restored yet.
3. **State examiner:** open the same case. If the applicant chose a role not listed in the state's records, **Approve** stays unavailable until proof is attached. Choose **Ask for more information**, enter a message, return to the applicant, include the simulated resolution, and resubmit. Approve, then return to the applicant to see the business reinstated under its original ABI. Denial is also supported with a reason.
4. **Cedar Basin Supply:** five-year period expired October 27, 2025. New formation is the available path. It links to the existing portal's real demonstration formation flow; submitting there does change shared demo records.
5. **Halvorsen County:** authorize participation, publish jurisdiction/fee/questions, simulate an adapter test, and activate the service. Halvorsen County's actual synthetic geography includes three unincorporated places (Bison Draw, David, Solomon Station) and five incorporated cities, which remain outside this proposed county registration service.
6. **Prairie Instrument Repair:** before activation the county service is unavailable. After activation, a local registration is available for $45; answer the county's own questions, file and review the county receipt. Customer-facing premises require simulated clerk approval.

## Implementation boundaries

The standalone route uses the existing portal's HTML helpers and CSS. The guided demo links to it from its last step and tucks itself away while these scenarios are open. State changes are shared across views using sessionStorage, with a visible transaction history. The local onboarding checklist and routing are a policy and operational simulation. It does not register a real X-Road member, change the service catalog or run a network test. Fees are assessed but not collected. Evidence is represented by a checkbox; no upload, electronic-signature verification or secure identity proofing occurs. The policy model treats the name collision as seeded scenario data and does not query the live registry. The reviewer can request corrections, approve or deny, but formal appeals and policy-waiver proceedings are outside scope.

To implement this in the live demo, add persistent dissolution events and an exact calendar anniversary calculation, policy-versioned reinstatement requirements, pending SOS case records with signed submissions and name reservations, review endpoints, and receipts that update the existing filing aggregate after a decision. Recheck authorization, name eligibility and payment before approval; avoid duplicated filings when requests are retried. County onboarding would register the member and subsystem, configure rights on the relevant security servers, validate the published capabilities and refresh discovery. The existing gateway can discover a new participating licensing service without hard-coded portal questions. Keep each decision and source record with the agency that owns it.

## Manual acceptance checks

- Direct entry works and the guided demo's last step links to the walkthrough.
- **Start the demonstration over** clears the simulation without changing the shared demo.
- Recent submission shows reinstated; older submission remains pending.
- An unlisted signatory without evidence cannot be approved; returning for information and resubmitting with evidence enables approval.
- Denial requires a reason; applicant sees that reason.
- Expired entity cannot submit reinstatement.
- County registration is unavailable before activation and available afterward.
- Local review changes only county status.
- Back/next and direct step links retain case state for the browser session.

These checks are a walkthrough for reviewers. On December 9, 2026, all six steps were run in Chromium at 390 and 1280 pixels wide, with no script errors and no sideways scrolling.
