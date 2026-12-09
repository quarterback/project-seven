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
    title: "Take a tour of the portal",
    hash: () => "#/",
    target: () => document.querySelector(".mainnav"),
    body: () => h`<p>Absaroka is a made-up U.S. state. In this portal, you register and renew a business with the state,
      the tax department and your city or county in one application.</p>
      <p>Each agency keeps its own system and its own records. The portal sends your requests to each agency over a
      shared data exchange.</p>
      <p>The tour takes about five minutes. It signs in, fills in forms and clicks some buttons for you. You can leave
      the tour at any point. Click <strong>Resume</strong> to come back.</p>`,
  },
  {
    title: "Choose who you are",
    hash: () => "#/sign-in",
    target: rowWith(".persona", "Dana Whitaker"),
    body: () => h`<p>Pick a person to play. Each one has a different situation. The demo skips identity checks, so you
      can pick anyone.</p>
      <p>Click <strong>Next</strong> to sign in as Dana Whitaker. Dana is opening a bakery in the City of Kettle Butte.</p>`,
    next: async () => actAs("P-100001"),
  },
  {
    title: "See what your bakery needs",
    enter: async t => { await actAs("P-100001"); await tourDraft(t, 2); },
    hash: () => "#/start",
    target: () => document.querySelector(".parts"),
    body: () => h`<p>You told the portal where your bakery will be and what it does. The portal asked each agency what
      it requires. Three agencies apply:</p>
      <ul><li>the Secretary of State registers your company</li><li>the Department of Revenue opens your tax accounts</li>
      <li>the City of Kettle Butte issues your business license</li></ul>
      <p>The city also requires a health inspection, because you'll serve food. Each agency publishes its own rules on
      the exchange, and the portal reads them from there.</p>`,
  },
  {
    title: "Fill in 1 form for 3 agencies",
    enter: async t => { await actAs("P-100001"); await tourDraft(t, 3); },
    hash: () => "#/start",
    target: () => document.querySelectorAll("#f > .card")[3] || document.querySelector("#f"),
    body: t => h`<p>You enter your business details once. The tour filled them in for you, using the name
      <strong>${t.bakery}</strong>.</p>
      <p>The section headed <strong>City of Kettle Butte</strong> has the city's own questions. The city wrote them,
      and only the city gets your answers.</p>`,
  },
  {
    title: "Send your application",
    enter: async t => { await actAs("P-100001"); if (!t.app_id) await tourDraft(t, 4); },
    hash: t => t.app_id ? `#/application/${t.app_id}` : "#/start",
    target: () => document.querySelector("#send") || document.querySelector(".parts"),
    body: t => t.app_id
      ? h`<p>You already sent this application. Click <strong>Next</strong> to see the replies.</p>`
      : h`<p>This page lists what you entered and which agency gets each part.</p>
      <p>Click <strong>Next</strong> to send the application. The portal then sends one request to each agency over the
      exchange.</p>`,
    next: tourSend,
  },
  {
    title: "Read the 3 replies",
    hash: t => `#/application/${t.app_id}`,
    target: () => document.querySelector(".parts"),
    body: () => h`<p>Each agency replied on its own:</p>
      <ul><li>The Secretary of State registered your bakery right away. It gave the bakery an Absaroka Business
      Identifier (ABI), the number every agency uses for it.</li>
      <li>The Department of Revenue opened a sales tax account and an employer withholding account.</li>
      <li>The City of Kettle Butte got your license application. The city will decide on it after the health
      inspection.</li></ul>
      <p>Each agency wrote its own receipt, and the portal shows them as they came back.</p>`,
  },
  {
    title: "Follow your application across the exchange",
    hash: t => `#/exchange?txn=${t.txn}`,
    target: () => document.querySelector("#trace .card"),
    body: () => h`<p>These are the messages your application sent between systems. One tracking number ties them
      together.</p>
      <p>Look for the rows that end in <strong>/verify</strong>. Before acting, each agency asked the state's permission
      register whether you can act for this business. Agencies check for themselves instead of trusting the portal.</p>
      <p>Open <strong>response</strong> on any row to see exactly what came back.</p>`,
  },
  {
    title: "Approve the inspection as the city",
    hash: () => "#/agencies?a=city",
    target: t => rowWith("#agency tr", t.bakery)() || document.querySelector("#agency .card:nth-child(2)"),
    body: t => h`<p>This is the City of Kettle Butte's own screen, on the city's own system. Your bakery is waiting for
      its health inspection.</p>
      <p>Click <strong>Approve</strong> next to ${t.bakery} to pass the inspection. Then click <strong>Next</strong>.</p>`,
  },
  {
    title: "See your business in one place",
    enter: async () => actAs("P-100001"),
    hash: t => `#/business/${t.abi}`,
    target: () => document.querySelector(".grid.two"),
    body: () => h`<p>The portal builds this page from each agency's answer every time you open it. If you approved the
      inspection, your city license now shows as active.</p>
      <p>Open <strong>Where this came from</strong> at the end of the page to see which agency supplied each part.</p>`,
  },
  {
    title: "Renew with 3 agencies in 1 filing",
    enter: async () => actAs("P-100005"),
    hash: () => `#/due/${GRACE_ABI}`,
    target: () => document.querySelector("#f") || document.querySelector("main h1"),
    body: () => h`<p>Now you're Grace Lindqvist, and you run a bookbinding shop. You owe three filings to three agencies:</p>
      <ul><li>the state annual report</li><li>an overdue sales tax return</li><li>the city license renewal</li></ul>
      <p>You can file all three at once. The tour leaves them unfiled, so the next visitor sees the same page.</p>`,
  },
  {
    title: "Let a bookkeeper file for you",
    enter: async () => actAs("P-100005"),
    hash: () => `#/access/${GRACE_ABI}`,
    target: () => document.querySelector("main table"),
    body: () => h`<p>You've allowed Mercer Bookkeeping to file for your business. You chose which filings it can make and
      for how long.</p>
      <p>Mercer's software files through the same public connection as this portal. Each agency checks your permission
      before it accepts a filing. You can take the permission back on this page at any time.</p>`,
  },
  {
    title: "Watch an AI assistant get turned down",
    enter: async t => {
      await actAs("P-100006");
      if (!t.teresa) t.teresa = (await api("/me")).businesses[0].abi;
      if (!t.agent_txn) t.agent_txn = await agentTriesTaxReturn(t.teresa);
    },
    hash: t => `#/exchange?txn=${t.agent_txn}`,
    target: () => [...document.querySelectorAll("#trace tr")].find(r => r.querySelector(".badge.bad")) || document.querySelector("#trace .card"),
    body: () => h`<p>Now you're Teresa Holm. You let Kestrel Assistant, an artificial intelligence (AI) assistant, file
      your annual report and renew your city license. You kept tax returns for yourself.</p>
      <p>The tour just had the assistant try to file one of your tax returns. It signed in the same way any filing
      software does, with no special access. It could read what you owe, because you allowed that.</p>
      <p>When it tried to file the return, the permission register said no, and the Department of Revenue didn't accept
      it. Look for the row marked <strong>Refused</strong>.</p>`,
  },
  {
    title: "Check the permission register",
    hash: () => "#/agencies?a=authority",
    target: () => [...document.querySelectorAll("#agency .card")].find(c => c.textContent.includes("Recent permission checks")),
    body: () => h`<p>Agencies send every "may this person do this?" question here. The list shows each question and its
      answer. It includes the checks from your bakery application and the assistant's refused tax return.</p>`,
  },
  {
    title: "Explore on your own",
    hash: () => "#/",
    target: () => null,
    body: () => h`<p>You've seen the whole process. Some things to try next:</p>
      <ul><li>Sign in as Luis Ortega, whose business is behind at three agencies.</li>
      <li>Sign in as June Albrecht, whose business the state dissolved.</li>
      <li>Read the <a href="/docs">reference for software developers</a>.</li>
      <li>Read <a href="https://github.com/quarterback/project-seven">the code on GitHub</a>.</li></ul>`,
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
    ${!here && !tourBusy ? raw(`<p class="small">Click <strong>Resume</strong> to go back to this step.</p>`) : ""}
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
