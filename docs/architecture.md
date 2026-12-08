# Architecture

The design follows from one rule: **each authority keeps its own records and makes its own decisions.**
The exchange moves requests between them. The portal and the filing API collect information once and
show one status, but they hold none of the authorities' data and decide nothing for them.

## Participants

```
                    ┌────────────── people ──────────────┐   ┌──── third-party software ────┐
                    │  portal (browser)                  │   │  Mercer Bookkeeping, …       │
                    └───────────────┬────────────────────┘   └──────────────┬───────────────┘
                                    │  filing API /api/v1 (same for both)   │
                              ┌─────▼───────────────────────────────────────▼─────┐
                              │ gateway  = exchange client GOV/SOS/PORTAL          │
                              │ applications and filings in progress, no records   │
                              └─────────────────────────┬──────────────────────────┘
                                                        │ X-Road REST: /r1/AB/{class}/{member}/{subsystem}/{service}/…
             ┌────────────────────────────────── exchange (X-Road or reference router) ───────────────────────────┐
             │                                                                                                      │
   ┌─────────▼─────────┐   ┌──────────────────┐   ┌────────────────────┐   ┌─────────────────┐   ┌─────────────────▼──────┐
   │ GOV/SOS/REGISTRY  │   │ GOV/SOS/AUTHORITY│   │ GOV/DOR/TAX        │   │ LOC/KETTLE-BUTTE│   │ LOC/KETTLE-BUTTE-COUNTY │
   │ entity registry   │   │ authority        │   │ tax registration   │   │ /LICENSING      │   │ /LICENSING  (adapter)   │
   │ sos.sqlite        │   │ register         │   │ dor.sqlite         │   │ city license    │   │   │                      │
   └───────────────────┘   │ authority.sqlite │   └────────────────────┘   │ city-….sqlite   │   │   ▼ legacy BUSREG tables │
                           └──────────────────┘                            └─────────────────┘   └─────────────────────────┘
```

Every box has its own process and its own SQLite database. The services call each other only through
the exchange. Revenue, for example, asks the registry whether a business exists and is in good standing
over `GOV/SOS/REGISTRY/registry`; it never opens the registry's database.

The **county** shows how a government with an old system joins. Its records stay in a legacy schema:
fixed-width codes, `YYYYMMDD` dates, amounts as text, SIC codes and a pending queue. A thin adapter
(`abx/services/county.py`) publishes the same standard transactions as the city, translating in both
directions. The county does not have to replace its system to be on the exchange.

## Transactions, not one giant form

The common application is not one form that every authority must accept. It is:

1. **A shared record.** The business's name, type, addresses, registered agent, governors, activity,
   contact, employees and whether it sells taxable goods. It is collected once.
2. **Standard transactions.** `business.form`, `tax.register`, `license.apply`, `annual_report.file`,
   `business.reinstate`, `tax.returns.file` and `license.renew`. Each authority implements the ones it
   is responsible for.
3. **Capability discovery.** Each licensing authority publishes `GET /capabilities`: its jurisdiction
   (which places it covers), fees, term, extra questions and reviews. The gateway lists licensing
   services with the exchange's `listClients` metaservice and reads their capabilities. A new county
   joins by registering a `LICENSING` subsystem and publishing capabilities, with no change to the
   portal. A place no authority covers is reported as **not on the exchange**, not hidden.

   An address names its place. Absaroka has about 625 cities and many unincorporated places on far
   fewer ZIP codes, so a five-digit ZIP is often shared. The shared geography (absaroka 0.3) gives each
   place its own ZIP+4 add-on ranges within each ZIP it uses, so a ZIP+4 names exactly one place. The
   gateway accepts a place id, a ZIP+4, or both (and checks that they agree). With only a shared
   five-digit ZIP it asks which place, rather than guessing. The authority that covers the place gets
   the application; the county's legacy file has no ZIP+4 field, so its adapter stores the five digits.
4. **Local extensions.** Each local authority's extra questions are answered once in the application
   and sent only to that authority.
5. **A common receipt.** Every authority answers with the same receipt structure:

```json
{
  "receipt_id": "rcpt-…", "authority": "City of Kettle Butte", "action": "license.apply",
  "status": "pending",
  "received_at": "2026-12-08T…", "correlation": "txn-…",
  "principal": "business:4208741-5", "actor": "person:P-100001", "grant": null,
  "record": {"license_no": "KB-BL-001251"},
  "fee": {"cents": 9000, "display": "$90.00", "collected": false},
  "messages": ["Application KB-BL-001251 received.", "Food service needs a health inspection …"],
  "next_steps": ["The city will schedule the inspection. The license is issued when it passes."]
}
```

Receipt statuses are `approved`, `pending` (accepted, waiting on the authority's own review),
`requires_action` (the applicant must change something) and `rejected`. An application's parts can
also be `planned`, `skipped` (waiting on an earlier part), `failed` (the authority could not be
reached) or `not_available` (no authority on the exchange covers it). The application's overall status
is derived from its parts: `complete`, `pending`, `action_required` or `prepared`.

Order matters only where the law makes it matter. The Secretary of State must create the business before
Revenue and the local authority can register it. Then those two run independently. If a name is
taken, the registry says `rejected`. The applicant changes the name and resubmits, and parts already
approved are not sent again.

## Principal, actor, grant, correlation

Every exchange message carries four context headers besides X-Road's own:

| Header | Meaning |
|---|---|
| `X-Absaroka-Principal` | Whom the action is for: `business:<ABI>` or `person:<id>` |
| `X-Absaroka-Actor` | Who is acting: `person:<id>` or `client:<client_id>` |
| `X-Absaroka-Grant` | The grant the actor relies on, when it is not acting for itself |
| `X-Absaroka-Correlation` | One id for every message in one application or filing |
| `X-Absaroka-Action` | The standard transaction being attempted |

`X-Road-Client` says which **system** sent the message, and X-Road authenticates it. The Absaroka
headers say which **person or software** it is for and on whose authority. The two are kept apart on
purpose. The portal is one system acting for many people.

### The authority register

The Secretary of State runs the authority register as its own subsystem with its own database. It
answers one question: may this actor take this action for this principal? The answer is yes when:

- the actor is the principal (a person acting for themselves), or
- the actor is a person the registry lists as a governor of the business (the register asks the
  registry over the exchange), or
- the actor holds an active grant from such a person that lists the action, or
- the actor formed the business under a founder's grant that lists the action. A grant to form a
  business must name the founder, because the business does not exist yet. It carries over to the one
  business formed under it, so the software can finish the tax and license parts of the same
  application. It does not reach the founder's other businesses.

**Every agency asks the register itself.** The gateway checks first, to fail fast. Then the registry,
Revenue, the city and the county each call `GOV/SOS/AUTHORITY/grants/verify` before acting. None of
them takes the gateway's word. A grant revoked between two parts of a filing stops the later parts.
The register logs every check: who asked, for whom, what was decided and why.

Grants are issued only by a person who can act for the principal as self or governor. Software cannot
pass a grant on.

## Evidence

- Each authority stores the correlation id with what it records. The registry and Revenue also store
  the actor. The registry stores the grant. The city stores the actor on each license event. The
  county's legacy system has nowhere to put any of this, so its adapter writes the transaction id into
  the history record's remark field.
- The authority register stores every check.
- On X-Road, each Security Server signs, time-stamps and logs every message. That gives each
  organisation its own evidence of what it sent and received, under its own control.
- For the demonstration, every participant also appends to a shared `trace.jsonl`, which the
  **Under the hood** page reads. This is instrumentation for the demo, not part of the design. In
  production, each organisation's message log is the record.

## Status kept separate

A business can be in good standing with the state, delinquent with Revenue and unlicensed in its city,
all at once. The portal never folds these into one "status". It shows each authority's answer beside
the others. Each authority applies its own rules and terms: the state's annual report and 180-day path
to dissolution, Revenue's quarterly returns, the city's calendar-year license and the county's
July–June registration. The county even renews a registration for a dissolved business. That is a
local policy choice, and the exchange does not override it.

## Separable parts

| Part | Can be replaced by |
|---|---|
| Exchange | The reference router and X-Road are interchangeable. Services see the same requests from both. |
| Gateway and portal | Any client with the right X-Road access rights. The portal is one consumer of the filing API. |
| An authority | Any implementation of its standard transactions and `capabilities`. The county shows a legacy system behind an adapter. |
| The authority register | A national or vendor delegation service that answers `verify` the same way |

## The AI agent lane

AI agents use the same rails as everything else. An agent connects over MCP to
`agents/absaroka_mcp.py`. That server is one more client of the filing API, with its own client
credentials, and it acts only under grants owners have issued to it:

```
AI agent (MCP host) --stdio--> MCP server --> filing API (gateway) --> exchange --> SOS, DOR, city, county
                                 actor: client:kestrel-assistant      every agency checks the grant
```

- **No new access.** The agent gets nothing a bookkeeper's software lacks. Its actor is
  `client:<id>` like any client, and the authority register and each agency check it the same way. The
  client directory marks it as an AI agent (`kind: agent`), so an owner sees what they are granting to.
- **Principal and actor stay separate.** Receipts, the gateway's records and every exchange message
  name the business as principal and the agent as actor, with the grant and a correlation id.
- **Read freely, file in two steps.** The tools that look things up and read requirements change
  nothing. `prepare_filing` stores a draft at the gateway but sends nothing to any agency, and returns
  the plan: which authority gets what, the expected fees, and what was left out because the grant does
  not cover it. `submit_filing` is the only tool that sends anything to an agency, and it accepts only a
  filing prepared in the same session. The server tells the agent to submit only when the owner has
  seen the plan and said to file it. Both tools are marked as not read-only, so an MCP host can ask the
  owner before either runs.
- **A refusal is an answer.** When an agency or the register says no, the agent receives the reason as a
  tool result it can explain to the owner, not a protocol failure.

The demonstration agent, Kestrel Assistant, holds a grant from Teresa Holm for her annual report and
city license renewal. Her tax returns are not in the grant, so the agent prepares the other two and tells
her the returns are hers to file.

The MCP server is deliberately thin: a grant-scoped client, not a second front door. A general
delegation register, agent identity beyond client credentials, and owner confirmation enforced outside
the agent's host are the longer-term pieces; see [the PRD](delegated-authority-exchange.md).
