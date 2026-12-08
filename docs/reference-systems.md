# Reference systems

Three working systems shaped this proof of concept. This note says what each does and what Absaroka
borrows from it. Facts about real systems come from their official pages, linked below, as of late 2026.
Check them before relying on details such as partner counts.

## Washington State Business Licensing Service

**What it is.** The Washington Department of Revenue runs the [Business Licensing Service](https://dor.wa.gov/open-business/apply-business-license)
(BLS). One business license application registers a business with several state agencies and gives it
a nine-digit Unified Business Identifier (UBI). Through the same application, it can hold state
licenses and, in partner cities, city license endorsements. Renewals go through the same place.

**How it grew.** The program began as the Master License Service, with Richland as the first partner
city in 1997. It moved to the Department of Revenue in 2011 and was renamed BLS
([news release](https://dor.wa.gov/about/news-releases/2019/business-licensing-service-hits-milestone-100-partner-cities)).
A 2017 law (HB 2005) directed Revenue to bring every eligible city and town into the service. Revenue
reported finishing in December 2022
([news release](https://dor.wa.gov/about/news-releases/2022/wapato-final-local-licensing-partner-2022)),
with more than 200 local partners. Cities joined one at a time over about 25 years.

**What Absaroka takes from it.**

- **One application, many authorities, one identifier.** The ABI plays the UBI's role.
- **Local governments join one at a time.** Absaroka starts with one city and one county. The portal
  says plainly when a place is not on the exchange yet, as it must for a long time while partners join.
- **What Absaroka does differently.** In BLS, the state runs the licensing system for partner cities:
  cities configure their rules in Revenue's system. Absaroka tests the other model. Each local
  government keeps its own system (the county keeps a legacy one) and joins through an exchange. A
  standard set of transactions and a published capabilities document stand in for configuration inside
  a central system. Which model suits a given state is a policy choice. The point here is that the
  second one works.

## Finland: YTJ and the Business ID

**What it is.** The [Business Information System](https://prh.fi/en/kaupparekisteri/rekisterointipalvelut/ytj.html)
(YTJ, ytj.fi) is maintained jointly by the Finnish Patent and Registration Office (PRH) and the Finnish
Tax Administration. A business files one [start-up notification](https://ytj.fi/en/index/notifications/start-upnotifications.html).
It covers the Trade Register and the Tax Administration's registers together. The business gets a
[Business ID](https://www.ytj.fi/en/index/businessid.html) (Y-tunnus), immediately when it files online.
Later changes and terminations are filed the same way, once, to both authorities. The public can search
the registered information.

**What Absaroka takes from it.**

- **The identifier format.** An ABI has seven digits, a hyphen and a check digit, computed exactly like
  a Finnish Business ID (weights 7, 9, 10, 5, 8, 4, 2; modulus 11). It is a proven scheme for an
  identifier a person may read aloud or type.
- **Notifications, not one merged database.** Two authorities keep their own registers, fed by one
  notification. That is the shared record and standard transactions of the common application.
- **A public search** that shows each register's information, attributed to its source.

## X-Road

**What it is.** [X-Road](https://x-road.global/) is open-source data exchange software, first built for
Estonia and now developed by the Nordic Institute for Interoperability Solutions (NIIS). Finland's
Suomi.fi Data Exchange Layer and many other national exchanges run on it. Each organisation runs a
Security Server in front of its own systems. Security Servers authenticate each other with
certificates, sign and time-stamp every message, and keep a log under each organisation's control. A
Central Server distributes signed global configuration: who the members are, which Security Server
hosts which subsystem, and which certificate authorities and time-stamping services to trust. Data
stays with the organisation that owns it; X-Road moves requests, not databases.

**What Absaroka takes from it.**

- **The exchange itself.** The services run on real X-Road 7, using the NIIS workshop environment
  without forking it. See [xroad-investigation.md](xroad-investigation.md) for what that took.
- **Its addressing and REST protocol.** Every participant is `INSTANCE/CLASS/MEMBER/SUBSYSTEM`, called
  at `/r1/...` with an `X-Road-Client` header. The reference router implements the same subset for
  development, so the services do not know which exchange they are on.
- **Its separation of concerns.** X-Road authenticates the *system* sending a message. Who the message
  is *for*, and on whose authority, travels in Absaroka's own headers and is checked by the authority
  register ([architecture.md](architecture.md)).
