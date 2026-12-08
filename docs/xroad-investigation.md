# Investigation: running the exchange on X-Road

The scope asked whether the NIIS [X-Road 7 workshop environment](https://github.com/nordic-institute/x-road-7-workshop)
can carry the Absaroka Business Exchange without significant modification. Short answer:
**yes.** The services run unchanged on real X-Road Security Servers. The X-Road software is
not modified or forked; only the workshop's configuration and compose file are adapted.

## Result

Verified in this environment, on X-Road 7.8.3:

- `xroad/setup.py` takes a fresh stack to a configured instance with no clicks: four members, seven
  subsystems including `MANAGEMENT`, five REST services and the thirteen access rights from the catalog.
  It takes about ten minutes, most of it waiting for each Security Server to download new global
  configuration after a registration.
- The portal's flows run end to end through the Security Servers: registration (state, tax and city
  in one application), Luis's renewal across three authorities, and Mercer Bookkeeping filing under a
  grant. Calls cross both directions between `ss-state` and `ss-local`. A renewal is 22 exchange
  messages, each carrying an `X-Road-Id` and logged by the Security Servers at both ends.
- The automated scenario suite (`tests/`, 18 tests including ZIP+4 routing to the county and the AI agent lane over MCP) passes
  against the X-Road stack as well as the reference router; see the README for the command.
- The `listClients` metaservice from a real Security Server has the shape the reference router
  imitates, so discovery of local authorities works unchanged.
- No Absaroka service changed to move from the router to X-Road. Each message takes longer: about
  100–250 ms on X-Road against 4–20 ms on the router in this sandbox. Signing, time-stamping and mutual
  TLS account for the difference, and it matters only because one renewal makes about 20 messages.

## What runs

`xroad/compose.yaml` starts, from unmodified NIIS images:

| Container | Image | Role |
|---|---|---|
| `cs` | `niis/xroad-central-server:noble-7.8.3` | Central Server of instance `AB` |
| `ca` | `ghcr.io/nordic-institute/xrddev-testca` | Test CA with ACME, OCSP and time-stamping |
| `ss-state` | `niis/xroad-security-server-sidecar:7.8.3` | Security Server for the state agencies, owned by `AB:GOV:SOS`, also hosting `AB:GOV:DOR` and the management services |
| `ss-local` | same | Security Server for local government, owned by `AB:LOC:KETTLE-BUTTE`, also hosting `AB:LOC:KETTLE-BUTTE-COUNTY` |

It also starts the Absaroka participants (registry, authority register, revenue, city
licensing, the county adapter and the gateway), built from this repository's `Dockerfile`.
Each one talks only to its own organisation's Security Server.

```
gateway ─┐                                          ┌─ sos (REGISTRY)
sos ─────┤                                          ├─ authority (AUTHORITY)
authority┼─► ss-state ◄──── mTLS, signed ────► ss-local ─┼─ city  (LOC:KETTLE-BUTTE)
dor ─────┘         ▲         messages           ▲   └─ county (LOC:KETTLE-BUTTE-COUNTY)
                   └───── global configuration ─┴── cs ◄── ca (ACME, OCSP, TSA)
```

## Members, subsystems and services

These come from `abx/catalog.json`, the file the reference router also enforces, so both modes
describe the same exchange.

| Member | Subsystem | REST service | Backend |
|---|---|---|---|
| `GOV:SOS` Secretary of State | `REGISTRY` | `registry` | `http://sos:8101/x/registry` |
| | `AUTHORITY` | `grants` | `http://authority:8105/x/grants` |
| | `PORTAL` | none (client only) | |
| | `MANAGEMENT` | X-Road management services | `https://cs:4002/managementservice/manage/` |
| `GOV:DOR` Department of Revenue | `TAX` | `tax` | `http://dor:8102/x/tax` |
| `LOC:KETTLE-BUTTE` City of Kettle Butte | `LICENSING` | `licensing` | `http://city:8103/x/licensing` |
| `LOC:KETTLE-BUTTE-COUNTY` Kettle Butte County | `LICENSING` | `licensing` | `http://county:8104/x/licensing` |

The access rights are the ones listed in the catalog. Every provider grants its service to the
portal, and the registry and the authority register are granted to every agency that must
check them.

## Configuring it

The workshop's configuration guide is a sequence of steps in the user interface.
`xroad/setup.py` performs the same steps, in the same order, through the Central Server and
Security Server REST APIs (`/api/v1`). Every step it needs has an API:

- **Central Server:** initialisation, member classes, the certification service (multipart
  upload with the ACME directory URL), OCSP responder, time-stamping service, members, the
  `MANAGEMENT` subsystem, the management services provider (`PATCH
  /management-services-configuration`, then `POST .../register-provider`), configuration
  signing keys, and the anchor download.
- **Security Servers:** anchor upload, initialisation, time-stamping, ACME orders (`POST
  /tokens/0/keys-with-csrs` with `acme_order: true`), authentication certificate registration,
  clients and their registration, REST service descriptions (`type: REST`,
  `rest_service_code`), enabling them, connection type HTTP, and access rights.

API keys can only be created from inside each container (localhost), so the script creates
them with `docker exec` and the workshop's test credentials.

## What had to change, and why

Nothing in X-Road itself. These are the configuration-level changes:

1. **Instance and members.** The instance is `AB` and the members are Absaroka's, not the
   workshop's `TEST` / `Operator` / `Organisation 1`.
2. **EAB credentials per hosted member.** The workshop's `acme.yml` lists only the owner of
   each Security Server, so ACME can issue signing certificates only for that member. A
   Security Server that hosts a second organisation (here `GOV:DOR` on `ss-state` and the
   county on `ss-local`) needs an entry for that member too. The test CA accepts the same EAB
   key ids for any member, so the entries repeat the workshop's credentials.
3. **IPv4 fallback.** In container hosts without IPv6, nginx in the Central Server, the
   Security Servers and the test CA fails on `listen [::]`, and the test images' Java debug
   agents fail to bind `*`. `config/copy-config.sh` deletes the IPv6 listen lines and binds
   the agents to `0.0.0.0`, and only when `/proc/net/if_inet6` is missing. On an ordinary
   Docker host it does nothing. The test CA's container uses the script for this reason only.
4. **Example information system replaced.** The workshop's SOAP example adapter is not used.
   The Absaroka services are plain REST, published with the X-Road REST message protocol.

## What X-Road adds over the reference router

`abx/router.py` implements only the routing part of the protocol, so that tests and the demo
run without Docker: `/r1/...` paths, the `X-Road-Client` header, access rights, `listClients`,
`listMethods` and `allowedMethods`, `X-Road-Id`, and JSON faults. Its faults use the codes and types a
7.8.3 Security Server returns (HTTP 500 with types such as `server.serverproxy.access_denied`), so code
that handles an exchange fault behaves the same in both modes. Real X-Road adds the parts
that make the exchange trustworthy between organisations:

- Mutual TLS between Security Servers, using authentication certificates the Central Server
  has registered.
- A signature on every message by the sending member's signing key, plus a time stamp.
- A message log on each Security Server that the member itself controls, which is evidence of
  what was sent and received.
- Global configuration signed by the Central Server. Who is a member, which Security Server
  hosts which subsystem, and which CAs and TSAs are trusted are distributed to every
  Security Server.
- Registration workflows for members, subsystems and Security Servers through the management
  services.

None of these changed any Absaroka service. A service sees the same request from the router
and from a Security Server: the same path, the same `X-Road-Client` header and the same
Absaroka context headers (`X-Absaroka-Correlation`, `-Principal`, `-Actor`, `-Grant`,
`-Action`), which X-Road passes through unchanged.

## Limits of this environment

- The Central Server and test CA images are for testing only. Production needs a real CA,
  TSA and HSM-backed keys, and an operator process for approving registrations. Here,
  `local.ini` turns on automatic approval.
- ACME certificates from the test CA are valid for 30 days. The Security Servers renew them
  automatically while they run.
- Two Security Servers stand in for what would be one per organisation, or a hosted
  Security Server shared by small local governments. Sharing one is how this environment
  hosts the county.
- After the Docker host restarts, the Security Servers can come up before they have fresh global
  configuration. Their signers then skip the OCSP refresh and wait on a slower recovery schedule, and
  calls fail with "Security server has no authentication certificate" until it runs. To recover at
  once, restart the signer in each Security Server
  (`docker exec ss-state supervisorctl restart xroad-signer`, and the same for `ss-local`), then run
  `python3 setup.py` again; it only does what is missing.
- Federation with another instance (interstate) is out of scope.
