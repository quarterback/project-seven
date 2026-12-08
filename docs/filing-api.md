# Filing API

For bookkeepers, registered agents, payroll providers and other software that files for Absaroka
businesses. It is the same API the portal uses; nothing here is reserved for the state's own
application. The live reference, generated from the code, is at `/docs` on a running gateway.

Base URL: `http://localhost:8000/api/v1` in the local environment.

## The model

- **Your software is a client.** It signs in with client credentials and acts as `client:<client_id>`.
- **It acts for a principal**: a business (`business:<ABI>`) or, when forming a new business, the founder
  (`person:<id>`).
- **It needs a grant.** An owner (a governor on the Secretary of State's record) grants your client
  specific actions for a period, and can revoke the grant at any time.
- **Every authority checks.** The gateway checks your grant before it starts. The Secretary of State,
  the Department of Revenue and each local government check it again with the authority register before
  acting. A refusal names the reason.

| Action | Lets the client |
|---|---|
| `requirements.read` | See what is due and the status of filings (implied by any filing action) |
| `business.form` | Register a new business for the founder |
| `annual_report.file` | File annual reports |
| `business.reinstate` | Reinstate an administratively dissolved business |
| `tax.register` | Open tax accounts |
| `tax.returns.file` | File tax returns |
| `license.apply` | Apply for local licenses |
| `license.renew` | Renew local licenses |

A grant to form a business names the founder (`person:<id>`), because the business does not exist yet.
It also covers the business formed under it, for the actions it lists, so one application can finish
the tax and local parts. It does not cover the founder's other businesses.

## 1. Sign in

```http
POST /token
{"client_id": "mercer-bookkeeping", "client_secret": "demo-mercer-secret"}
```
```json
{"access_token": "eyJ…", "token_type": "bearer", "expires_in": 28800}
```

Send `Authorization: Bearer <access_token>` on every other call. Demonstration clients and secrets are
listed at `GET /demo/personas`. Real client registration is out of scope.

## 2. Find out what you may do

```http
GET /me
```
```json
{"actor": "client:mercer-bookkeeping", "name": "Mercer Bookkeeping", "kind": "client",
 "grants": [{"grant_id": "grant-seed-lindqvist", "principal": "business:8313374-8",
             "actions": ["requirements.read", "annual_report.file", "tax.returns.file", "license.renew"],
             "issued_by": "person:P-100005", "expires_on": "2027-…", "active": true, …}]}
```

## 3. Read everything due

```http
GET /businesses/8313374-8/requirements
```
```json
{"abi": "8313374-8", "name": "Lindqvist Bookbinding LLC", "state_status": "active",
 "requirements": [
   {"id": "sos.annual_report_due", "action": "annual_report.file", "authority": "Absaroka Secretary of State",
    "title": "File the 2027 annual report", "fee": "$10.00", …},
   {"id": "dor.returns.dor-…", "action": "tax.returns.file", "authority": "Absaroka Department of Revenue",
    "title": "File 1 overdue sales and use tax permit return", "periods": ["2026-Q3"], "fee": "$5.00", …},
   {"id": "city.renew.KB-BL-001248", "action": "license.renew", "authority": "City of Kettle Butte",
    "title": "Renew license KB-BL-001248 for 2027", "fields": [{"id": "employees_in_city", …}], "fee": "$40.00", …}],
 "total_fees": "$55.00", "fees_collected": false, "sources": […], "correlation": "txn-…"}
```

Each requirement comes from the authority that decides it. `fields` lists the authority's own questions.
For renewals, answers the authority already has are reused unless you send new ones.

## 4. File

One filing can cover requirements from several authorities. Send `submit: false` first to see the plan.

```http
POST /businesses/8313374-8/filings
{
  "items": ["sos.annual_report_due", "dor.returns.dor-…", "city.renew.KB-BL-001248"],
  "answers": {
    "dor.returns.dor-…": {"tax_cents": {"2026-Q3": 41250}},
    "city.renew.KB-BL-001248": {"fields": {"employees_in_city": 2}}
  },
  "updates": {"contact": {"email": "office@example.test"}},
  "registered_agent_confirmed": true,
  "submit": true
}
```

`items` is optional. Without it, every outstanding requirement is filed, so your grant must cover all of them. `updates` changes the
common record (addresses, registered agent, contact) once. It goes to the authorities in the filing
that keep that information.

The response has one part per authority, each with that authority's receipt:

```json
{"application_id": "fil-…", "kind": "renewal", "status": "complete", "abi": "8313374-8",
 "principal": "business:8313374-8", "actor": "client:mercer-bookkeeping", "correlation": "txn-…",
 "parts": [
   {"authority": "Absaroka Secretary of State", "action": "annual_report.file", "status": "approved",
    "receipt": {"receipt_id": "rcpt-…", "grant": "grant-seed-lindqvist", "messages": ["Annual report filed for 2027."], …}},
   {"authority": "Absaroka Department of Revenue", "action": "tax.returns.file", "status": "approved", …},
   {"authority": "City of Kettle Butte", "action": "license.renew", "status": "approved", …}],
 "fees": {"total": "$55.00", "collected": false}}
```

Statuses: `approved`, `pending` (the authority is reviewing), `requires_action`, `rejected`, `failed`
(the authority could not be reached; send again with `POST /filings/{id}/submit`) and `skipped`
(waiting on an earlier part, such as a reinstatement). Parts already approved or pending are never sent
twice.

Reinstatement works the same way. The requirement `sos.reinstatement` appears for an administratively
dissolved business, and local renewals in the same filing wait for it.

## 5. Register a new business

The founder grants your client `business.form` (plus `tax.register` and `license.apply` to finish the
application) on `person:<their id>`. Then:

```http
POST /applications
{
  "on_behalf_of": "person:P-100001",
  "business": {
    "legal_name": "Two Forks Feed and Seed LLC", "entity_type": "llc",
    "principal_address": {"line1": "14 Rail Spur Road", "place_id": "two-forks", "zip": "57805"},
    "registered_agent": {"name": "Dana Whitaker", "line1": "14 Rail Spur Road", "place_id": "two-forks", "zip": "57805"},
    "governors": [{"name": "Dana Whitaker", "role": "member", "person_id": "P-100001"}],
    "activity": {"code": "agriculture"}, "employees": 2, "sells_taxable": true
  },
  "local_fields": {"operated_from_residence": false, "daily_road_traffic": true}
}
```

Before applying, `GET /requirements/new?place_id=two-forks&entity_type=llc&activity=agriculture`
lists the authorities involved, their fees and the local questions (`local_fields`). Places come from
`GET /places?q=…`.

### Addresses: place id or ZIP+4

Many places share a five-digit ZIP code (57805 serves four places, among them Two Forks and Haywell), so an address must
say which place it is in. Send either:

- `place_id`, with the ZIP the place uses, or
- a ZIP+4 (`"zip": "57805-8850"`) and no `place_id`. Each place has its own add-on ranges in each ZIP,
  so a ZIP+4 names one place. Add-ons 9000–9999 are reserved for post office boxes and firms and name
  no place.

If you send both, they must agree. Before applying, resolve an address to see where it goes:

```http
GET /addresses/resolve?zip=57805-8850
```
```json
{"zip": "57805-8850",
 "place": {"place_id": "two-forks", "name": "Two Forks", "type": "unincorporated"},
 "county": {"county_id": "kettle-butte-county", "name": "Kettle Butte County"},
 "local_authority": {"name": "Kettle Butte County", "service": "LOC/KETTLE-BUTTE-COUNTY/LICENSING/licensing",
                     "on_exchange": true}}
```

A five-digit ZIP shared by several places returns 422 `AmbiguousAddress` with the candidate places
(`{"place_id": "clearbutte", "name": "Clearbutte"}`, …).
`GET /places?q=57805-8850` and `GET /requirements/new?zip=57805-8850&…` accept a ZIP+4 too, and
`/places` results list each place's ranges under `zip4`.

If the registry rejects the name, fix it and resubmit only what is unfinished:

```http
POST /applications/{id}/resubmit
{"business": {"legal_name": "Two Forks Feed and Grain LLC"}}
```

## Grants (for the owner's side)

Owners manage grants in the portal. The API is:

```http
POST /grants          {"principal": "business:8313374-8", "client_id": "mercer-bookkeeping",
                       "actions": ["requirements.read", "annual_report.file"], "days": 365}
GET  /grants?principal=business:8313374-8
POST /grants/{grant_id}/revoke
```

Only a person who can act for the principal as themselves or as a governor can grant or revoke.

## Errors

Errors use FastAPI's `detail` envelope with a type and message. A refusal includes the authority
register's answer:

```json
{"detail": {"type": "NotAuthorized",
            "message": "client:prairie-filing has no authority to annual_report.file for business:8313374-8.",
            "authority_check": {"allowed": false, "basis": "no_authority", …}}}
```

| HTTP | type | Meaning |
|---|---|---|
| 401 | `Unauthenticated` | Missing or bad token |
| 403 | `NotAuthorized` | No grant, the grant does not list the action, or it is revoked or expired |
| 404 | `NotFound` | No such business, application or grant |
| 422 | `Invalid`, `NothingToFile`, `AmbiguousAddress` | The request is incomplete, nothing due matches `items`, or a shared ZIP needs a place id or ZIP+4 |
| 502 | exchange fault | An authority or the exchange did not answer; the part is `failed` and can be sent again |

## Tracing

Every response that starts work includes a `correlation` id. `GET /transactions/{correlation}` lists
every exchange message the transaction caused, including each authority's grant check. It is
demonstration instrumentation; in production, each organisation's X-Road message log is the record.

See `clients/mercer_bookkeeping.py` for a complete client in about 100 lines of standard-library Python.

## AI agents

An AI agent uses this API through the MCP server in `agents/absaroka_mcp.py`, under its own client
credentials and owners' grants, like any other client. `GET /clients` marks such clients with
`"kind": "agent"`, and `GET /me` returns `"software": "agent"` for them. See
[architecture.md](architecture.md#the-ai-agent-lane).
