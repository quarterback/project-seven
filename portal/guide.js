// Guided demo. A small card that sits beside the part of the real portal it explains, with the rest of the page
// dimmed, and plays through the portal by itself. The display follows what interactive product demos do: an anchored
// card of about 340px, a spotlight on the target, a thin bar for the time left, "3 of 17", and a corner pill to
// come back to it. On a phone the card is a caption fixed to the bottom of the screen.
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
const GUIDE_MINUTES = 6;                  // how long the guide takes to play; tests keep this in step with the text

// --- The decisions ------------------------------------------------------------------------
// One list feeds both the guide and the page at #/decisions. q is the reader's question. a answers it: what we
// decided first, then the alternative and what the decision costs.

const DECISIONS = {
  look: { q: "Why does it look plain?", a: [`It copies the systems states run today, because the design has to work with them.`] },
  rules: { q: "Where do local rules come from?", a: [`Each agency publishes its own. The state keeps no central list.`] },
  record: { q: "Why not one statewide form?", a: [`Agencies share the common facts and keep their own questions.`] },
  order: { q: "Which agency acts first?", a: [`The state, because the others need its identifier. The rest work independently.`] },
  receipts: { q: "Who approves the application?", a: [`Each agency approves its own part. The portal only shows the answers.`] },
  exchange: { q: "How do agencies share information?", a: [`They send requests over a shared exchange, and none reads another's
    database. The design uses X-Road, which Estonia and Finland run.`] },
  consoles: { q: "Do agency staff change systems?", a: [`Staff keep their own system. The portal asks it for the result.`] },
  nocopy: { q: "Where does the portal keep records?", a: [`It keeps no copy. It asks each agency when a page opens.`] },
  status: { q: "Why is there no overall status?", a: [`Each agency applies its own law, so each gives its own status.`] },
  grants: { q: "How does a bookkeeper get permission?", a: [`The owner grants it for chosen filings and can end it at any time.`] },
  agents: { q: "What can an AI assistant do?", a: [`Only what the owner allows, the same as any filing software.`] },
  verify: { q: "Who checks a filer's permission?", a: [`Every agency asks the register before it acts.`] },
  adapter: { q: "Does an agency need a new system?", a: [`An adapter translates between the county's old records and the exchange.`] },
  gradual: { q: "What if a city hasn't joined?", a: [`State filings still work. Cities and counties can join one at a time.`] },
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
    title: "What is this site?", why: "look", centred: true,
    hash: () => "#/",
    target: () => null,
    see: () => h`<p>It is a working model of a state business portal. Owners use one site, and each agency keeps its own
      system.</p>
      <p>This guide plays by itself in about ${GUIDE_MINUTES} minutes.</p>`,
  },
  {
    title: "The guide signs in as Dana",
    enter: async t => { t.was_dana = signedInAs(DANA); },
    hash: () => "#/sign-in",
    target: rowWith(".persona", "Dana Whitaker"),
    see: () => h`<p>Dana Whitaker is opening a bakery in Kettle Butte.</p>`,
    act: async () => actAs(DANA),
    // The visitor pressed the page's own Sign in as Dana button.
    passed: async t => !t.was_dana && signedInAs(DANA) && location.hash !== "#/sign-in",
  },
  {
    title: "Each agency says what a bakery needs", why: "rules",
    enter: async t => { await actAs(DANA); await guideDraft(t, 2); },
    hash: () => "#/start",
    target: () => document.querySelector(".parts"),
    see: () => h`<p>The state, Revenue and the city each answered. The city adds a health inspection.</p>`,
  },
  {
    title: "1 form covers 3 agencies", why: "record",
    enter: async t => { await actAs(DANA); await guideDraft(t, 3); },
    hash: () => "#/start",
    target: () => document.querySelectorAll("#f > .card")[3] || document.querySelector("#f"),
    see: t => h`<p>The guide filled it in as <strong>${t.bakery}</strong>. The outlined questions go only to the city.</p>`,
  },
  {
    title: "Each agency gets its part", why: "order",
    enter: async t => { await actAs(DANA); if (!t.app_id) await guideDraft(t, 4); },
    hash: t => t.app_id ? `#/application/${t.app_id}` : "#/start",
    target: () => document.querySelector("#send") || document.querySelector(".parts"),
    see: t => t.app_id
      ? h`<p>The guide has already sent this application.</p>`
      : h`<p>The guide sends the application next.</p>`,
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
    title: "Each agency replies", why: "receipts",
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
    see: t => h`<p>The state and Revenue approved. The city is waiting on the inspection.</p>
      ${t.counts ? raw(h`<p>That took ${t.counts.sent} messages, including ${t.counts.checks} permission checks.</p>`) : ""}`,
  },
  {
    title: "The exchange records every message", why: "exchange",
    enter: async t => ensureSent(t),
    hash: t => `#/exchange?txn=${t.txn}`,
    target: () => {
      const rows = [...document.querySelectorAll("#trace tr")].filter(r => r.dataset.path && r.dataset.path.endsWith("/verify"));
      return rows.length ? rows : document.querySelector("#trace .card");
    },
    show: () => { const d = document.querySelector("#trace tr.guide-target details"); if (d) d.open = true; },
    see: () => h`<p>In each outlined row, an agency checked Dana's permission. The guide opened the first reply.</p>`,
  },
  {
    title: "The city decides on the inspection", why: "consoles",
    enter: async t => { await ensureSent(t); t.decided = !(await bakeryReview(t)); },
    hash: () => "#/agencies?a=city",
    target: t => rowWith("#agency tr", t.bakery)() || [...document.querySelectorAll("#agency .card")][1],
    see: t => t.decided
      ? h`<p>The city recorded its decision in its own system.</p>`
      : h`<p>This is the city's own screen. The guide approves ${t.bakery} next.</p>`,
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
    title: "One page shows every agency's answer", why: "nocopy",
    enter: async t => ensureSent(t),
    hash: t => `#/business/${t.abi}`,
    target: () => document.querySelector(".grid.two"),
    show: () => { const d = document.querySelector("main details.card"); if (d) d.open = true; },
    see: () => h`<p>The license shows the city's decision. The list at the end names the agency behind each part.</p>`,
  },
  {
    title: "Grace owes 3 filings to 3 agencies", why: "status",
    enter: async t => { await actAs(GRACE); await abiOf(t, GRACE); },
    hash: t => `#/due/${abiFor(t, GRACE)}`,
    target: () => document.querySelector(".grid.three") || document.querySelector("main h1"),
    see: () => h`<p>Grace Lindqvist can file all three here at once.</p>`,
  },
  {
    title: "Grace lets a bookkeeper file", why: "grants",
    enter: async t => { await actAs(GRACE); await abiOf(t, GRACE); },
    hash: t => `#/access/${abiFor(t, GRACE)}`,
    target: () => document.querySelector("main table"),
    see: () => h`<p>Grace chose which filings Mercer Bookkeeping can make, and until when.</p>`,
  },
  {
    title: "An AI assistant is refused", why: "agents",
    enter: async t => {
      await actAs(TERESA);
      if (!t.agent_txn) t.agent_txn = await agentTriesTaxReturn(await abiOf(t, TERESA));
    },
    hash: t => `#/exchange?txn=${t.agent_txn}`,
    target: () => [...document.querySelectorAll("#trace tr")].find(r => r.querySelector(".badge.bad")) || document.querySelector("#trace .card"),
    see: () => h`<p>Teresa Holm lets Kestrel Assistant, an artificial intelligence (AI) assistant, file some things but not tax
      returns. It tried a tax return, and the register refused.</p>`,
  },
  {
    title: "The register records every check", why: "verify",
    hash: () => "#/agencies?a=authority",
    target: () => [...document.querySelectorAll("#agency .card")].find(c => c.textContent.includes("Recent permission checks")),
    see: () => h`<p>The outlined list includes the assistant's refused tax return.</p>`,
  },
  {
    title: "The county kept its old system", why: "adapter",
    hash: () => "#/agencies?a=county",
    target: () => [...document.querySelectorAll("#agency .card")].find(c => c.textContent.includes("Legacy records")),
    see: () => h`<p>The outlined table shows the county's records in their old format.</p>`,
  },
  {
    title: "Halvorsen hasn't joined", why: "gradual",
    enter: async t => { await abiOf(t, MARCUS); },
    hash: t => `#/business/${abiFor(t, MARCUS)}`,
    target: () => [...document.querySelectorAll("main .notice")].pop() || document.querySelector(".grid.two"),
    see: () => h`<p>The outlined note sends the owner to the city for the local license.</p>`,
  },
  {
    title: "One page lists every decision",
    hash: () => "#/decisions",
    target: () => null,
    see: () => h`<p>The bar at the top of every page links to it.</p>`,
  },
  {
    title: "What next?",
    hash: () => "#/",
    target: () => null,
    see: () => h`<ul><li><a href="#/sign-in">Sign in</a> as Luis Ortega or June Albrecht.</li>
      <li><a href="#/demonstrations">Reinstate a business or add a county.</a></li>
      <li>Read the <a href="/docs">developer reference</a>.</li></ul>`,
  },
];

// --- The panel ------------------------------------------------------------------------------

let guideBusy = false;
let guideSeeking = false;    // a new page is still drawing the part the card will point at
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
function guideWide() { return window.matchMedia("(min-width: 720px)").matches; }
// How much of the window's height the page has to itself: all of it when the card floats, the part above it on a phone.
function guideRoom() {
  const el = document.querySelector(".guide");
  return guideWide() || !el ? window.innerHeight : el.getBoundingClientRect().top;
}
function guideHere(t) {
  const want = GUIDE[t.i].hash(t);
  return location.hash === want || (want === "#/" && !location.hash);
}
function guideCalm() { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; }

// The spotlight: a frame on the target whose shadow dims everything else. It takes no clicks, so the page still works.
function guideSpot() {
  let el = document.getElementById("guide-spot");
  if (!el) {
    el = document.createElement("div");
    el.id = "guide-spot"; el.hidden = true; el.setAttribute("aria-hidden", "true");
    document.body.appendChild(el);
  }
  return el;
}

// Puts the card beside its target without covering it: to the right, the left, below or above, whichever fits.
// With no room on any side it goes to the bottom corner. A step with nothing to point at is centred if it opens
// the guide and sits in the corner otherwise. On a phone the card is fixed to the bottom, so only the frame moves.
function guidePlace() {
  const spot = guideSpot(), card = document.querySelector("#guide.guide"), t = guideState();
  if (!card || !t || t.hidden) { spot.hidden = true; return; }
  const here = guideHere(t), el = here && !guideBusy ? document.querySelector(".guide-target") : null;
  const centred = here && !el && !guideSeeking && !!GUIDE[t.i].centred;
  let r = null;
  if (el) {
    const b = el.getBoundingClientRect(), pad = el.tagName === "TR" ? 0 : 8;
    r = { left: b.left - pad, top: b.top - pad, right: b.right + pad, bottom: b.bottom + pad };
    Object.assign(spot.style, { left: r.left + "px", top: r.top + "px", width: r.right - r.left + "px", height: r.bottom - r.top + "px" });
  } else if (centred) {
    Object.assign(spot.style, { left: "50%", top: "50%", width: "0", height: "0" });
  }
  spot.hidden = !(el || centred);
  spot.classList.toggle("bare", !el);
  if (!guideWide()) { card.style.left = card.style.top = ""; return; }
  if ((guideBusy || guideSeeking) && card.style.left) return;  // stay put until the next page shows its target
  const cw = card.offsetWidth, ch = card.offsetHeight, vw = window.innerWidth, vh = window.innerHeight, gap = 16, edge = 16;
  const x = v => Math.min(Math.max(edge, v), vw - cw - edge), y = v => Math.min(Math.max(edge, v), vh - ch - edge);
  let at = { left: vw - cw - edge, top: vh - ch - edge };
  if (centred) at = { left: (vw - cw) / 2, top: Math.max(edge, (vh - ch) / 2) };
  else if (r) {
    const sides = [
      r.right + gap + cw <= vw - edge && { left: r.right + gap, top: y(r.top) },
      r.left - gap - cw >= edge && { left: r.left - gap - cw, top: y(r.top) },
      r.bottom + gap + ch <= vh - edge && { left: x(r.left), top: r.bottom + gap },
      r.top - gap - ch >= edge && { left: x(r.left), top: r.top - gap - ch },
    ].filter(Boolean);
    // No side has room, so the card has to overlap. Under the target's left edge it covers the least: page text
    // starts on the left, but what a row adds below its first line is mostly on the right.
    at = sides.length ? sides[0] : { left: x(r.left), top: vh - ch - edge };
  }
  card.style.left = Math.round(at.left) + "px"; card.style.top = Math.round(at.top) + "px";
}

function whyBlock(key) {
  const d = DECISIONS[key];
  return d ? h`<h3>${d.q}</h3>${d.a.map(p => h`<p>${p}</p>`)}` : "";
}

// Long enough to read the step and look at the page: a little over three words a second, which is slower than most
// adults read, plus ten seconds to take in the page.
function guideSeconds() {
  const text = (document.getElementById("guide-read") || {}).textContent || "";
  return Math.max(15, Math.round(text.trim().split(/\s+/).length / 3.5) + 10);
}

function clockLine(t) {
  const n = `${t.i + 1} of ${GUIDE.length}`;
  if (guideBusy) return `${n} · Working…`;
  if (!guideHere(t)) return `${n} · Waiting while you use the portal`;
  if (t.i === GUIDE.length - 1 || t.playing) return n;
  return `${n} · Paused`;
}
// The thin bar across the top of the card: how much of this step's time has gone.
function guideFill(t) {
  const bar = document.getElementById("guide-fill");
  if (!bar) return;
  const on = guideClock.key && guideClock.total && guideHere(t) && t.i < GUIDE.length - 1;
  bar.style.width = on ? Math.min(100, 100 * (1 - guideClock.left / guideClock.total)) + "%" : "0";
}

function guideRender(note) {
  const t = guideState();
  document.body.classList.toggle("guiding", !!t && !t.hidden);
  const held = document.activeElement && document.activeElement.closest && document.activeElement.closest("#guide")
    ? document.activeElement.dataset.g : null;          // the panel is redrawn, so put keyboard focus back where it was
  if (!t) {
    const el = document.getElementById("guide");
    guideSpot().hidden = true;
    if (!guideOffer) { if (el) el.remove(); return; }
    guidePanel().className = "guide-offer"; guidePanel().removeAttribute("role"); guidePanel().style.left = guidePanel().style.top = "";
    guidePanel().innerHTML = h`
      <h2>Do you want the guided demo?</h2>
      <p>It plays by itself in about ${GUIDE_MINUTES} minutes.</p>
      <p class="guide-buttons"><button data-g="start">Start the guided demo</button>
        <button class="secondary" data-g="later">Not now</button></p>`;
    return guideWire(held);
  }
  const s = GUIDE[t.i], last = t.i === GUIDE.length - 1;
  if (t.hidden) {
    guidePanel().className = "guide-tab";
    guidePanel().removeAttribute("role"); guidePanel().style.left = guidePanel().style.top = "";
    guidePanel().innerHTML = h`<button data-g="show">Resume demo · ${t.i + 1} of ${GUIDE.length}</button>`;
    guidePlace();
    return guideWire(held);
  }
  const here = guideHere(t);
  const panel = guidePanel(), fresh = panel.className !== "guide";
  panel.className = "guide";
  panel.setAttribute("role", "dialog"); panel.setAttribute("aria-labelledby", "guide-title");
  panel.innerHTML = h`
    <div class="guide-bar" aria-hidden="true"><i id="guide-fill"></i></div>
    <div class="guide-text">
      <button class="link guide-hide" data-g="hide">Hide</button>
      <div id="guide-read" aria-live="polite">
        <h2 id="guide-title">${s.title}</h2>
        ${s.see(t)}
        ${whyBlock(s.why)}
      </div>
      ${note ? raw(h`<p class="error" role="alert">${note}</p>`) : ""}
    </div>
    <div class="guide-controls">
      <p class="guide-buttons">
        ${guideBusy ? raw(`<button disabled>Working…</button>`)
          : note ? raw(`<button data-g="resume">Try again</button>`)
          : !here ? raw(h`<button data-g="resume">Go back to step ${t.i + 1}</button>`)
          : last ? raw(`<button data-g="finish">Close</button><button class="secondary" data-g="start">Replay</button>`)
          : t.playing ? raw(`<button data-g="pause">Pause</button>`) : raw(`<button data-g="play">Play</button>`)}
        ${t.i > 0 ? raw(`<button class="secondary" data-g="back" ${guideBusy ? "disabled" : ""}>Back</button>`) : ""}
        ${!last && here && !note ? raw(`<button class="secondary" data-g="next" ${guideBusy ? "disabled" : ""}>Next</button>`) : ""}
        <span id="guide-clock">${note ? `${t.i + 1} of ${GUIDE.length} · Stopped` : clockLine(t)}</span>
      </p>
      <details class="guide-contents"><summary>All steps</summary>
        <ol>${GUIDE.map((x, i) => raw(h`<li><button class="link" data-g="step" data-i="${i}" ${i === t.i ? raw(`aria-current="step"`) : ""}>${x.title}</button></li>`))}</ol>
        ${last ? "" : raw(`<p><button class="link" data-g="leave">End the guide</button></p>`)}
      </details>
    </div>`;
  if (fresh) panel.style.left = panel.style.top = "";
  guideFill(t);
  guideWire(held);
  guidePlace();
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
  if (what === "hide") { t.hidden = true; guideSave(t); guideClear(); guideRender(); const b = guidePanel().querySelector("button"); if (b) b.focus(); return; }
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
  const calm = guideCalm();
  guideSeeking = true;
  for (let tries = 0; tries < 40; tries++) {          // some pages fill in a second part after loading
    const found = s.target(t);
    const els = Array.isArray(found) ? found : found ? [found] : [];
    if (els.length) {
      els.forEach(el => el.classList.add("guide-target"));
      if (s.show) s.show(t);
      // Bring the target near the top of the window, which leaves the most room for the card beside or under it.
      const r = els[0].getBoundingClientRect(), room = guideRoom();
      if (r.top < 60 || r.top > room * 0.4 || r.bottom > room) els[0].scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
      guideSeeking = false;
      guidePlace();
      return;
    }
    if (found === null && tries > 0) {
      // Nothing to outline. On a phone, move the page's own content up from under the masthead so it shows above the guide.
      if (!guideWide()) app.scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
      guideSeeking = false;
      guidePlace();
      return;
    }
    await new Promise(r => setTimeout(r, 150));
    const now = guideState();
    if (!now || now.i !== t.i || !guideHere(now)) break;
  }
  guideSeeking = false;
  guidePlace();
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
  if (line && !line.textContent.includes("Stopped")) line.textContent = clockLine(t);
  guideFill(t);
  guidePlace();
  // On a short screen the text is longer than the column. Bring the rest into view as the time passes, so the
  // reader doesn't have to scroll. A reader who has scrolled the text is left alone.
  const text = document.querySelector(".guide-text");
  const more = text ? text.scrollHeight - text.clientHeight : 0;
  if (more > 8 && !guideClock.held && guideClock.total && t.playing) {
    const done = 1 - guideClock.left / guideClock.total;
    const calm = guideCalm();
    text.scrollTo({ top: more * Math.min(1, Math.max(0, (done - 0.3) / 0.4)), behavior: calm ? "auto" : "smooth" });
  }
}
setInterval(() => guideTick(1), 1000);

// Keep the card and the frame on the target while the page scrolls or the window changes size.
let guideFrame = 0;
function guideFollow() { if (!guideFrame) guideFrame = requestAnimationFrame(() => { guideFrame = 0; guidePlace(); }); }
window.addEventListener("scroll", guideFollow, { passive: true, capture: true });
window.addEventListener("resize", guideFollow);

// Esc tucks the guide away. With the keyboard in the card, the arrow keys move between steps.
document.addEventListener("keydown", e => {
  const t = guideState();
  if (!t || t.hidden || guideBusy) return;
  if (e.key === "Escape") return guideAction("hide");
  if (!e.target.closest || !e.target.closest("#guide") || !guideHere(t)) return;
  if (e.key === "ArrowRight" && t.i < GUIDE.length - 1) guideAction("next");
  if (e.key === "ArrowLeft" && t.i > 0) guideAction("back");
});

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
  app.innerHTML = h`
    <h1>What we decided and why</h1>
    <p class="lead">Each agency keeps its own records and makes its own decisions. The portal holds no records and
      decides nothing.</p>
    <p><a class="button" href="#/guide">Start the guided demo</a></p>

    <div class="measure">
    ${Object.entries(DECISIONS).map(([key, d]) => h`
      <h2>${d.q}</h2>
      ${d.a.map(p => h`<p>${p} <button class="link" data-step="${stepFor(key)}">See it</button></p>`)}`)}

    <p>Read more in the <a href="/briefing">technical briefing</a> or the <a href="/docs">developer reference</a>.</p>
    </div>`;
  app.querySelectorAll("[data-step]").forEach(b => b.onclick = () => guideGo(parseInt(b.dataset.step, 10)));
}
