# One Stop Business Portal (OSBP)

**This demo shows how a business owner can register a business, open a tax account and apply for a local license through one website.**

An owner enters the business details once. Each agency keeps its own records and decides whether to approve its part of the application. The owner can also authorize software to file on their behalf.

The separate [Python SDK](docs/transaction-sdk.md) helps developers track what happens to a request after they send it to another organization.

Absaroka is a fictional state. Its geography comes from
[quarterback/absaroka](https://github.com/quarterback/absaroka): 105 counties and about 625 cities at
roughly the scale of Kansas. Every business, person, license, tax account and fee here is synthetic.
None of it describes a real government, business or person.

## What it shows

Three kinds of institution run their own services, each with its own database, API and rules. None of
them reads another's database.

| Authority | Decides | Exchange service |
|---|---|---|
| Secretary of State | Entity registration, annual reports, administrative dissolution and reinstatement. Also runs the **authority register** (who may act for whom). | `GOV/SOS/REGISTRY/registry`, `GOV/SOS/AUTHORITY/grants` |
| Department of Revenue | Tax accounts, returns, tax standing | `GOV/DOR/TAX/tax` |
| City of Kettle Butte | City business license: calendar year, fees by employee count, health inspection for food service | `LOC/KETTLE-BUTTE/LICENSING/licensing` |
| Kettle Butte County | County registration for unincorporated places: July–June term, road and environmental reviews. Runs on a **legacy database behind an adapter**. | `LOC/KETTLE-BUTTE-COUNTY/LICENSING/licensing` |

These sit on an exchange. It is **real [X-Road](https://x-road.global/) 7** (Central Server, test CA and
two Security Servers, unmodified NIIS images), or, for development and tests, a small reference router
that implements the same REST routing. On top of the exchange:

- **Search** by name, ABI (Absaroka Business Identifier), location or status. One business view is
  assembled from every authority, and each part says where it came from.
- **A guided demo and the decisions behind the design.** The site opens with a guide that plays through the
  real portal by itself and explains each design choice as it comes up. See [Put it online](#put-it-online).
- **The common application.** One shared record, standard transactions (`business.form`,
  `tax.register`, `license.apply`) and the local authority's own extra questions. The portal finds the
  local authority from the business's place by asking the exchange who offers licensing and what each
  covers; no county or city is configured in the portal. An address can be given by its ZIP+4, which
  names one place even where several places share a ZIP code. One status comes back, built from each
  authority's receipt.
- **Renewal and reinstatement.** Everything due, from every authority, cleared in one filing. State
  standing, tax standing and local license status stay separate, because separate authorities decide them.
- **Delegated filing.** An owner grants a bookkeeper or filing software specific actions for a period.
  The software uses the same API as the portal. Every agency checks the grant with the authority
  register before it acts. Each message carries the principal, the actor, the grant and a correlation id.
- **An AI agent lane.** AI agents come in over MCP through `agents/absaroka_mcp.py`, which is one more
  client of the filing API under owners' grants. It reads freely, prepares a filing without sending it,
  and submits only what it prepared, once the owner says so.
- **Under the hood.** Every exchange message behind a transaction, and each agency's own console with its
  review queue.

Fees are calculated and shown but never collected. Identity verification, payments, interstate
federation, a general authorization platform and monitoring are out of scope.

## Run it

### Quick: reference router (Python only)

```bash
python3 -m pip install -r requirements.txt
python3 -m abx.run
```

Open http://127.0.0.1:8000. The API reference is at http://127.0.0.1:8000/docs. It seeds about 6,000
businesses on first run; `--reseed` starts over. Set `ABX_PORT` to use another port.

### Put it online

The Docker image on its own runs everything above, with the reference router, as one web service
on one port (`PORT`, else 8000). It runs every service in a single Python process
(`python3 -m abx.run --one-process`), uses about 70 MB of memory and starts in seconds, seeding
fresh data when its disk is empty.

- **Render:** the repository has a blueprint, `render.yaml`. In Render choose **New → Blueprint**,
  pick this repository and branch, and apply. The free plan sleeps after a period without visitors
  and starts again on the next visit (with fresh data, as its disk does not persist).
- **Anywhere else that runs a Dockerfile** (Fly.io, Railway, a server with Docker): build the image
  and run it with port 8000 published, for example `docker run -p 8000:8000 <image>`.

Everyone who opens it sees the same data and can sign in as any demonstration person, so it suits
showing the design to a few people.

**The site opens with a guided demo that plays by itself.** Send people the bare address. A small card sits
beside the part of the real portal it explains, with the rest of the page dimmed, and takes them through it
in about 6 minutes without a click: one application to three
agencies, the messages on the exchange, a city's review, renewals, a bookkeeper, an AI assistant, a county
on an old system and a city that hasn't joined. Each step says what's on screen and answers the question a
reader would ask about it, such as why the site looks plain or who checks a filer's permission. Each step
stays up long enough to read, then the guide signs in, fills in the form or sends the filing itself. A thin
bar on the card shows the time left. The reader can pause it, go back or skip ahead, Esc tucks it into a
small "Resume demo" pill, and it waits while they use the portal. On a phone the card is a caption fixed to
the bottom of the screen. Nothing in it is mocked;
it drives the same pages and filing API as any visitor.

The guide is also offered after any sign-in, and `/#/guide` opens it from anywhere (`/demo/` and `/#/tour`,
its earlier addresses, lead there too). `/#/decisions` lists every decision on one page, with the
alternative to each and what it costs. The guide and its writing rules are in `portal/guide.js`.

A separate interactive walkthrough at `/#/demonstrations` covers recent and older dissolutions, state examination, expired eligibility and county onboarding. These proposed-policy scenarios are resettable and browser-local: they do not change the live exchange or shared registry. See [the reinstatement and county onboarding prototype notes](docs/service-demonstrations.md). To start over with fresh data, start a new container (on Render,
restart or redeploy the service).

### Real X-Road (Docker)

```bash
cd xroad
docker compose up -d
python3 setup.py
```

`setup.py` configures the X-Road instance `AB` through the Central Server and Security Server REST
APIs, following the NIIS workshop guide's steps. It takes about ten minutes, mostly waiting for global
configuration to reach the Security Servers. It is safe to run again. Then open http://localhost:8000.
The services, portal and API are the same; only the exchange underneath differs. See
[docs/xroad-investigation.md](docs/xroad-investigation.md).

Call a service through a Security Server yourself:

```bash
curl -H 'X-Road-Client: AB/GOV/SOS/PORTAL' http://localhost:1080/r1/AB/GOV/SOS/REGISTRY/registry/capabilities
```

### Tests

```bash
python3 -m pytest tests
```

The tests start the reference-router stack on port 8010 with fresh data and walk through each scenario.
The same scenarios run over real X-Road against a freshly seeded Docker stack:

```bash
ABX_TEST_BASE=http://127.0.0.1:8000 ABX_TEST_EXCHANGE=http://127.0.0.1:1080 \
  ABX_TEST_EXCHANGE_LOCAL=http://127.0.0.1:2080 python3 -m pytest tests
```

## The demonstration people

Sign in as any of them from the portal (choose **Sign in**). The date is fixed at 2026-12-08 so the
stories hold. `ABX_TODAY` changes it.

| Person | Story |
|---|---|
| Dana Whitaker | Starting a bakery in Kettle Butte: state, tax and city in one application, with a city health inspection pending |
| Luis Ortega | Ortega Saddle and Tack: delinquent with the state, two sales tax returns behind, city license expired. One filing clears all three. |
| June Albrecht | High Plains Welding in Two Forks: administratively dissolved. Reinstatement, missing withholding returns and a lapsed county registration. |
| Marcus Bell | Bell Prairie Seed in Halvorsen: Halvorsen is not on the exchange, so the portal says so instead of pretending |
| Grace Lindqvist | Lindqvist Bookbinding: has authorized Mercer Bookkeeping to file for it |
| Teresa Holm | Holm Prairie Books: has authorized Kestrel Assistant, an AI agent, for the annual report and city license, but not tax returns |

Third-party software:

```bash
python3 clients/mercer_bookkeeping.py          # what Mercer would file for its clients
python3 clients/mercer_bookkeeping.py --file   # file it
```

An AI agent, through MCP. Add the server to any MCP host (Claude Code, Claude Desktop and others):

```json
{"mcpServers": {"absaroka": {"command": "python3", "args": ["agents/absaroka_mcp.py"],
                             "env": {"ABX_API": "http://127.0.0.1:8000/api/v1"}}}}
```

It signs in as the demonstration agent Kestrel Assistant unless `ABX_CLIENT_ID` and `ABX_CLIENT_SECRET`
say otherwise. Ask it what Holm Prairie Books owes. Tools: `whoami`, `find_businesses`,
`get_business`, `resolve_address`, `list_requirements`, `prepare_filing`, `submit_filing`, `get_filing`
and `trace`. Standard library only.

## Repository

| Path | What |
|---|---|
| `abx/services/` | The institutions: `sos.py` (registry), `authority.py` (authority register), `dor.py`, `city.py`, `county.py` (adapter) with `county_legacy.py` (the old system) |
| `abx/rules/` | Each authority's fees, terms, questions and reviews, as data |
| `abx/gateway.py` | The public filing API and portal backend: one participant on the exchange |
| `abx/router.py` | Reference router: the X-Road REST routing subset, for development |
| `abx/catalog.json` | Members, subsystems, services and access rights. The router enforces it; `xroad/setup.py` registers it in X-Road. |
| `abx/seed.py` | Deterministic synthetic records |
| `portal/` | The portal: static HTML and JavaScript, no build step |
| `clients/` | Example third-party client (standard library only) |
| `agents/` | MCP server for AI agents (standard library only) |
| `xroad/` | X-Road compose file, configuration and setup script |
| `render.yaml` | Render blueprint for putting the single-service version online |
| `data/absaroka.json` | Pinned copy of the shared geography (`tools/absaroka_sync.py` updates it) |
| `docs/` | Architecture, filing API, X-Road investigation, reference systems, and the original PRD |

## One Stop Business Portal SDK

The standalone Python SDK and its Trafficlyte integration remain available alongside the exchange. See the [SDK documentation](docs/transaction-sdk.md) for installation, examples and tests. The business exchange currently uses its own filing and authority services; the SDK is not wired into those services.

## Documents

- [Architecture](docs/architecture.md): participants, messages, receipts and how authority is checked
- [Filing API](docs/filing-api.md): for third-party software
- [X-Road investigation](docs/xroad-investigation.md): what running on real X-Road took
- [Reference systems](docs/reference-systems.md): Washington's Business Licensing Service, Finland's YTJ and X-Road
- [Delegated Authority Exchange PRD](docs/delegated-authority-exchange.md): the longer-term direction

## License

The X-Road configuration in `xroad/` is adapted from the NIIS X-Road 7 workshop (MIT,
`xroad/LICENSE-x-road-7-workshop`).
