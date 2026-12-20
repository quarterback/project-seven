// Guided demo. A column beside the real portal that plays through it by itself and explains each design decision.
// It opens at the bare site address and is offered after any sign-in. The reader never has to click to move on:
// each step stays up long enough to read, then the guide does the next thing itself. Nothing here is mocked. Every
// step drives the same pages and the same filing API a visitor would use. Uses app.js's globals: state, api,
// signIn, saveDraft, route, app, h, raw, esc, qs, API.
//
// Writing rules for this file (digital.gov plain language guide, 18F Content Guide):
// - A heading is a question the reader would ask, or a full statement of what the page shows. No labels above
//   headings, no taglines under them.
// - Even, explanatory sentences under 25 words. No one-line reveals. Say what a thing is, not what it isn't.
// - Call people by name. Don't guess pronouns.
// - Nothing is boxed or ruled off. Space separates sections.
"use strict";

const GUIDE_KEY = "abx.guide";            // sessionStorage: where this visitor is in the guide
const GUIDE_LEFT = "abx.guide.left";      // sessionStorage: the visitor closed the guide in this session
const GUIDE_DONE = "abx.guide.done";      // localStorage: the visitor finished it, so it no longer opens by itself
const DANA = "P-100001", MARCUS = "P-100004", GRACE = "P-100005", TERESA = "P-100006";
const GUIDE_MINUTES = 13;                 // how long the guide takes to play; tests keep this in step with the text

// --- The decisions ------------------------------------------------------------------------
// One list feeds both the guide and the page at #/decisions. q is the reader's question. a answers it: what we
// decided first, then the alternative and what the decision costs.

const DECISIONS = {
  look: {
    q: "Why does the site look plain?",
    a: [`The screens copy the look of systems that states run today: forms, tables, status labels and staff screens.`,
      `The proposal is about how agency systems connect, and a new visual design would draw attention to the
      screens. The design also has to work with the systems agencies already have, so the demo shows it working
      with screens like theirs.`],
  },
  identity: {
    q: "Why doesn't the demo check who you are?",
    a: [`We assumed a state already has a sign-in service that proves identity, so the demo leaves it out. The demo
      deals with the question that follows sign-in: who may act for which business.`],
  },
  rules: {
    q: "Where do the local rules come from?",
    a: [`Each agency publishes its own fees, questions and reviews on the exchange. The portal asks the exchange which
      agency licenses businesses at an address, then reads that agency's rules.`,
      `The alternative was a central table of every local government's rules, kept up to date by the state. With
      this design, each city or county has to publish its rules in a standard format and keep them current.`],
  },
  record: {
    q: "Why not use one statewide form?",
    a: [`Agencies need different things. The portal collects once the facts that every agency needs: name, address,
      owners, activity and employees. A city's extra questions are asked once and go only to that city.`,
      `One statewide form would make every agency accept the same questions. This design asks agencies to agree
      only on the shared facts and a short list of standard requests. Forming a business and applying for a license
      are two of those requests.`],
  },
  order: {
    q: "Which agency acts first?",
    a: [`The Secretary of State acts first, because the other agencies need the identifier it issues. After that, the
      Department of Revenue and the city each handle their part without waiting for the other.`,
      `The alternative was a fixed sequence in which each agency waits for the one before it. Without that
      sequence, an application can be partly complete. The state may have registered the business while the city
      is still reviewing it, and the portal has to show that.`],
  },
  receipts: {
    q: "Who approves the application?",
    a: [`Each agency approves its own part and replies with a receipt in a common format. The portal shows the
      receipts together and approves nothing itself. The status beside the business name only says whether every
      agency has finished.`,
      `The alternative was one approval from the portal. That would hide the fact that several agencies each made
      a decision, so owners see a status for each agency.`],
  },
  exchange: {
    q: "How do agencies share information?",
    a: [`Each agency offers a few services on a shared exchange, and other agencies send requests to those services.
      No agency reads another agency's database. The design uses X-Road, the open-source exchange that Estonia and
      Finland run.`,
      `The alternatives were one central database or a custom connection between every pair of agencies. With an
      exchange, each agency has to run its own connection and agree on message formats.`],
  },
  consoles: {
    q: "Do agency staff have to change systems?",
    a: [`City staff keep using the city's own system and record the decision there. The portal asks the city for the
      result and cannot make or change the decision.`,
      `The alternative was one case system shared by every agency. Keeping separate systems means each agency's
      review takes as long as it does today.`],
  },
  nocopy: {
    q: "Where does the portal keep business records?",
    a: [`The portal keeps no copy of agency records. It builds a business's page from each agency's answer when someone
      opens it. If an agency doesn't answer, the page says so.`,
      `The alternative was a master record copied from the agencies each night, which could be out of date. With
      this design, the page is only as fast and as available as the agencies behind it.`],
  },
  status: {
    q: "Why isn't there one overall status?",
    a: [`Each agency applies its own law. A business can be in good standing with the state, behind with the
      Department of Revenue and unlicensed in its city at the same time. The portal shows each agency's answer
      next to the others.`,
      `A single status for the whole business would be a judgment that no agency made. The portal therefore gives
      no single answer about whether a business is in order.`],
  },
  grants: {
    q: "How does a bookkeeper get permission to file?",
    a: [`The owner gives permission by choosing which filings a bookkeeper or software may make and until what date.
      The owner can end the permission at any time. The software then files through the same public connection
      that this portal uses.`,
      `Without this, owners share passwords with bookkeepers, or software copies information from screens. The
      design adds a register of permissions for the state to run and one more task for owners.`],
  },
  agents: {
    q: "What can an AI assistant do?",
    a: [`An AI assistant can do what the owner allows. It signs in the way filing software does and has the same
      limits. It can prepare a filing without sending it, and it sends only what the owner has approved. When an
      agency refuses a request, the assistant receives the reason and can explain it to the owner.`,
      `The alternatives were a separate channel for AI or no access for AI. In this design, the owner approves a
      filing inside the assistant's own app, and the state doesn't control that app.`],
  },
  verify: {
    q: "Who checks that a filer has permission?",
    a: [`Every agency checks for itself. Before an agency acts, it asks the permission register whether this person
      or software may do this for this business. The register records each check. If an owner ends a permission
      partway through a filing, the remaining parts stop.`,
      `The alternative was for the portal to check once and for agencies to rely on that check. Separate checks
      mean more messages for each filing, and the register has to be available whenever an agency acts.`],
  },
  adapter: {
    q: "Does an agency need a new system to join?",
    a: [`An agency can join with the system it has. The county keeps its existing database, and a small adapter
      translates between the county's record format and the standard messages.`,
      `The alternative was to require every agency to modernize before joining. With an adapter, the old system's
      limits remain. The county's file has no field for a ZIP+4 or a tracking number. The adapter drops the last
      four digits of the ZIP code and puts a shortened tracking number in a remarks field.`],
  },
  gradual: {
    q: "What happens where a city hasn't joined?",
    a: [`State registration and tax accounts work for every business. The portal includes a local license only where
      the local government has joined. Elsewhere, the portal says the city isn't connected and tells the owner to
      contact the city.`,
      `A new county joins by registering its service and publishing its rules, with no change to the portal. The
      alternative was to wait until every local government was ready. Joining one at a time means coverage will be
      uneven for a long time.`],
  },
};

// --- What the guide does on the visitor's behalf --------------------------------------------

function guideState() { try { return JSON.parse(sessionStorage.getItem(GUIDE_KEY) || "null"); } catch { return null; } }
function guideSave(t) { if (t) sessionStorage.setItem(GUIDE_KEY, JSON.stringify(t)); else sessionStorage.removeItem(GUIDE_KEY); }
function guideFlag(store, key, value) {         // storage can be switched off in a browser; the guide still works without it
  try { if (value === undefined) return store.getItem(key); store.setItem(key, value); } catch { return null; }
}

function signedInAs(personId) { return !!state.me && state.me.actor === `person:${personId}`; }
async function actAs(personId) { if (!signedInAs(personId)) await signIn(personId); }

async function abiOf(t, personId) {
  if (!t.people) {
    const d = await api("/demo/personas");
    t.people = Object.fromEntries(d.personas.map(p => [p.person_id, p.abi]));
  }
  return t.people[personId];
}

// A business name nobody has used yet, so the guide works for every visitor. Everyone shares one registry, and the
// Secretary of State turns down a name that is already on record.
const BAKERY_FIRST = ["Prairie", "Granary", "Juniper", "Cottonwood", "Bluestem", "Meadowlark", "Windbreak", "Sagebrush", "Coulee", "Redwing", "Tallgrass", "Wheatfield"];
const BAKERY_SECOND = ["Lantern", "Row", "Hearth", "Oven", "Crumb", "Loaf", "Rise", "Table"];

async function nameTaken(name) {
  const r = await api("/businesses" + qs({ q: name, limit: 100 }));
  return r.results.some(b => b.name.toLowerCase() === name.toLowerCase());
}

async function freeBakeryName() {
  const known = new Set((await api("/businesses" + qs({ q: "Bakery LLC", limit: 100 }))).results.map(b => b.name.toLowerCase()));
  for (let i = 0; i < BAKERY_FIRST.length * BAKERY_SECOND.length; i++) {      // Prairie Lantern, Granary Row, Juniper Hearth, …
    const name = `${BAKERY_FIRST[i % BAKERY_FIRST.length]} ${BAKERY_SECOND[(i + Math.floor(i / BAKERY_FIRST.length)) % BAKERY_SECOND.length]} Bakery LLC`;
    if (!known.has(name.toLowerCase()) && !(await nameTaken(name))) return name;
  }
  return numberedBakeryName();
}
function numberedBakeryName() {
  return `${BAKERY_FIRST[Math.floor(Math.random() * BAKERY_FIRST.length)]} ${BAKERY_SECOND[Math.floor(Math.random() * BAKERY_SECOND.length)]} ${Math.floor(Math.random() * 9000 + 1000)} Bakery LLC`;
}

async function guideDraft(t, step) {
  if (!t.bakery) t.bakery = await freeBakeryName();
  const place = (await api("/places" + qs({ q: "Kettle Butte", limit: 1 }))).results[0];
  const acts = (await api("/activities")).activities;
  const requirements = await api("/requirements/new" + qs({ place_id: place.place_id, entity_type: "llc", activity: "food_service" }));
  const who = { name: "Dana Whitaker", line1: "215 Granary Street", place_id: place.place_id, zip: "57801" };
  state.draft = {
    step, place, entity_type: "llc", activity: "food_service", requirements,
    business: {
      legal_name: t.bakery, entity_type: "llc",
      principal_address: { line1: who.line1, place_id: place.place_id, zip: who.zip },
      registered_agent: { ...who }, governors: [{ name: who.name, role: "member", person_id: DANA }],
      activity: { code: "food_service", description: acts.food_service || "Food service" },
      contact: { email: "dana@example.com" }, employees: 3, sells_taxable: true,
    },
    local_fields: { employees_in_city: 3, customers_visit: true, square_feet: 1400 },
  };
  saveDraft();
}

async function guideSend(t) {
  if (t.app_id) return;
  if (!state.draft || state.draft.step !== 4) await guideDraft(t, 4);
  const d = state.draft;
  let res = await api("/applications", { body: { business: d.business, local_fields: d.local_fields, submit: true } });
  // Another visitor can take the name between the check and the send. Then the state turns the bakery down, as it
  // would for anyone. Send the same application again under a new name; approved parts are not sent twice.
  for (let tries = 0; !res.abi && tries < 3; tries++) {
    t.bakery = numberedBakeryName();
    res = await api(`/applications/${res.application_id}/resubmit`, { body: { business: { legal_name: t.bakery } } });
  }
  if (!res.abi) throw new Error("The Secretary of State didn't register the bakery this time.");
  Object.assign(t, { app_id: res.application_id, abi: res.abi, txn: res.correlation, decided: false, counts: null });
  state.draft = null; saveDraft();
}

// Later steps need the bakery's application. This makes every step reachable on its own: from the list of steps,
// after a reload, or after the hosted demo restarted with fresh data and forgot the application.
async function ensureSent(t) {
  await actAs(DANA);
  if (t.app_id) {
    try { await api(`/applications/${t.app_id}`); return; } catch (e) {
      if (e.status !== 404 && e.status !== 403) throw e;
      Object.assign(t, { app_id: null, abi: null, txn: null, bakery: null, decided: false, counts: null });
    }
  }
  await guideDraft(t, 4);
  await guideSend(t);
}

async function bakeryReview(t) {
  const d = await api("/demo/agencies/city");
  return (d.pending_reviews || []).find(r => r.abi === t.abi);
}

async function agentTriesTaxReturn(abi) {
  const tok = await api("/token", { body: { client_id: "kestrel-assistant", client_secret: "demo-kestrel-secret" } });
  const r = await fetch(API + `/businesses/${abi}/requirements`, { headers: { Authorization: `Bearer ${tok.access_token}` } });
  const reqs = await r.json();
  const tax = (reqs.requirements || []).find(i => i.id.startsWith("dor.returns."));
  const res = await fetch(API + `/businesses/${abi}/filings`, {
    method: "POST", headers: { Authorization: `Bearer ${tok.access_token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ items: [tax ? tax.id : "dor.returns.none"], answers: {}, registered_agent_confirmed: true, updates: {} }),
  });
  const out = await res.json().catch(() => ({}));
  const txn = (out.detail && out.detail.correlation) || out.correlation;
  if (!txn) throw new Error("The assistant's attempt didn't return a tracking number.");
  return txn;
}

function abiFor(t, personId) { return (t.people || {})[personId] || ""; }      // empty until the step has looked it up

function rowWith(selector, text) {
  return () => [...document.querySelectorAll(selector)].find(el => el.textContent.includes(text));
}

// --- The steps ------------------------------------------------------------------------------
// title: a statement of what the page shows, or the reader's question.    hash: the portal page for this step.
// enter: prepares the page (signs in, fills a form).    target: the part or parts of the page to outline.
// see: what's on screen.    show: opens something on the page so the reader doesn't have to.
// act: what the guide does when the step's time is up; returning "stay" shows the same step again with the result.
// passed: true when the visitor did the step's action on the page instead.    why: key into DECISIONS.

const GUIDE = [
  {
    title: "What is this site?", why: "look",
    hash: () => "#/",
    target: () => null,
    see: () => h`<p>This site is a working model of a state business portal. It tests whether a business owner can deal
      with the state, the tax department and a city or county in one place. Each agency keeps its own system,
      records and decisions.</p>
      <p>Absaroka is a made-up state with invented businesses and people. The software works as it would in a real
      state. Each agency is a separate service with its own database, and the pages show real requests passing
      between them.</p>
      <p>This guide plays by itself and takes about ${GUIDE_MINUTES} minutes. It signs in, fills in the forms and moves through
      the portal for you. On each page, it explains what we decided and why.</p>`,
  },
  {
    title: "The guide signs in as a business owner", why: "identity",
    enter: async t => { t.was_dana = signedInAs(DANA); },
    hash: () => "#/sign-in",
    target: rowWith(".persona", "Dana Whitaker"),
    see: () => h`<p>The demo has six business owners, each in a different situation. The guide follows three of them.</p>
      <p>The first is Dana Whitaker, who is opening a bakery in the City of Kettle Butte. The guide signs in as Dana
      next.</p>`,
    act: async () => actAs(DANA),
    // The visitor pressed the page's own Sign in as Dana button.
    passed: async t => !t.was_dana && signedInAs(DANA) && location.hash !== "#/sign-in",
  },
  {
    title: "The portal asks each agency what a bakery needs", why: "rules",
    enter: async t => { await actAs(DANA); await guideDraft(t, 2); },
    hash: () => "#/start",
    target: () => document.querySelector(".parts"),
    see: () => h`<p>Dana has told the portal where the bakery will be and what it does. The portal asked each agency
      what it requires, and three agencies answered:</p>
      <ul><li>the Secretary of State registers the company</li>
      <li>the Department of Revenue opens its tax accounts</li>
      <li>the City of Kettle Butte issues its business license</li></ul>
      <p>The city also requires a health inspection, because the bakery serves food.</p>`,
  },
  {
    title: "Dana fills in 1 form for 3 agencies", why: "record",
    enter: async t => { await actAs(DANA); await guideDraft(t, 3); },
    hash: () => "#/start",
    target: () => document.querySelectorAll("#f > .card")[3] || document.querySelector("#f"),
    see: t => h`<p>Dana enters the business details once. The guide has filled them in, using the name
      <strong>${t.bakery}</strong>.</p>
      <p>The outlined section holds the City of Kettle Butte's own questions. The city wrote them, and only the city
      receives the answers.</p>`,
  },
  {
    title: "The portal sends each agency its part", why: "order",
    enter: async t => { await actAs(DANA); if (!t.app_id) await guideDraft(t, 4); },
    hash: t => t.app_id ? `#/application/${t.app_id}` : "#/start",
    target: () => document.querySelector("#send") || document.querySelector(".parts"),
    see: t => t.app_id
      ? h`<p>The guide has already sent this application. The next step shows the replies.</p>`
      : h`<p>This page lists what Dana entered and which agency receives each part.</p>
      <p>The guide sends the application next. The portal then sends one request to each agency over the
      exchange.</p>`,
    act: guideSend,
    // The visitor pressed the page's own Send button: carry on with the application that made.
    passed: async t => {
      const m = location.hash.match(/^#\/application\/([\w-]+)$/);
      if (!m || t.app_id) return false;
      const a = await api(`/applications/${m[1]}`);
      if (a.kind === "registration" && !a.abi) t.bakery = null;      // turned down, most likely the name: pick another next time
      if (a.kind !== "registration" || !a.abi) return false;
      Object.assign(t, { app_id: a.application_id, abi: a.abi, txn: a.correlation, bakery: a.business.legal_name, decided: false, counts: null });
      return true;
    },
  },
  {
    title: "Each agency sends its own reply", why: "receipts",
    enter: async t => {
      await ensureSent(t);
      if (!t.counts) {
        const x = await api(`/transactions/${encodeURIComponent(t.txn)}`);
        t.counts = { sent: x.events.filter(e => e.kind === "sent").length,
          checks: x.events.filter(e => e.kind === "received" && e.path && e.path.endsWith("/verify")).length };
      }
    },
    hash: t => `#/application/${t.app_id}`,
    target: () => document.querySelector(".parts"),
    see: t => h`<ul><li>The Secretary of State registered the bakery and gave it an Absaroka Business Identifier (ABI).
      Every agency uses that number for the business.</li>
      <li>The Department of Revenue opened a sales tax account and an employer withholding account.</li>
      <li>The City of Kettle Butte received the license application and will decide after the health inspection.</li></ul>
      ${t.counts ? raw(h`<p>The application took ${t.counts.sent} messages between systems. In ${t.counts.checks} of them, an
      agency checked that Dana may act for this business.</p>`) : ""}`,
  },
  {
    title: "The exchange records every message", why: "exchange",
    enter: async t => {
      await ensureSent(t);
      if (!t.exchange) t.exchange = (await api("/exchange")).mode;
    },
    hash: t => `#/exchange?txn=${t.txn}`,
    target: () => {
      const rows = [...document.querySelectorAll("#trace tr")].filter(r => r.dataset.path && r.dataset.path.endsWith("/verify"));
      return rows.length ? rows : document.querySelector("#trace .card");
    },
    show: () => { const d = document.querySelector("#trace tr.guide-target details"); if (d) d.open = true; },
    see: t => h`<p>This page lists the messages that the application sent. One tracking number connects them.</p>
      <p>The outlined rows end in <strong>/verify</strong>. In each one, an agency asked the state's permission
      register whether Dana may act for this business. The guide has opened the first reply, which shows what the
      register answered.</p>
      <p>${t.exchange === "x-road"
        ? "This copy of the demo runs on X-Road Security Servers."
        : "This hosted copy uses a small substitute for X-Road that routes messages in the same way. The same services also run on X-Road itself."}</p>`,
  },
  {
    title: "The city decides on the health inspection", why: "consoles",
    enter: async t => { await ensureSent(t); t.decided = !(await bakeryReview(t)); },
    hash: () => "#/agencies?a=city",
    target: t => rowWith("#agency tr", t.bakery)() || [...document.querySelectorAll("#agency .card")][1],
    see: t => t.decided
      ? h`<p>The city has recorded its decision in its own system, and ${t.bakery} has left the review list.</p>
        <p>The city sent nothing to the portal. The next page asks the city for the result.</p>`
      : h`<p>This screen belongs to the City of Kettle Butte and runs on the city's system. City staff would reach it
        on the city's network.</p>
        <p>${t.bakery} is waiting for its health inspection. The guide approves it next, as a city employee
        would.</p>`,
    act: async t => {
      if (t.decided) return;
      const r = await bakeryReview(t);
      if (r) await api(`/demo/agencies/city/reviews/${r.review_id}/approve`, { body: {} });
      t.decided = true;
      return "stay";
    },
    passed: async t => {                     // the visitor pressed Approve or Deny on the city's screen
      if (t.decided || location.hash !== "#/agencies?a=city" || await bakeryReview(t)) return false;
      t.decided = true;
      return "stay";
    },
  },
  {
    title: "The business page shows every agency's answer", why: "nocopy",
    enter: async t => ensureSent(t),
    hash: t => `#/business/${t.abi}`,
    target: () => document.querySelector(".grid.two"),
    show: () => { const d = document.querySelector("main details.card"); if (d) d.open = true; },
    see: () => h`<p>The guide is signed in as Dana again. This page shows the state registration, the tax accounts and
      the city license together. The city license now shows the city's decision.</p>
      <p>The guide has opened a list at the end of the page. It names the agency that supplied each part.</p>`,
  },
  {
    title: "Grace owes 3 filings to 3 agencies", why: "status",
    enter: async t => { await actAs(GRACE); await abiOf(t, GRACE); },
    hash: t => `#/due/${abiFor(t, GRACE)}`,
    target: () => document.querySelector(".grid.three") || document.querySelector("main h1"),
    see: () => h`<p>The guide is now signed in as Grace Lindqvist, who runs a bookbinding shop. Grace owes a state annual
      report, an overdue sales tax return and a city license renewal. Grace can file all three on this page at
      once.</p>
      <p>The outlined row shows where the shop stands with each agency. The guide leaves the filings unsent, so the
      next visitor sees the same page.</p>`,
  },
  {
    title: "Grace lets a bookkeeper file", why: "grants",
    enter: async t => { await actAs(GRACE); await abiOf(t, GRACE); },
    hash: t => `#/access/${abiFor(t, GRACE)}`,
    target: () => document.querySelector("main table"),
    see: () => h`<p>Grace has allowed Mercer Bookkeeping to file for the shop. Grace chose which filings Mercer can make
      and for how long, and can end the permission on this page.</p>
      <p>Mercer's software doesn't use these screens. It files through the same public connection that this portal
      uses.</p>`,
  },
  {
    title: "An AI assistant tries a filing it may not make", why: "agents",
    enter: async t => {
      await actAs(TERESA);
      if (!t.agent_txn) t.agent_txn = await agentTriesTaxReturn(await abiOf(t, TERESA));
    },
    hash: t => `#/exchange?txn=${t.agent_txn}`,
    target: () => [...document.querySelectorAll("#trace tr")].find(r => r.querySelector(".badge.bad")) || document.querySelector("#trace .card"),
    see: () => h`<p>The guide is now signed in as Teresa Holm. Teresa lets Kestrel Assistant, an artificial intelligence
      (AI) assistant, file the annual report and renew the city license. Teresa's permission doesn't cover tax
      returns.</p>
      <p>The guide has just had the assistant try to file a tax return for Teresa. The outlined row shows the
      result. The permission register refused, and the Department of Revenue didn't accept the return.</p>`,
  },
  {
    title: "The permission register records every check", why: "verify",
    hash: () => "#/agencies?a=authority",
    target: () => [...document.querySelectorAll("#agency .card")].find(c => c.textContent.includes("Recent permission checks")),
    see: () => h`<p>The Secretary of State runs this register. Agencies ask it whether a person or software may take an
      action for a business.</p>
      <p>The outlined list shows each question and its answer. It includes the checks from the bakery application
      and the assistant's refused tax return.</p>`,
  },
  {
    title: "The county joined with its old system", why: "adapter",
    hash: () => "#/agencies?a=county",
    target: () => [...document.querySelectorAll("#agency .card")].find(c => c.textContent.includes("Legacy records")),
    see: () => h`<p>This screen belongs to Kettle Butte County. The outlined table shows the county's records as its old
      system stores them, with short codes in capital letters and dates written as eight digits.</p>
      <p>The county is on the exchange. Owners in the county apply and renew through the portal in the same way as
      owners in the city.</p>`,
  },
  {
    title: "Halvorsen hasn't joined, and the portal says so", why: "gradual",
    enter: async t => { await abiOf(t, MARCUS); },
    hash: t => `#/business/${abiFor(t, MARCUS)}`,
    target: () => [...document.querySelectorAll("main .notice")].pop() || document.querySelector(".grid.two"),
    see: () => h`<p>Bell Prairie Seed is in Halvorsen, a city that isn't on the exchange. The page shows the state
      registration and tax accounts as usual.</p>
      <p>For the local license, the outlined note says that Halvorsen isn't connected and that the owner deals with
      the city directly.</p>`,
  },
  {
    title: "One page lists every decision",
    hash: () => "#/decisions",
    target: () => null,
    see: () => h`<p>The guide has shown an application, a city's decision, renewals and two kinds of filing software. It
      has also shown a county's old system and a city outside the exchange.</p>
      <p>This page lists the decision behind each one, with the alternative and the cost. It also says which parts
      of the demo are stand-ins and what the demo leaves out. The bar at the top of every page links to it.</p>`,
  },
  {
    title: "What can you try next?",
    hash: () => "#/",
    target: () => null,
    see: () => h`<p>The guide ends here, and the portal stays open for you to use. You could:</p>
      <ul><li><a href="#/sign-in">sign in</a> as Luis Ortega, whose business is behind with three agencies</li>
      <li>sign in as June Albrecht, whose business the state dissolved</li>
      <li><a href="#/demonstrations">try reinstating a business, examining a filing or adding a county</a></li>
      <li>read the <a href="/docs">reference for software developers</a> or
      <a href="https://github.com/quarterback/project-seven">the code on GitHub</a></li></ul>
      <p>Everyone who opens this site shares the same data. The data starts fresh when the server restarts.</p>`,
  },
];

// --- The panel ------------------------------------------------------------------------------

let guideBusy = false;
let guideOffer = null;       // a person who just signed in outside the guide, to offer it to
const guideClock = { key: null, left: 0, total: 0, held: false };   // the step being timed, its seconds left and in all, and whether the reader has scrolled

function guidePanel() {
  let el = document.getElementById("guide");
  if (!el) {
    el = document.createElement("aside");
    el.id = "guide"; el.setAttribute("aria-label", "Guided demo");
    document.body.appendChild(el);
  }
  return el;
}
function guideClear() {
  document.querySelectorAll(".guide-target").forEach(e => e.classList.remove("guide-target"));
}
function guideWide() { return window.matchMedia("(min-width: 1100px)").matches; }
// How much of the window's height the page has to itself: all of it beside the guide, the part above it on a phone.
function guideRoom() {
  const el = document.querySelector(".guide");
  return guideWide() || !el ? window.innerHeight : el.getBoundingClientRect().top;
}
function guideHere(t) {
  const want = GUIDE[t.i].hash(t);
  return location.hash === want || (want === "#/" && !location.hash);
}

function whyBlock(key) {
  const d = DECISIONS[key];
  return d ? h`<h3>${d.q}</h3>${d.a.map(p => h`<p>${p}</p>`)}` : "";
}

// Long enough to read the step and look at the page: a little over three words a second, which is slower than most
// adults read, plus time to find the outline.
function guideSeconds() {
  const text = (document.getElementById("guide-read") || {}).textContent || "";
  return Math.max(15, Math.round(text.trim().split(/\s+/).length / 3.5) + 6);
}

function clockLine(t) {
  const n = `Step ${t.i + 1} of ${GUIDE.length}.`;
  if (guideBusy) return `${n} Working…`;
  if (!guideHere(t)) return `${n} The guide waits while you use the portal.`;
  if (t.i === GUIDE.length - 1) return `${n} The guide ends here.`;
  if (!t.playing) return `${n} The guide is paused.`;
  const s = Math.max(1, Math.ceil(guideClock.left));
  return `${n} The next step starts in ${s} second${s === 1 ? "" : "s"}.`;
}

function guideRender(note) {
  const t = guideState();
  document.body.classList.toggle("guiding", !!t && !t.hidden);
  const held = document.activeElement && document.activeElement.closest && document.activeElement.closest("#guide")
    ? document.activeElement.dataset.g : null;          // the panel is redrawn, so put keyboard focus back where it was
  if (!t) {
    const el = document.getElementById("guide");
    if (!guideOffer) { if (el) el.remove(); return; }
    guidePanel().className = "guide-offer";
    guidePanel().innerHTML = h`
      <h2>Do you want the guided demo?</h2>
      <p>You're signed in as ${guideOffer}. The guide follows three business owners through this portal and explains
        what we decided and why. It plays by itself and takes about ${GUIDE_MINUTES} minutes.</p>
      <p class="guide-buttons"><button data-g="start">Start the guided demo</button>
        <button class="secondary" data-g="later">Not now</button></p>`;
    return guideWire(held);
  }
  const s = GUIDE[t.i], last = t.i === GUIDE.length - 1;
  if (t.hidden) {
    guidePanel().className = "guide-tab";
    guidePanel().innerHTML = h`<button data-g="show">Show the guided demo (step ${t.i + 1} of ${GUIDE.length})</button>`;
    return guideWire(held);
  }
  const here = guideHere(t);
  guidePanel().className = "guide";
  guidePanel().innerHTML = h`
    <div class="guide-text">
      <div id="guide-read" aria-live="polite">
        <h2>${s.title}</h2>
        ${s.see(t)}
        ${whyBlock(s.why)}
      </div>
      ${note ? raw(h`<p class="error" role="alert">${note}</p>`) : ""}
      <details class="guide-contents"><summary>See all ${GUIDE.length} steps</summary>
        <ol>${GUIDE.map((x, i) => raw(h`<li><button class="link" data-g="step" data-i="${i}" ${i === t.i ? raw(`aria-current="step"`) : ""}>${x.title}</button></li>`))}</ol>
      </details>
    </div>
    <div class="guide-controls">
      <p id="guide-clock">${note ? `Step ${t.i + 1} of ${GUIDE.length}. The guide has stopped.` : clockLine(t)}</p>
      <p class="guide-buttons">
        ${guideBusy ? raw(`<button disabled>Working…</button>`)
          : note ? raw(`<button data-g="resume">Try again</button>`)
          : !here ? raw(h`<button data-g="resume">Go back to step ${t.i + 1}</button>`)
          : last ? raw(`<button data-g="finish">Close the guide</button>`)
          : t.playing ? raw(`<button data-g="pause">Pause</button>`) : raw(`<button data-g="play">Play</button>`)}
        ${t.i > 0 ? raw(`<button class="secondary" data-g="back" ${guideBusy ? "disabled" : ""}>Back</button>`) : ""}
        ${!last && here && !note ? raw(`<button class="secondary" data-g="next" ${guideBusy ? "disabled" : ""}>Next</button>`) : ""}
      </p>
      <p class="guide-links"><button class="link" data-g="hide">Hide the guide</button>
        ${last ? "" : raw(`<button class="link" data-g="leave">Close the guide</button>`)}</p>
    </div>`;
  guideWire(held);
}

function guideWire(held) {
  const panel = guidePanel();
  panel.querySelectorAll("[data-g]").forEach(b => b.onclick = () => guideAction(b.dataset.g, b.dataset.i));
  if (!held) return;
  const again = panel.querySelector(`[data-g="${held}"]:not([disabled])`) || panel.querySelector(".guide-buttons button:not([disabled])") || panel.querySelector("button");
  if (again) again.focus({ preventScroll: true });
}

async function guideGo(i, retried) {
  const t = guideState() || { playing: true };
  t.i = Math.max(0, Math.min(GUIDE.length - 1, i));
  t.hidden = false;
  guideOffer = null;
  guideSave(t);
  guideBusy = true; guideRender();
  try {
    const s = GUIDE[t.i];
    if (s.enter) await s.enter(t);
    guideSave(t);
    const target = s.hash(t);
    guideBusy = false;
    if (location.hash === target) await route(); else location.hash = target;
    guideRender();
  } catch (e) {
    guideBusy = false;
    guideSave(t);
    if (e.status === 401 && !retried) {             // the sign-in ran out: sign in again and repeat the step
      state.token = null; state.me = null;
      return guideGo(i, true);
    }
    guideRender(e.message || "That didn't work.");
  }
}

// Does the step's own action, then moves on. The clock calls this when a step's time is up; so does Next.
async function guideAdvance() {
  const t = guideState();
  if (!t || guideBusy || t.i >= GUIDE.length - 1) return;
  const s = GUIDE[t.i];
  let stay = false;
  if (s.act) {
    guideBusy = true; guideRender();
    try { stay = (await s.act(t)) === "stay"; guideSave(t); } catch (e) { guideBusy = false; return guideRender(e.message || "That didn't work."); }
    guideBusy = false;
  }
  return guideGo(stay ? t.i : t.i + 1);
}

async function guideAction(what, i) {
  if (guideBusy) return;
  const t = guideState();
  if (what === "start") return guideStart();
  if (what === "later") { guideOffer = null; guideFlag(sessionStorage, GUIDE_LEFT, "1"); return guideRender(); }
  if (!t) return;
  if (what === "leave" || what === "finish") {
    guideFlag(sessionStorage, GUIDE_LEFT, "1");
    if (what === "finish") guideFlag(localStorage, GUIDE_DONE, "1");
    guideSave(null); guideClear(); return guideRender();
  }
  if (what === "pause" || what === "play") { t.playing = what === "play"; t.away = false; guideSave(t); return guideRender(); }
  if (what === "hide") { t.hidden = true; guideSave(t); guideClear(); return guideRender(); }
  if (what === "show") { t.hidden = false; guideSave(t); guideRender(); return guideRendered(); }
  if (what === "step") return guideGo(parseInt(i, 10));
  if (what === "back") return guideGo(t.i - 1);
  if (what === "resume") { if (t.away) { t.playing = true; t.away = false; guideSave(t); } return guideGo(t.i); }
  if (what === "next") return guideAdvance();
}

function guideOpen() {                     // #/guide: carry on where the visitor was, or start
  const t = guideState();
  return t ? guideGo(t.i) : guideStart();
}

function guideStart() {
  state.draft = null; saveDraft();
  guideOffer = null;
  guideSave({ i: 0, playing: true });
  return guideGo(0);
}

// Called by app.js after every page renders.
async function guideRendered() {
  guideClear();
  const t = guideState();
  if (!t || guideBusy) return guideRender();
  const s = GUIDE[t.i];
  if (s.passed) {
    let did = false;
    try { did = await s.passed(t); } catch { did = false; }
    if (did) {
      if (t.away) { t.playing = true; t.away = false; }     // the visitor did the step on the page: carry on playing
      guideSave(t);
      return guideGo(did === "stay" ? t.i : t.i + 1);
    }
  }
  guideRender();
  if (t.hidden || !guideHere(t)) return;
  const key = `${t.i}:${!!t.decided}:${location.hash}`;
  if (guideClock.key !== key) {
    Object.assign(guideClock, { key, left: guideSeconds(), held: false });
    guideClock.total = guideClock.left;
    const text = document.querySelector(".guide-text");
    if (text) text.scrollTop = 0;
    guideTick(0);
  }
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  for (let tries = 0; tries < 40; tries++) {          // some pages fill in a second part after loading
    const found = s.target(t);
    const els = Array.isArray(found) ? found : found ? [found] : [];
    if (els.length) {
      els.forEach(el => el.classList.add("guide-target"));
      if (s.show) s.show(t);
      const r = els[0].getBoundingClientRect(), room = guideRoom();
      if (r.top < 0 || r.bottom > room) els[0].scrollIntoView({ block: r.height < room - 40 ? "center" : "start", behavior: calm ? "auto" : "smooth" });
      return;
    }
    if (found === null && tries > 0) return;
    await new Promise(r => setTimeout(r, 150));
    const now = guideState();
    if (!now || now.i !== t.i || !guideHere(now)) return;
  }
}

// --- Playing by itself ----------------------------------------------------------------------
// The clock runs only while the reader could be reading: the guide is open, on its own page, not working, and the
// browser tab is in view. When a step's time is up, the guide does that step's action and moves on.

function guideTick(seconds) {
  const t = guideState();
  if (!t || t.hidden || guideBusy || document.hidden || !guideHere(t)) return;
  const line = document.getElementById("guide-clock");
  if (t.playing && t.i < GUIDE.length - 1 && guideClock.key) {
    guideClock.left -= seconds;
    if (guideClock.left <= 0) { guideClock.key = null; return guideAdvance(); }
  }
  if (line && !line.textContent.includes("stopped")) line.textContent = clockLine(t);
  // On a short screen the text is longer than the column. Bring the rest into view as the time passes, so the
  // reader doesn't have to scroll. A reader who has scrolled the text is left alone.
  const text = document.querySelector(".guide-text");
  const more = text ? text.scrollHeight - text.clientHeight : 0;
  if (more > 8 && !guideClock.held && guideClock.total && t.playing) {
    const done = 1 - guideClock.left / guideClock.total;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    text.scrollTo({ top: more * Math.min(1, Math.max(0, (done - 0.3) / 0.4)), behavior: calm ? "auto" : "smooth" });
  }
}
setInterval(() => guideTick(1), 1000);

// A reader who scrolls is still reading, so give the step more time. A reader who clicks something in the portal
// has started exploring, so wait for them.
function guideLinger(e) {
  if (guideClock.key && guideClock.left < 20) guideClock.left = 20;
  if (e && e.target && e.target.closest && e.target.closest(".guide-text")) guideClock.held = true;
}
window.addEventListener("wheel", guideLinger, { passive: true });
window.addEventListener("touchmove", guideLinger, { passive: true });
window.addEventListener("keydown", e => { if (["ArrowDown", "ArrowUp", "PageDown", "PageUp", " "].includes(e.key)) guideLinger(); });
document.addEventListener("click", e => {
  const t = guideState();
  if (!t || !t.playing || t.hidden || !e.isTrusted && !e.detail) return;
  if (e.target.closest("#guide") || !e.target.closest("a, button, input, select, textarea, summary, label")) return;
  t.playing = false; t.away = true;
  guideSave(t);
  if (!guideBusy) guideRender();
}, true);

// A page can take a second to load. Say straight away that the visitor has left the step. Steps the visitor can do
// on the page itself wait for guideRendered to check.
window.addEventListener("hashchange", () => {
  const t = guideState();
  if (!t || guideBusy || GUIDE[t.i].passed || guideHere(t)) return;
  guideRender();
});

// Called by app.js when someone signs in on the Sign in page. Inside the guide, the step's own check moves it on.
// Outside it, offer the guide once.
function guideSignedIn(name) {
  if (guideState() || guideFlag(sessionStorage, GUIDE_LEFT) || guideFlag(localStorage, GUIDE_DONE)) return;
  guideOffer = name;
  guideRender();
}

// The bare site address opens the guide. A link to a particular page doesn't, and neither does a return visit
// by someone who finished or closed it.
function guideBoot() {
  if (guideState()) return guideRender();
  const home = !location.hash || location.hash === "#/";
  if (!home || guideFlag(sessionStorage, GUIDE_LEFT) || guideFlag(localStorage, GUIDE_DONE)) return;
  guideSave({ i: 0, playing: true });
  guideRendered();                         // the home page has already drawn, so start the first step's clock here
}
document.addEventListener("DOMContentLoaded", guideBoot);

// --- The decisions page ---------------------------------------------------------------------

async function decisionsPage() {
  const stepFor = key => GUIDE.findIndex(s => s.why === key);
  const { look, identity, ...rest } = DECISIONS;
  app.innerHTML = h`
    <h1>What we decided and why</h1>
    <p class="lead">This site is a working model. It tests whether a business owner can deal with the state, the tax
      department and local government in one place. Each agency keeps its own system, records and decisions. This
      page lists the decisions behind the design, the alternative to each one and what each one costs.</p>
    <p><a class="button" href="#/guide">Start the guided demo</a></p>

    <div class="measure">
    <h2>${look.q}</h2>
    ${look.a.map(p => h`<p>${p}</p>`)}
    <p>The agency screens under <a href="#/agencies">Agencies</a> show this. The county's screen lists records in the
      fixed layout of an old system, because a county is likely to have a system like that.</p>

    <h2>What rule does the design follow?</h2>
    <p>Each agency keeps its own records and makes its own decisions. The exchange carries requests between
      agencies. The portal collects information once and shows the answers together. It holds none of the agencies'
      records and decides nothing for them.</p>

    ${Object.entries(rest).map(([key, d]) => h`
      <h2>${d.q}</h2>
      ${d.a.map(p => h`<p>${p}</p>`)}
      <p><button class="link" data-step="${stepFor(key)}">See this in the guided demo</button></p>`)}

    <h2>Which parts of the demo are real?</h2>
    <p>These parts work as they would in a real state:</p>
    <ul>
      <li>Each agency is a separate service with its own database.</li>
      <li>Every request to an agency crosses the exchange.</li>
      <li>Each agency checks permission before it acts.</li>
      <li>The portal uses the same public filing connection as outside software.</li>
    </ul>
    <p>These parts are stand-ins:</p>
    <ul>
      <li>Sign-in doesn't check who you are.</li>
      <li>Absaroka, its 105 counties and its businesses, about 6,000 of them, are invented.</li>
      <li>The demo's date is fixed, so the same filings are always due.</li>
      <li>The hosted copy routes messages through a small substitute for X-Road. The same services also run on
        X-Road itself.</li>
    </ul>

    <h2>What does the demo leave out?</h2>
    <ul>
      <li>proving who someone is when they sign in</li>
      <li>taking payment (the demo works out and shows fees but collects nothing)</li>
      <li>connecting to other states</li>
      <li>a general system for permissions beyond business filings</li>
      <li>monitoring and operations</li>
    </ul>
    <p>For more detail, read the <a href="/briefing">technical briefing</a>, the
      <a href="https://github.com/quarterback/project-seven/blob/main/docs/architecture.md">architecture notes</a> or the
      <a href="/docs">reference for software developers</a>.</p>
    </div>`;
  app.querySelectorAll("[data-step]").forEach(b => b.onclick = () => guideGo(parseInt(b.dataset.step, 10)));
}
