# How the Absaroka Business Exchange handles a filing

Absaroka is a fictional state. The interactive guide simulates a case in the browser. The [portal tour](https://project-seven.fly.dev/#/tour) runs transactions against shared synthetic records. Neither environment connects to Kansas. The engineering choices below describe the prototype. The policy and operational questions identify work a state would still have to do.

## How the model assigns responsibility

The starting point for the domain model is the decision an office has authority to make. Consider the bakery on the morning before its inspection. The business exists in the registry, Revenue has opened an account and the city has yet to issue a license. A single field called “business status” would force a developer to choose which of those facts to lose.

Each service defines a business according to the work it does. In domain-driven design, this boundary is called a bounded context. The registry tracks an entity and the people who can act for it. Revenue needs to know which taxes apply and which returns are due. A local office needs to know where the work takes place and which reviews the site requires. The city uses a calendar year. The county uses a July-to-June term. A change to the county’s renewal calendar belongs in its rules.

The Absaroka Business Identifier (ABI) lets the portal relate those records. An application ID identifies one piece of work. A correlation ID lets staff follow messages across services. None of these identifiers grants access.

The gateway builds a view of the business when a reader asks for it. It looks up the registry record and calls participating licensing services. It checks requirements.read before including restricted tax details. A failed lookup can leave a gap in the result. Consumers should inspect the source information before concluding that an agency has no record.

## Where information persists

| Component | What it retains | Source |
| --- | --- | --- |
| Registry | The office records entities, governors, annual reports and filings. | abx/services/sos.py |
| Revenue | The department maintains accounts and returns. | abx/services/dor.py |
| City | The city records licenses, events and reviews. | abx/services/city.py |
| County | The county keeps its coded registration records behind a translation service. | abx/services/county.py and county_legacy.py |
| Authority register | The register stores grants and the results of permission checks. | abx/services/authority.py |
| Gateway | The gateway saves the request body, participant identities, component receipts, identifiers and overall status. | abx/gateway.py, applications |
| Exchange instrumentation | The demo records request and response bodies along with routing and timing information. | abx/common.py, Exchange and trace |

The application separates the services’ records into SQLite files. Services call each other through defined operations. The hosted Docker configuration runs them in one process with access to a common data directory. The separation depends on application behavior. A process with access to the directory could read multiple files.

The gateway and trace logs deserve their own records policies. For example, removing an address from the registry would leave copies in earlier filings and potentially in message logs. Before a pilot, identify who can retrieve each copy, document retention periods and test how staff correct records. Limit routine telemetry to necessary metadata. Restrict access to any retained payloads and the demo’s administrative and trace endpoints. Use separate service credentials and storage permissions to enforce agency boundaries.

## How the gateway submits the bakery application

1. The gateway discovers providers through the exchange and matches their coverage to the place. It prepares a plan with a separate part for each office. The guide pauses between steps for explanation. The portal normally runs the sequence in one submission.
2. The gateway sends the business object to the registry at /formations under business.form. If the receipt lacks an ABI, the gateway skips the dependent steps. Registration establishes the identifier that the other offices need.
3. The person or software sending the request remains the actor. The principal now becomes business:{abi}. The gateway calls /registrations under tax.register. It sends abi, activity, answers.sells_taxable and answers.has_employees. It derives that last value from employees > 0. Revenue can determine whether the business has employees without receiving the head count in that request.
4. The gateway sends abi, the full business object and fields to /applications under license.apply. The local office gets a broader payload than Revenue. A useful next design change would define an explicit list of allowed fields per local transaction. A new field added to the shared business object could otherwise travel to local offices automatically.
5. The gateway saves each receipt. When someone checks the application, refresh_pending can look up a pending license by ABI and license number. If the lookup fails, the gateway keeps the earlier state. An operator should be able to distinguish a delayed refresh from a delayed review.

The example illustrates the cost of central coordination. The gateway can tell the applicant where work stopped because it persists the original request and the results. This also gives the gateway responsibility for protecting data that several offices supplied.

## How the exchange handles different systems

A city can expose the licensing operations directly. The county adapter translates between those operations and an older registration file. It converts coded flags, uppercase names and compact dates. A commercial site with daily traffic triggers a road review. The county controls that rule. The adapter must preserve the meaning of a pending decision when it translates the county’s codes.

When a locality has no matching service, the plan marks its part not_available. The gateway excludes that part from the overall status. A complete portal application can still require a separate visit to the local office. A reporting system that counts completed applications as fully licensed businesses would overstate the result.

The hosted configuration uses a reference router. The repository also supports X-Road 7 with security servers. The service identifiers and operations give both configurations a common routing model. A successful run on the reference router cannot establish how independently operated agencies would manage certificates, outages or membership.

## What happens after a partial failure

The gateway coordinates a series of local decisions. An approved registration can survive a failed tax request. On another attempt, submit_application skips the approved formation and can retry failed parts. For renewals, submit_filing skips approved and pending items. A blocked state filing can hold up a license renewal.

The overall function checks for errors first, then unfinished preparation, then pending review. Its possible results are action_required, prepared, pending and complete. A consumer needs the individual receipts to explain what happened.

One failure case warrants a pilot test. Suppose Revenue opens an account and the network drops its reply before the gateway saves it. A correlation ID helps locate the request. The state would still need to establish how Revenue recognizes a duplicate and how staff reconcile an uncertain result before retrying. The demo does not establish exactly-once delivery.

## How delegated authority works

The receiving service checks the principal, actor, requested action and any grant through the authority register. The register can recognize someone acting for themselves or a person listed as a governor of the business. It can also recognize a formation grant from a governor that covers a subsequent action. For delegated requests it evaluates the actor, scope, expiration and revocation. Certain action grants also allow requirements.read. Review that implied read access before adopting the model.

The Model Context Protocol client in agents/absaroka_mcp.py calls the filing API. prepare_filing creates a plan with submit set to false. submit_filing checks whether the session prepared the filing ID and returns a 409 error for an unknown ID. This check establishes session history. It cannot establish that an owner saw and approved the exact contents. A production design would need an approval record tied to the version the owner reviewed.

In the portal tour, Kestrel Assistant has permission to handle an annual report and a city license. The authority register denies its attempt to file a tax return. The trace lets staff inspect which permission was missing.

## How to assess a possible pilot

Start with a participating office that can look up a record by identifier. Compare its existing status definitions with the proposed exchange contract. Ask the office to demonstrate how it corrects an error, reverses a decision and handles a lost response. Determine who supports the applicant while the systems disagree.

A pilot could measure repeat data entry, elapsed time by office, unresolved cases after a retry and the number of fields each recipient actually uses. The prototype supplies no measured savings. It uses demonstration identities and calculates fees without collecting payments.

## How to verify the implementation

The [API specification](https://project-seven.fly.dev/openapi.json) describes the gateway. The [interactive documentation](https://project-seven.fly.dev/docs) lists request and response models. The accompanying architecture.json relates operations to code and records. For a read-only briefing, use these documents. No sign-in, grant, filing or administrative action is necessary.

In the project source, inspect plan_parts, submit_application, overall, refresh_pending, business and submit_filing in abx/gateway.py. Compare decide in abx/services/authority.py with Context.with_action in abx/common.py. The distinction between the party represented and the actor explains why the same person can continue a filing after the registry creates a new entity.