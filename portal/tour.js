// Guided tour. It signs in, fills in forms and sends an application for the visitor, then explains each page.
// Open it at /#/tour. Uses app.js's globals: state, api, signIn, saveDraft, route, h, raw, esc, qs.
"use strict";

const TOUR_KEY = "abx.tour";
const GRACE_ABI = "8313374-8";

function tourState() { try { return JSON.parse(sessionStorage.getItem(TOUR_KEY) || "null"); } catch { return null; } }
function tourSave(t) { if (t) sessionStorage.setItem(TOUR_KEY, JSON.stringify(t)); else sessionStorage.removeItem(TOUR_KEY); }

async function actAs(personId) {
  if (!state.me || state.me.actor !== `person:${personId}`) await signIn(personId);
}

// A business name nobody has used yet, so the tour works for every visitor.
async function freeBakeryName() {
  const first = ["Prairie Lantern", "Granary Row", "Juniper Hearth", "Cottonwood Oven", "Bluestem", "Meadowlark", "Windbreak Loaf", "Sagebrush Rise"];
  for (let i = 0; i < 12; i++) {
    const base = i < first.length ? first[i] : `${first[i % first.length]} ${Math.floor(Math.random() * 900 + 100)}`;
    const name = `${base} Bakery LLC`;
    const r = await api("/businesses" + qs({ q: name, limit: 5 }));
    if (!r.results.some(b => b.name.toLowerCase() === name.toLowerCase())) return name;
  }
  return `Prairie Lantern Bakery ${Date.now() % 100000} LLC`;
}

async function tourDraft(t, step) {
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
      registered_agent: { ...who }, governors: [{ name: who.name, role: "member", person_id: "P-100001" }],
      activity: { code: "food_service", description: acts.food_service || "Food service" },
      contact: { email: "dana@example.com" }, employees: 3, sells_taxable: true,
    },
    local_fields: { employees_in_city: 3, customers_visit: true, square_feet: 1400 },
  };
  saveDraft();
}

async function tourSend(t) {
  if (t.app_id) return;
  const d = state.draft;
  const res = await api("/applications", { body: { business: d.business, local_fields: d.local_fields, submit: true } });
  Object.assign(t, { app_id: res.application_id, abi: res.abi, txn: res.correlation });
  state.draft = null; saveDraft();
}

function rowWith(selector, text) {
  return () => [...document.querySelectorAll(selector)].find(el => el.textContent.includes(text));
}

const TOUR = [
  {
    title: "Welcome to Absaroka",
    hash: () => "#/",
    target: () => document.querySelector(".mainnav"),
    body: () => h`<p>Absaroka is a made-up US state. This site is a working model of a portal where a business owner deals
      with the state, the tax department and local government in one place.</p>
      <p>Each of those agencies keeps its own computer system and its own records. The portal keeps none of them. It
      sends requests over a shared data exchange modeled on X-Road, the open source system Estonia and Finland use to
      connect their government agencies.</p>
      <p>The tour takes about five minutes. It signs in, fills in forms and presses some buttons for you. You can click
      around at any point and come back with <strong>Resume</strong>.</p>`,
  },
  {
    title: "Choose who you are",
    hash: () => "#/sign-in",
    target: rowWith(".persona", "Dana Whitaker"),
    body: () => h`<p>This demo doesn't check identity, so you pick a person to be. Each one has a different situation.</p>
      <p>When you press <strong>Next</strong>, the tour signs you in as Dana Whitaker. She is opening a bakery in the City
      of Kettle Butte.</p>`,
    next: async () => actAs("P-100001"),
  },
  {
    title: "What a bakery needs",
    enter: async t => { await actAs("P-100001"); await tourDraft(t, 2); },
    hash: () => "#/start",
    target: () => document.querySelector(".parts"),
    body: () => h`<p>Dana told the portal where the bakery will be and what it does. The portal asked each agency what it
      requires and listed the three that apply:</p>
      <ul><li>the Secretary of State registers the company</li><li>the Department of Revenue opens tax accounts</li>
      <li>the City of Kettle Butte issues a business license</li></ul>
      <p>Because it serves food, the bakery also needs a city health inspection. Each agency publishes its own rules,
      and the portal reads them from the exchange. Nobody copied them into the portal.</p>`,
  },
  {
    title: "One form for all three",
    enter: async t => { await actAs("P-100001"); await tourDraft(t, 3); },
    hash: () => "#/start",
    target: () => document.querySelectorAll("#f > .card")[3] || document.querySelector("#f"),
    body: t => h`<p>Dana fills in her business details once. The tour has filled them in for you, under the name
      <strong>${t.bakery}</strong>.</p>
      <p>The highlighted section holds the city's own questions. The city wrote them, so they appear in their own
      section and go only to the city.</p>`,
  },
  {
    title: "Send it",
    enter: async t => { await actAs("P-100001"); if (!t.app_id) await tourDraft(t, 4); },
    hash: t => t.app_id ? `#/application/${t.app_id}` : "#/start",
    target: () => document.querySelector("#send") || document.querySelector(".parts"),
    body: t => t.app_id
      ? h`<p>This application is already sent. Press <strong>Next</strong> to see what came back.</p>`
      : h`<p>This page lists everything Dana entered and where it will go.</p>
      <p>When you press <strong>Next</strong>, the tour sends the application. The portal then sends one request to each
      agency over the exchange.</p>`,
    next: tourSend,
  },
  {
    title: "Three answers",
    hash: t => `#/application/${t.app_id}`,
    target: () => document.querySelector(".parts"),
    body: () => h`<p>Each agency answered on its own:</p>
      <ul><li>The Secretary of State registered the bakery right away and gave it an Absaroka Business Identifier.</li>
      <li>The Department of Revenue opened a sales tax account and an employer withholding account.</li>
      <li>The City of Kettle Butte received the license application. It is holding it for the health inspection.</li></ul>
      <p>Every receipt on this page comes from the agency itself, not from the portal.</p>`,
  },
  {
    title: "What went over the exchange",
    hash: t => `#/exchange?txn=${t.txn}`,
    target: () => document.querySelector("#trace .card"),
    body: () => h`<p>These are the messages Dana's application sent between systems. One tracking number ties them together.</p>
      <p>Look for the rows that end in <strong>/verify</strong>. Before each agency acted, it asked the state's
      permission register whether Dana could act for this business. No agency takes the portal's word for it.</p>
      <p>Open <strong>response</strong> on any row to see exactly what came back.</p>`,
  },
  {
    title: "The city's side",
    hash: () => "#/agencies?a=city",
    target: t => rowWith("#agency tr", t.bakery)() || document.querySelector("#agency .card:nth-child(2)"),
    body: t => h`<p>This is the City of Kettle Butte's own screen, on the city's own system. Dana's bakery is waiting for
      its health inspection.</p>
      <p>Press <strong>Approve</strong> on ${t.bakery} to pass the inspection, then press <strong>Next</strong>.</p>`,
  },
  {
    title: "One business, put together live",
    enter: async () => actAs("P-100001"),
    hash: t => `#/business/${t.abi}`,
    target: () => document.querySelector(".grid.two"),
    body: () => h`<p>The portal builds this page on the spot from each agency's answer. If you approved the inspection,
      the city license now shows as active.</p>
      <p>Open <strong>Where this came from</strong> at the bottom to see which agency supplied each part.</p>`,
  },
  {
    title: "Renew everything at once",
    enter: async () => actAs("P-100005"),
    hash: () => `#/due/${GRACE_ABI}`,
    target: () => document.querySelector("#f") || document.querySelector("main h1"),
    body: () => h`<p>Now you're Grace Lindqvist, who runs a bookbinding shop. Three things are due at three agencies:</p>
      <ul><li>the state annual report</li><li>an overdue sales tax return</li><li>the city license renewal</li></ul>
      <p>She can file all three in one submission. The tour won't file it, so the next visitor sees the same thing.</p>`,
  },
  {
    title: "Letting a bookkeeper file",
    enter: async () => actAs("P-100005"),
    hash: () => `#/access/${GRACE_ABI}`,
    target: () => document.querySelector("main table"),
    body: () => h`<p>Grace has allowed Mercer Bookkeeping to file for her business. She chose which filings it can do
      and for how long.</p>
      <p>Mercer's software uses the same filing API as this portal. Each agency checks Grace's permission itself before it
      accepts a filing. Grace can take the permission back here at any time.</p>`,
  },
  {
    title: "An AI agent gets told no",
    enter: async t => {
      await actAs("P-100006");
      if (!t.teresa) t.teresa = (await api("/me")).businesses[0].abi;
      if (!t.agent_txn) t.agent_txn = await agentTriesTaxReturn(t.teresa);
    },
    hash: t => `#/exchange?txn=${t.agent_txn}`,
    target: () => [...document.querySelectorAll("#trace tr")].find(r => r.querySelector(".badge.bad")) || document.querySelector("#trace .card"),
    body: () => h`<p>Teresa Holm let Kestrel Assistant, an AI agent, file her annual report and renew her city license.
      She kept tax returns for herself.</p>
      <p>The tour just had the agent try to file one of her tax returns. The agent signed in through the same filing
      API, with no special access. It could read what Teresa owes, because her permission allows that. When it tried
      to file the return, the permission register refused, and nothing was filed. The highlighted row is that refusal.</p>`,
  },
  {
    title: "The permission register",
    hash: () => "#/agencies?a=authority",
    target: () => [...document.querySelectorAll("#agency .card")].find(c => c.textContent.includes("Recent permission checks")),
    body: () => h`<p>Every "may this person do this?" question goes here. The list shows each question an agency asked
      and the answer, including the checks from Dana's application and the agent's refused tax return.</p>`,
  },
  {
    title: "Explore on your own",
    hash: () => "#/",
    target: () => null,
    body: () => h`<p>That's the whole loop. A few things to try next:</p>
      <ul><li>Sign in as Luis Ortega, whose business is behind at three agencies.</li>
      <li>Sign in as June Albrecht, whose business the state dissolved.</li>
      <li>Read the <a href="/docs">filing API reference</a>, or the code on
        <a href="https://github.com/quarterback/project-seven">GitHub</a>.</li></ul>`,
  },
];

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
  if (!txn) throw new Error("The agent's attempt didn't return a tracking number.");
  return txn;
}

// --- Panel -------------------------------------------------------------------------------

let tourBusy = false;

function tourPanel() {
  let el = document.getElementById("tour");
  if (!el) {
    el = document.createElement("aside");
    el.id = "tour"; el.className = "tour"; el.setAttribute("aria-label", "Guided tour"); el.setAttribute("aria-live", "polite");
    document.body.appendChild(el);
  }
  return el;
}

function tourRender(note) {
  const t = tourState();
  document.body.classList.toggle("touring", !!t);
  if (!t) { const el = document.getElementById("tour"); if (el) el.remove(); return; }
  const s = TOUR[t.i];
  const here = location.hash === s.hash(t) || (location.hash || "#/") === s.hash(t);
  const last = t.i === TOUR.length - 1;
  tourPanel().innerHTML = h`
    <div class="tour-count">Step ${t.i + 1} of ${TOUR.length}</div>
    <h2>${s.title}</h2>
    <div class="tour-body">${s.body(t)}</div>
    ${note ? raw(h`<div class="notice bad small">${note}</div>`) : ""}
    ${!here && !tourBusy ? raw(`<p class="small">You've left this step's page.</p>`) : ""}
    <div class="tour-actions">
      ${t.i > 0 ? raw(`<button class="secondary" data-tour="back">Back</button>`) : ""}
      ${!here && !tourBusy ? raw(`<button class="secondary" data-tour="resume">Resume</button>`) : ""}
      <button data-tour="${last ? "finish" : "next"}" ${tourBusy ? "disabled" : ""}>${tourBusy ? "Working…" : last ? "Finish" : "Next"}</button>
      <button class="link" data-tour="exit">${last ? "Start over" : "Exit tour"}</button>
    </div>`;
  tourPanel().querySelectorAll("[data-tour]").forEach(b => b.onclick = () => tourAction(b.dataset.tour));
}

async function tourGo(i) {
  const t = tourState() || {};
  t.i = Math.max(0, Math.min(TOUR.length - 1, i));
  tourSave(t);
  tourBusy = true; tourRender();
  try {
    const s = TOUR[t.i];
    if (s.enter) await s.enter(t);
    tourSave(t);
    const target = s.hash(t);
    tourBusy = false;
    if (location.hash === target) await route(); else location.hash = target;
    tourRender();
  } catch (e) {
    tourBusy = false;
    tourRender(e.message);
  }
}

async function tourAction(what) {
  const t = tourState();
  if (what === "exit") {
    if (t && t.i === TOUR.length - 1) return tourStart();
    tourSave(null); document.querySelectorAll(".tour-target").forEach(e => e.classList.remove("tour-target")); return tourRender();
  }
  if (what === "finish") { tourSave(null); tourRender(); document.querySelectorAll(".tour-target").forEach(e => e.classList.remove("tour-target")); return; }
  if (what === "back") return tourGo(t.i - 1);
  if (what === "resume") return tourGo(t.i);
  if (what === "next") {
    const s = TOUR[t.i];
    if (s.next) {
      tourBusy = true; tourRender();
      try { await s.next(t); tourSave(t); } catch (e) { tourBusy = false; return tourRender(e.message); }
      tourBusy = false;
    }
    return tourGo(t.i + 1);
  }
}

function tourStart() {
  state.draft = null; saveDraft();
  tourSave({ i: 0 });
  tourGo(0);
}

// Called by route() after every page renders.
async function tourRendered() {
  document.querySelectorAll(".tour-target").forEach(e => e.classList.remove("tour-target"));
  const t = tourState();
  tourRender();
  if (!t || tourBusy) return;
  const s = TOUR[t.i];
  if (location.hash !== s.hash(t) && !(s.hash(t) === "#/" && !location.hash)) return;
  for (let tries = 0; tries < 40; tries++) {          // some pages fill in a second part after loading
    const el = s.target(t);
    if (el) {
      el.classList.add("tour-target");
      const r = el.getBoundingClientRect();
      if (r.top < 0 || r.top > window.innerHeight * 0.35) el.scrollIntoView({ block: "start", behavior: "smooth" });
      return;
    }
    if (s.target(t) === null && tries > 0) return;
    await new Promise(r => setTimeout(r, 150));
  }
}
