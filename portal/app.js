// Absaroka Business Exchange portal. Plain JavaScript, no build step.
// Everything here goes through the public filing API (/api/v1), the same one third-party software uses.
"use strict";

const API = "/api/v1";
const app = document.getElementById("app");
const state = {
  token: sessionStorage.getItem("abx.token"),
  me: JSON.parse(sessionStorage.getItem("abx.me") || "null"),
  draft: JSON.parse(sessionStorage.getItem("abx.draft") || "null"),
};

// --- Helpers ---------------------------------------------------------------------------

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
class Safe extends String {}            // HTML built by h``; never escaped again when nested
function h(strings, ...vals) {          // tagged template: values are escaped unless they are Safe or wrapped with raw()
  return new Safe(strings.reduce((out, s, i) => out + s + (i < vals.length ? show(vals[i]) : ""), ""));
}
function raw(html) { return { __raw: String(html) }; }
function show(v) {
  if (v instanceof Safe) return String(v);
  if (v && v.__raw !== undefined) return v.__raw;
  if (Array.isArray(v)) return v.map(show).join("");
  return esc(v);
}

class ApiError extends Error {
  constructor(status, body) {
    const d = body && (body.detail || body);
    super((d && (d.message || (typeof d === "string" ? d : null))) || `Request failed (${status})`);
    this.status = status; this.body = body;
  }
}

class NetworkError extends Error {}
const sleep = ms => new Promise(r => setTimeout(r, ms));

// A hosted demo can be waking up or restarting. Reads are retried for a while; a send is never repeated,
// because the first attempt may have reached the server.
async function api(path, opts = {}) {
  const method = opts.method || (opts.body !== undefined ? "POST" : "GET");
  const headers = { Accept: "application/json" };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const waits = method === "GET" ? [1000, 2000, 4000, 8000] : [];
  for (let attempt = 0; ; attempt++) {
    let r;
    try {
      r = await fetch(API + path, { method, headers, body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined });
    } catch (e) {
      if (attempt < waits.length) { await sleep(waits[attempt]); continue; }
      throw new NetworkError(method === "GET"
        ? "The demo server did not answer. It may be starting up. Wait a few seconds and reload the page."
        : "The connection dropped before the server answered. Check My businesses to see whether this went through before you send it again.");
    }
    if ([502, 503, 504].includes(r.status) && attempt < waits.length) { await sleep(waits[attempt]); continue; }
    const text = await r.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = { message: `The server answered with an error (${r.status}).` }; }
    if (!r.ok) throw new ApiError(r.status, data);
    return data;
  }
}

function qs(params) {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.set(k, v); });
  const s = p.toString();
  return s ? "?" + s : "";
}

const LABELS = {
  active: "Active", delinquent: "Delinquent", administratively_dissolved: "Administratively dissolved",
  expired: "Expired", pending_review: "Pending review", current: "Current", closed: "Closed", none: "None",
  approved: "Approved", pending: "Pending", requires_action: "Action needed", rejected: "Rejected", failed: "Failed",
  planned: "Not sent yet", skipped: "Waiting", not_available: "Not on the exchange", complete: "Complete",
  prepared: "Prepared", action_required: "Action needed", denied: "Denied", registered: "Registered",
};
const TONE = {
  active: "ok", current: "ok", approved: "ok", complete: "ok",
  delinquent: "warn", pending: "info", pending_review: "info", prepared: "info", planned: "", skipped: "",
  requires_action: "warn", action_required: "warn", expired: "warn",
  administratively_dissolved: "bad", rejected: "bad", failed: "bad", denied: "bad", closed: "",
  not_available: "",
};
function badge(status) {
  return raw(`<span class="badge ${TONE[status] || ""}">${esc(LABELS[status] || status)}</span>`);
}
function loading(msg = "Loading") { app.innerHTML = `<p class="loading">${esc(msg)}…</p>`; }
function fail(e) {
  app.innerHTML = e instanceof NetworkError
    ? h`<div class="notice warn"><strong>Can't reach the demo server.</strong> ${e.message}
        <p><button id="retry">Try again</button></p></div>`
    : h`<div class="notice bad"><strong>Something went wrong.</strong> ${e.message}</div>`;
  const b = document.getElementById("retry");
  if (b) b.onclick = () => route();
  console.error(e);
}
function errorBox(e) { return h`<div class="notice bad">${e.message}</div>`; }
function form(el) { return Object.fromEntries(new FormData(el).entries()); }
function saveDraft() { sessionStorage.setItem("abx.draft", JSON.stringify(state.draft)); }

// --- Sign in -----------------------------------------------------------------------------

async function signIn(personId) {
  const r = await api("/demo/sign-in", { body: { person_id: personId } });
  state.token = r.access_token;
  sessionStorage.setItem("abx.token", r.access_token);
  state.me = { actor: `person:${r.person.person_id}`, name: r.person.name, kind: "person", abi: r.person.abi };
  sessionStorage.setItem("abx.me", JSON.stringify(state.me));
  renderWho();
}
function signOut() {
  state.token = null; state.me = null;
  sessionStorage.removeItem("abx.token"); sessionStorage.removeItem("abx.me");
  renderWho(); location.hash = "#/";
}
function renderWho() {
  const el = document.getElementById("who");
  if (state.me) {
    el.innerHTML = h`<span>Signed in as <strong>${state.me.name}</strong></span> <button id="signout">Sign out</button>`;
    el.querySelector("#signout").onclick = signOut;
  } else {
    el.innerHTML = `<a href="#/sign-in" style="color:#fff">Sign in</a>`;
  }
}
function needSignIn(next) {
  app.innerHTML = h`<h1>Sign in first</h1>
    <p>This page shows a business's own records, so you need to sign in.</p>
    <p><a class="button" href="#/sign-in?next=${encodeURIComponent(next)}">Sign in</a></p>`;
}

// --- Pages -------------------------------------------------------------------------------

async function home() {
  app.innerHTML = h`
    <h1>Register, renew or reinstate a business</h1>
    <p class="lead">Use this service to register a business with the Absaroka Secretary of State, open tax accounts with
      the Department of Revenue and apply for a city or county business license. You answer one set of questions and
      each agency gets the part it needs.</p>
    <p>You can also use it to:</p>
    <ul class="measure">
      <li>file the annual reports, tax returns and license renewals your business owes</li>
      <li>reinstate a business the state has dissolved</li>
      <li>let a bookkeeper, filing service or AI assistant file for you</li>
    </ul>
    <p class="row"><a class="button" href="#/start">Register a business</a>
      <a href="#/mine">Sign in to renew or reinstate</a></p>

    <section class="card measure">
      <h2>Look up a business</h2>
      <form id="s" role="search">
        <label for="home-q" class="home-search-label">Search by business name or Absaroka Business Identifier (ABI)</label>
        <div class="search-big"><input id="home-q" name="q"><button>Search</button></div>
      </form>
    </section>

    <section class="card measure">
      <h2>What it costs</h2>
      <table class="fit stack costs">
        <tr><td>Registering with the Secretary of State</td><td>$50 for an LLC, $75 for a corporation, $5 for a trade name</td></tr>
        <tr><td>Department of Revenue tax accounts</td><td>Free</td></tr>
        <tr><td>City of Kettle Butte business license</td><td>$40 to $200 a year, depending on how many people work in the city</td></tr>
        <tr><td>Kettle Butte County business registration</td><td>$25 a year, or $10 for a home-based business</td></tr>
        <tr><td>Annual report</td><td>$10</td></tr>
        <tr><td>Reinstating a dissolved business</td><td>$100, plus any overdue annual reports</td></tr>
      </table>
    </section>

    <section class="card measure">
      <h2>How long it takes</h2>
      <p>The application has four steps. Most parts are approved as soon as you send them. Some
        businesses need an agency to review them first, such as a health inspection for food service in Kettle Butte or a
        road access review in the county. Your application shows each agency's decision as it arrives.</p>
    </section>

    <section class="card measure">
      <h2>What you'll need</h2>
      <ul>
        <li>the business name and type (LLC, corporation, sole proprietor and so on)</li>
        <li>the business address, with its ZIP+4 if you know it</li>
        <li>the name and address of the registered agent</li>
        <li>the names of the owners or officers</li>
        <li>what the business does, how many people work there, and whether it sells taxable goods</li>
      </ul>
    </section>

    <section class="card measure">
      <h2>Where local licenses are included</h2>
      <p>Every Absaroka business can register with the state and the Department of Revenue here. Local licenses are
        included only where the city or county has joined: the City of Kettle Butte and Kettle Butte County. Anywhere else,
        the application tells you to get the local license from the city or county directly.</p>
    </section>

    <section class="card measure">
      <h2>How it works</h2>
      <p>Each agency keeps its own records and sets its own rules. When you submit an application, this portal routes each
        agency's piece over the state data exchange and tracks each approval separately.
        <a href="#/exchange">Inspect the messages one application sends</a>.</p>
      <p>New to this demo? <a href="#/guide">Start the guided demo</a> to follow one application through every agency,
        or read <a href="#/decisions">what we decided and why</a>.</p>
      <p><a href="#/demonstrations">Try reinstating a business, examining a filing or adding a county</a>.</p>
    </section>`;
  document.getElementById("s").onsubmit = e => { e.preventDefault(); location.hash = "#/search" + qs({ q: form(e.target).q }); };
}

async function signInPage(params) {
  loading();
  const d = await api("/demo/personas");
  app.innerHTML = h`
    <h1>Sign in</h1>
    <p class="muted">This demo doesn't check who you are. Choose a person to sign in as.</p>
    <div class="grid two">${d.personas.map(p => h`
      <div class="card persona">
        <h3>${p.name}</h3>
        <p>${p.story}</p>
        <div><button data-p="${p.person_id}">Sign in as ${p.name.split(" ")[0]}</button></div>
      </div>`)}</div>
    <h2>Software</h2>
    <p>Bookkeepers and filing software sign in to the filing API with their own ID and secret. They can file only
      what a business owner has allowed. AI agents sign in the same way, through the MCP server in
      <code>agents/absaroka_mcp.py</code>, and follow the same permissions. See <code>clients/mercer_bookkeeping.py</code>
      and the <a href="/docs">API reference</a>.</p>
    <table><tr><th>Client</th><th>client_id</th><th>Demo secret</th></tr>
      ${d.clients.map(c => h`<tr><td>${c.name}${c.kind === "agent" ? " (AI agent)" : ""}<div class="small muted">${c.description}</div></td><td><code>${c.client_id}</code></td><td><code>${c.client_secret}</code></td></tr>`)}
    </table>`;
  app.querySelectorAll("button[data-p]").forEach(b => b.onclick = async () => {
    await signIn(b.dataset.p);
    if (typeof guideSignedIn === "function") guideSignedIn(state.me.name);
    location.hash = params.next || "#/mine";
  });
}

async function searchPage(params) {
  const q = params.q || "", status = params.status || "", place = params.place || "";
  app.innerHTML = h`
    <h1>Find a business</h1>
    <form id="s" class="row">
      <input name="q" value="${q}" aria-label="Business name or ABI" placeholder="Name or ABI" style="max-width:22rem">
      <select name="status" aria-label="State status" style="max-width:15rem">
        <option value="">Any status</option>
        ${["active", "delinquent", "administratively_dissolved"].map(s => raw(`<option value="${s}" ${s === status ? "selected" : ""}>${esc(LABELS[s])}</option>`))}
      </select>
      <input name="place" value="${place}" aria-label="City or place" placeholder="City or place" style="max-width:14rem">
      <button>Search</button>
    </form>
    <div id="results"><p class="loading">Searching…</p></div>`;
  document.getElementById("s").onsubmit = e => { e.preventDefault(); location.hash = "#/search" + qs(form(e.target)); };
  try {
    let placeId = place;
    if (place && !/^[a-z0-9-]+$/.test(place)) {
      const pl = await api("/places" + qs({ q: place, limit: 1 }));
      placeId = pl.results[0] ? pl.results[0].place_id : place;
    }
    const r = await api("/businesses" + qs({ q, status, place: placeId.toLowerCase().replace(/\s+/g, "-"), limit: 50 }));
    if (!document.getElementById("results")) return;       // the visitor moved to another page while this loaded
    document.getElementById("results").innerHTML = r.results.length ? h`
      <p class="muted small">${r.total.toLocaleString()} match${r.total === 1 ? "" : "es"}${r.total > r.results.length ? `, showing ${r.results.length}` : ""}.</p>
      <div class="card" style="padding:0"><table>
        <tr><th>Business</th><th>ABI</th><th>Type</th><th>Location</th><th>State status</th></tr>
        ${r.results.map(b => h`<tr>
          <td><a href="#/business/${b.abi}">${b.name}</a></td><td class="mono">${b.abi}</td><td>${b.type_label}</td>
          <td>${b.place}<div class="small muted">${b.county}</div></td><td>${badge(b.status)}</td></tr>`)}
      </table></div>` : `<p class="empty">No business matches.</p>`;
  } catch (e) { if (document.getElementById("results")) document.getElementById("results").innerHTML = errorBox(e); }
}

function addr(a) { return a ? `${a.line1}, ${a.place}, ${a.state || "AB"} ${a.zip}` : ""; }

async function businessPage(params, abi) {
  loading();
  const d = await api(`/businesses/${abi}`);
  const e = d.entity, s = e.standing || {};
  const local = d.local_registrations;
  app.innerHTML = h`
    <p class="small"><a href="#/search">Find a business</a></p>
    <div class="spread"><h1>${e.name}</h1><div>${badge(e.status)}</div></div>
    <p class="muted">ABI <span class="mono">${e.abi}</span> · ${e.type_label} · ${e.place}, ${e.county}</p>
    ${d.viewer_can_file ? raw(h`<p><a href="#/due/${abi}">See everything due for this business</a> ·
      <a href="#/access/${abi}">Who can file for it</a></p>`) : ""}
    <div class="grid two">
      <div class="card">
        <h2>State registration</h2>
        <p class="small muted">From the ${e.authority}</p>
        <dl class="facts">
          <dt>Status</dt><dd>${badge(e.status)}</dd>
          <dt>Formed</dt><dd>${e.formed_on}</dd>
          <dt>Principal office</dt><dd>${addr(e.principal_address)}</dd>
          <dt>Registered agent</dt><dd>${e.registered_agent ? e.registered_agent.name : ""}<div class="small muted">${addr(e.registered_agent)}</div></dd>
          <dt>${e.governors.length > 1 ? "Governors" : "Governor"}</dt><dd>${e.governors.map(g => `${g.name} (${g.role})`).join(", ")}</dd>
          <dt>Activity</dt><dd>${e.activity ? e.activity.description : ""}</dd>
          ${s.overdue_reports && s.overdue_reports.length ? raw(h`<dt>Overdue reports</dt><dd>${s.overdue_reports.map(r => `${r.year} (due ${r.due})`).join(", ")}</dd>`) : ""}
          ${s.next_report ? raw(h`<dt>Next annual report</dt><dd>${s.next_report.year}, due ${s.next_report.due}</dd>`) : ""}
          ${s.dissolved_on ? raw(h`<dt>Dissolved</dt><dd>${s.dissolved_on}; can be reinstated until ${s.reinstate_by}</dd>`) : ""}
        </dl>
      </div>
      <div class="card">
        <h2>Local registrations</h2>
        <p class="small muted">From each local government on the exchange. Local license status is separate from state status.</p>
        ${local.length ? raw(local.map(l => h`
          <div style="margin:.6rem 0">
            <div class="spread"><strong>${l.license}</strong>${badge(l.status)}</div>
            <div class="small">${l.authority} · <span class="mono">${l.license_no}</span></div>
            <div class="small muted">${l.location}${l.expires_on ? ` · expires ${l.expires_on}` : ""}</div>
          </div>`).join("")) : raw(`<p class="empty">None on the exchange.</p>`)}
        ${d.local_authority && d.local_authority.on_exchange === false ? raw(h`<div class="notice small">${d.local_authority.message}</div>`) : ""}
        <h2>Tax registration</h2>
        <p class="small muted">From the Absaroka Department of Revenue</p>
        ${d.tax ? (d.tax.note ? raw(h`<p>${d.tax.registered ? d.tax.accounts.join(", ") : "No tax accounts."}</p><p class="small muted">${d.tax.note}</p>`)
          : raw(h`<table>${d.tax.accounts.map(a => h`<tr><td>${a.label}<div class="small muted mono">${a.account_id}</div></td>
              <td>${badge(a.standing)}${a.missing_returns.length ? raw(h`<div class="small">${a.missing_returns.length} return(s) missing</div>`) : ""}</td></tr>`)}</table>`))
          : raw(`<p class="error">The Department of Revenue did not answer.</p>`)}
      </div>
    </div>
    <div class="card">
      <h2>History</h2>
      <table><tr><th>Date</th><th>Event</th><th>Fee</th></tr>
        ${e.history.map(x => h`<tr><td>${x.date}</td><td>${x.event}</td><td>${x.fee || ""}</td></tr>`)}
        ${local.flatMap(l => (l.events || []).map(x => h`<tr><td>${x.on_date}</td><td>${l.authority}: ${x.event}</td><td>${x.fee_cents != null ? "$" + (x.fee_cents / 100).toFixed(2) : ""}</td></tr>`))}
      </table>
    </div>
    ${sourcesBox(d.sources, d.correlation)}`;
}

function sourcesBox(sources, correlation) {
  return h`<details class="card small"><summary>Where this came from</summary>
    <table>${sources.map(s => h`<tr><td>${s.authority || ""}</td><td class="mono">${s.service}</td><td>${s.ok ? badge("approved") : badge("failed")}</td></tr>`)}</table>
    ${correlation ? raw(h`<p>Tracking number <a class="mono" href="#/exchange?txn=${correlation}">${correlation}</a></p>`) : ""}
  </details>`;
}

// --- Start a business: the common application -------------------------------------------

const ENTITY_TYPES = { llc: "Limited liability company", corporation: "Corporation", nonprofit: "Nonprofit corporation",
  lp: "Limited partnership", trade_name: "Trade name (sole proprietor)" };

function emptyDraft() {
  return { step: 1, place: null, entity_type: "llc", activity: "retail",
    business: { legal_name: "", principal_address: { line1: "", place_id: "", zip: "" },
      registered_agent: { name: "", line1: "", place_id: "", zip: "" }, governors: [], activity: { code: "retail", description: "" },
      contact: { email: "", phone: "" }, employees: 0, sells_taxable: false, entity_type: "llc" },
    local_fields: {}, requirements: null };
}

async function startPage() {
  if (!state.me) return needSignIn("#/start");
  if (!state.draft) { state.draft = emptyDraft(); saveDraft(); }
  const d = state.draft;
  const steps = ["Where and what", "What you need", "Your business", "Review and send"];
  const head = h`<h1>Start a business</h1><ol class="steps">${steps.map((s, i) =>
    raw(`<li class="${i + 1 === d.step ? "on" : i + 1 < d.step ? "done" : ""}">${i + 1}. ${esc(s)}</li>`))}</ol>`;
  if (d.step === 1) return startWhere(head);
  if (d.step === 2) return startNeeds(head);
  if (d.step === 3) return startDetails(head);
  return startReview(head);
}

async function startWhere(head) {
  const d = state.draft;
  const acts = (await api("/activities")).activities;
  app.innerHTML = h`${head}
    <form id="f" class="card">
      <label for="place">Where will the business be located?<span class="hint">The city or unincorporated place, or the address's ZIP+4. Many places share a ZIP code; a ZIP+4 names one place.</span></label>
      <input id="place" name="place_q" list="placelist" autocomplete="off" value="${d.place ? d.place.name : ""}" placeholder="Place name, ZIP or ZIP+4">
      <datalist id="placelist"></datalist>
      <p id="placeinfo" class="small muted">${d.place ? `${d.place.name}, ${d.place.county}` : ""}</p>
      <label for="et">Kind of business</label>
      <select id="et" name="entity_type">${Object.entries(ENTITY_TYPES).map(([k, v]) => raw(`<option value="${k}" ${k === d.entity_type ? "selected" : ""}>${esc(v)}</option>`))}</select>
      <label for="act">Main activity</label>
      <select id="act" name="activity">${Object.entries(acts).map(([k, v]) => raw(`<option value="${k}" ${k === d.activity ? "selected" : ""}>${esc(v)}</option>`))}</select>
      <p style="margin-top:1rem"><button>Continue</button> <button type="button" class="link" id="reset">Start over</button></p>
    </form>`;
  let found = [];
  const input = document.getElementById("place");
  input.oninput = async () => {
    if (/^\d{5}-?\d{4}$/.test(input.value.trim())) {
      try {
        const a = await api("/addresses/resolve" + qs({ zip: input.value.trim() }));
        document.getElementById("placeinfo").textContent = `ZIP+4 ${input.value.trim()} is in ${a.place.name}, ${a.county.name}. Local license: ${a.local_authority.name}${a.local_authority.on_exchange ? "" : " (not on the exchange)"}.`;
      } catch (e) { document.getElementById("placeinfo").innerHTML = `<span class="error">${esc(e.message)}</span>`; }
      return;
    }
    const r = await api("/places" + qs({ q: input.value, limit: 12 }));
    found = r.results;
    document.getElementById("placelist").innerHTML = found.map(p => `<option value="${esc(p.name)}">${esc(p.county)} · ${esc(p.zips.join(", "))}</option>`).join("");
    const exact = found.find(p => p.name.toLowerCase() === input.value.toLowerCase());
    document.getElementById("placeinfo").textContent = exact ? `${exact.name}, ${exact.county} (${exact.type})` : "";
  };
  document.getElementById("reset").onclick = () => { state.draft = emptyDraft(); saveDraft(); startPage(); };
  document.getElementById("f").onsubmit = async e => {
    e.preventDefault();
    const v = form(e.target);
    const zip4 = /^\d{5}-?\d{4}$/.test(v.place_q.trim()) ? v.place_q.trim().replace(/^(\d{5})-?(\d{4})$/, "$1-$2") : null;
    let p = zip4 ? null : found.find(p => p.name.toLowerCase() === v.place_q.toLowerCase());
    if (!p && d.place && d.place.name === v.place_q) p = d.place;
    if (!p) {
      const r = await api("/places" + qs({ q: v.place_q, limit: 1 }));
      p = r.results[0];
    }
    if (!p) { document.getElementById("placeinfo").innerHTML = `<span class="error">Choose a place from the list.</span>`; return; }
    Object.assign(d, { place: p, entity_type: v.entity_type, activity: v.activity, step: 2 });
    d.business.entity_type = v.entity_type;
    d.business.activity = { code: v.activity, description: acts[v.activity] };
    d.business.principal_address.place_id = p.place_id;
    if (zip4) d.business.principal_address.zip = zip4;
    else if (!d.business.principal_address.zip || !p.zips.includes(d.business.principal_address.zip.slice(0, 5))) d.business.principal_address.zip = p.zips[0];
    d.requirements = await api("/requirements/new" + qs({ place_id: p.place_id, entity_type: v.entity_type, activity: v.activity }));
    saveDraft(); startPage();
  };
}

function feeList(a) {
  if (a.fee) return a.fee;
  if (!a.fees) return "";
  return a.fees.map(f => Object.entries(f).map(([k, v]) => k === "fee" ? v : `${k.replace(/_/g, " ")} ${v ?? "more"}`).join(": ")).join("; ");
}

function startNeeds(head) {
  const d = state.draft, r = d.requirements;
  app.innerHTML = h`${head}
    <p>A ${ENTITY_TYPES[d.entity_type].toLowerCase()} in <strong>${r.place.name}</strong> (${r.place.county}) deals with
      these authorities. You fill in one application and the portal sends each its part.</p>
    <ul class="parts">${r.authorities.map(a => h`<li>
      <div class="spread"><strong>${a.authority}</strong><span class="small mono muted">${a.service}</span></div>
      <div>${a.what}</div>
      <div class="small muted">Fee: ${feeList(a)}${a.term ? ` · Term: ${a.term}` : ""}</div>
      ${a.review ? raw(h`<div class="notice warn small">${a.review}</div>`) : ""}
      ${Array.isArray(a.fields) && a.fields.length ? raw(h`<div class="small">Extra questions: ${a.fields.map(f => f.label).join("; ")}</div>`) : ""}
    </li>`)}
    ${r.local_not_on_exchange ? raw(h`<li><div class="spread"><strong>${r.local_not_on_exchange.authority}</strong>${badge("not_available")}</div>
      <div class="small">${r.local_not_on_exchange.message}</div></li>`) : ""}
    </ul>
    <p class="small muted">This demo shows fees but doesn't collect payment.</p>
    <p><button class="secondary" id="back">Back</button> <button id="next">Continue</button></p>`;
  document.getElementById("back").onclick = () => { d.step = 1; saveDraft(); startPage(); };
  document.getElementById("next").onclick = () => { d.step = 3; saveDraft(); startPage(); };
}

function localAuthority(r) { return r.authorities.find(a => a.transaction === "license.apply"); }

function fieldInput(f, value) {
  const id = "lf_" + f.id;
  if (f.type === "boolean") {
    return h`<fieldset><legend>${f.label}${f.required ? "" : " (optional)"}</legend>
      <label class="inline"><input type="radio" name="${id}" value="true" ${value === true ? "checked" : ""} ${f.required ? "required" : ""}> Yes</label>
      <label class="inline"><input type="radio" name="${id}" value="false" ${value === false ? "checked" : ""}> No</label></fieldset>`;
  }
  return h`<label for="${id}">${f.label}${f.required ? "" : " (optional)"}</label>
    <input id="${id}" name="${id}" type="${f.type === "integer" ? "number" : "text"}" ${f.type === "integer" ? "min=0" : ""} value="${value ?? ""}" ${f.required ? "required" : ""}>`;
}
function readField(f, v) {
  const x = v["lf_" + f.id];
  if (x === undefined || x === "") return undefined;
  if (f.type === "boolean") return x === "true";
  if (f.type === "integer") return parseInt(x, 10);
  return x;
}

function startDetails(head) {
  const d = state.draft, b = d.business, r = d.requirements, local = localAuthority(r);
  const me = state.me;
  if (!b.governors.length) b.governors = [{ name: me.name, role: d.entity_type === "corporation" ? "director" : "member", person_id: me.actor.replace("person:", "") }];
  if (!b.registered_agent.name) b.registered_agent.name = me.name;
  app.innerHTML = h`${head}
    <form id="f">
      <div class="card">
        <h2>The business</h2>
        <label for="ln">Legal name<span class="hint">Include LLC, Inc., Corp. or a similar ending where the law requires one.</span></label>
        <input id="ln" name="legal_name" required value="${b.legal_name}">
        <label for="l1">Street address in ${d.place.name}</label>
        <input id="l1" name="line1" required value="${b.principal_address.line1}">
        <label for="zip">ZIP+4<span class="hint">${d.place.name} uses ${Object.entries(d.place.zip4 || {}).map(([z, r]) => `${z}-${r[0]} to ${z}-${r[1]}`).join(", ")}. A five-digit ZIP also works.</span></label>
        <input id="zip" name="zip" required pattern="\\d{5}(-\\d{4})?" value="${b.principal_address.zip}" style="max-width:10rem">
        <label for="em">Contact email</label><input id="em" name="email" type="email" value="${b.contact.email || ""}">
      </div>
      <div class="card">
        <h2>People</h2>
        <label for="gov">${d.entity_type === "corporation" ? "Director" : "Member or manager"}</label>
        <input id="gov" name="governor" required value="${b.governors[0].name}">
        <p class="small muted">The state records the people you name here as the business's owners or managers. That lets them file for it later.</p>
        <label for="ra">Registered agent</label><input id="ra" name="agent" required value="${b.registered_agent.name}">
        <label class="inline"><input type="checkbox" name="agent_same" ${!b.registered_agent.line1 || b.registered_agent.line1 === b.principal_address.line1 ? "checked" : ""}> The agent's address is the business address</label>
      </div>
      <div class="card">
        <h2>Taxes</h2>
        <p class="small muted">The Department of Revenue uses your answers to decide which tax accounts to open.</p>
        <fieldset><legend>Will the business sell goods or services subject to sales tax?</legend>
          <label class="inline"><input type="radio" name="sells_taxable" value="true" ${b.sells_taxable ? "checked" : ""}> Yes</label>
          <label class="inline"><input type="radio" name="sells_taxable" value="false" ${!b.sells_taxable ? "checked" : ""}> No</label></fieldset>
        <label for="emp">Employees in Absaroka</label><input id="emp" name="employees" type="number" min="0" value="${b.employees}">
      </div>
      ${local ? raw(h`<div class="card">
        <h2>${local.authority}</h2>
        <p class="small muted">${local.what}. These questions are the ${local.authority}'s own; it decides on its part of the application.</p>
        ${local.fields.map(f => raw(fieldInput(f, d.local_fields[f.id] ?? (f.id === "employees_in_city" ? b.employees : undefined))))}
      </div>`) : ""}
      <p><button type="button" class="secondary" id="back">Back</button> <button>Review</button></p>
    </form>`;
  document.getElementById("back").onclick = () => { d.step = 2; saveDraft(); startPage(); };
  document.getElementById("f").onsubmit = e => {
    e.preventDefault();
    const v = form(e.target);
    b.legal_name = v.legal_name.trim();
    Object.assign(b.principal_address, { line1: v.line1.trim(), zip: v.zip, place_id: d.place.place_id });
    b.contact = { email: v.email || null };
    b.governors[0].name = v.governor.trim();
    b.registered_agent = { name: v.agent.trim(), line1: v.agent_same ? b.principal_address.line1 : (b.registered_agent.line1 || b.principal_address.line1),
      place_id: d.place.place_id, zip: v.zip };
    b.sells_taxable = v.sells_taxable === "true";
    b.employees = parseInt(v.employees || "0", 10);
    if (local) local.fields.forEach(f => { const x = readField(f, v); if (x !== undefined) d.local_fields[f.id] = x; else delete d.local_fields[f.id]; });
    d.step = 4; saveDraft(); startPage();
  };
}

function startReview(head) {
  const d = state.draft, b = d.business, r = d.requirements;
  app.innerHTML = h`${head}
    <div class="card">
      <h2>${b.legal_name}</h2>
      <dl class="facts">
        <dt>Kind</dt><dd>${ENTITY_TYPES[d.entity_type]}</dd>
        <dt>Address</dt><dd>${b.principal_address.line1}, ${d.place.name}, AB ${b.principal_address.zip}</dd>
        <dt>Governor</dt><dd>${b.governors[0].name}</dd>
        <dt>Registered agent</dt><dd>${b.registered_agent.name}</dd>
        <dt>Activity</dt><dd>${b.activity.description}</dd>
        <dt>Sells taxable goods</dt><dd>${b.sells_taxable ? "Yes" : "No"}</dd>
        <dt>Employees</dt><dd>${b.employees}</dd>
        ${Object.entries(d.local_fields).map(([k, v]) => raw(h`<dt>${k.replace(/_/g, " ")}</dt><dd>${typeof v === "boolean" ? (v ? "Yes" : "No") : v}</dd>`))}
      </dl>
    </div>
    <p>When you send this application, it goes to:</p>
    <ul>${r.authorities.map(a => h`<li>${a.authority}: ${a.what}</li>`)}</ul>
    <div id="out"></div>
    <p><button class="secondary" id="back">Back</button> <button id="send">Send application</button></p>`;
  document.getElementById("back").onclick = () => { d.step = 3; saveDraft(); startPage(); };
  document.getElementById("send").onclick = async ev => {
    ev.target.disabled = true; ev.target.textContent = "Sending…";
    try {
      const res = await api("/applications", { body: { business: b, local_fields: d.local_fields, submit: true } });
      state.draft = null; saveDraft();
      location.hash = `#/application/${res.application_id}`;
    } catch (e) {
      document.getElementById("out").innerHTML = errorBox(e);
      ev.target.disabled = false; ev.target.textContent = "Send application";
    }
  };
}

// --- Applications and filings -------------------------------------------------------------

function receiptBlock(p) {
  const rc = p.receipt || {};
  const msgs = rc.messages || [];
  const next = rc.next_steps || [];
  return h`<li>
    <div class="spread"><strong>${p.authority}</strong>${badge(p.status)}</div>
    <div class="small muted">${p.title || p.action}${rc.receipt_id ? raw(h` · receipt <span class="mono">${rc.receipt_id}</span>`) : ""}${rc.fee && rc.fee.cents ? ` · fee ${rc.fee.display}` : ""}</div>
    ${msgs.length ? raw(h`<ul>${msgs.map(m => h`<li>${typeof m === "string" ? m : JSON.stringify(m)}</li>`)}</ul>`) : ""}
    ${next.length ? raw(h`<div class="small"><strong>Next:</strong> ${next.join(" ")}</div>`) : ""}
  </li>`;
}

async function applicationPage(params, id) {
  if (!state.me) return needSignIn(location.hash);
  loading();
  const a = await api(`/applications/${id}`);
  const fixable = a.kind === "registration" && a.parts.some(p => ["requires_action", "rejected", "failed"].includes(p.status));
  const nameProblem = a.parts.some(p => p.part === "sos" && ["rejected", "requires_action"].includes(p.status));
  app.innerHTML = h`
    <p class="small"><a href="#/mine">My businesses</a></p>
    <div class="spread"><h1>${a.kind === "registration" ? a.business.legal_name : `${LABELS[a.kind] || a.kind[0].toUpperCase() + a.kind.slice(1)} for ${a.abi}`}</h1>${badge(a.status)}</div>
    <p class="muted">${a.kind === "registration" ? "Business registration" : a.kind[0].toUpperCase() + a.kind.slice(1)} · <span class="mono">${a.application_id}</span> · started ${a.created_at.slice(0, 16).replace("T", " ")}</p>
    ${a.abi ? raw(h`<div class="notice ok">Absaroka Business Identifier <strong class="mono">${a.abi}</strong>. <a href="#/business/${a.abi}">View the business</a> · <a href="#/due/${a.abi}">What's due</a></div>`) : ""}
    <ul class="parts">${a.parts.map(receiptBlock)}</ul>
    <p>Fees: ${a.fees.total} <span class="small muted">(not collected)</span></p>
    ${fixable ? raw(h`<div class="card"><h2>Fix and send again</h2>
      <p class="small muted">We won't send again any part that is already approved or waiting for a decision.</p>
      <form id="fix">${nameProblem ? raw(h`<label for="nn">Business name</label><input id="nn" name="legal_name" value="${a.business.legal_name}">`) : ""}
        <p><button>Send again</button></p></form><div id="out"></div></div>`) : ""}
    <p class="small">Tracking number <a class="mono" href="#/exchange?txn=${a.correlation}">${a.correlation}</a>. Follow it to see every message this application sent.</p>`;
  const fix = document.getElementById("fix");
  if (fix) fix.onsubmit = async e => {
    e.preventDefault();
    const v = form(e.target);
    try {
      await api(`/applications/${id}/resubmit`, { body: { business: v.legal_name ? { legal_name: v.legal_name } : null } });
      applicationPage(params, id);
    } catch (err) { document.getElementById("out").innerHTML = errorBox(err); }
  };
}

async function minePage() {
  if (!state.me) return needSignIn("#/mine");
  loading();
  const [me, act] = await Promise.all([api("/me"), api("/activity")]);
  app.innerHTML = h`
    <h1>My businesses</h1>
    ${me.businesses && me.businesses.length ? raw(h`<div class="grid two">${me.businesses.map(b => h`
      <div class="card">
        <div class="spread"><h3><a href="#/business/${b.abi}">${b.name}</a></h3>${badge(b.status)}</div>
        <p class="small muted mono">${b.abi} · ${b.place}</p>
        <p><a class="button" href="#/due/${b.abi}">What's due</a> <a class="button secondary" href="#/access/${b.abi}">Who can file</a></p>
      </div>`)}</div>`) : raw(`<p class="empty">No businesses yet. <a href="#/start">Start one.</a></p>`)}
    <h2>Applications and filings</h2>
    ${act.results.length ? raw(h`<div class="card" style="padding:0"><table>
      <tr><th>What</th><th>Started</th><th>Status</th></tr>
      ${act.results.map(a => h`<tr><td><a href="#/application/${a.application_id}">${a.kind === "registration" ? a.business.legal_name : `${a.kind} · ${a.abi}`}</a>
        <div class="small muted">${a.actor === state.me.actor ? "by you" : `by ${a.actor}`}</div></td>
        <td>${a.created_at.slice(0, 10)}</td><td>${badge(a.status)}</td></tr>`)}
    </table></div>`) : raw(`<p class="empty">Nothing yet.</p>`)}`;
}

// --- What's due: renewal and reinstatement --------------------------------------------------

async function duePage(params, abi) {
  if (!state.me) return needSignIn(location.hash);
  loading();
  const d = await api(`/businesses/${abi}/requirements`);
  const biz = await api(`/businesses/${abi}`);
  const items = d.requirements;
  const actionable = items.filter(i => i.action);
  const reinstating = items.some(i => i.id === "sos.reinstatement");
  app.innerHTML = h`
    <p class="small"><a href="#/business/${abi}">${d.name}</a></p>
    <h1>What's due for ${d.name}</h1>
    <div class="grid three">
      <div class="card"><div class="small muted">State status (Secretary of State)</div><div>${badge(d.state_status)}</div></div>
      <div class="card"><div class="small muted">Tax standing (Department of Revenue)</div><div>${biz.tax && biz.tax.standing ? badge(biz.tax.standing) : "—"}</div></div>
      <div class="card"><div class="small muted">Local license</div><div>${biz.local_registrations.length ? raw(biz.local_registrations.map(l => show(badge(l.status)) + ` <span class="small">${esc(l.authority)}</span>`).join("<br>")) : "—"}</div></div>
    </div>
    ${actionable.length ? raw(h`<form id="f">
      ${reinstating ? raw(h`<div class="notice warn">The state dissolved this business. Reinstating it brings the business back. We file the
        other items below at the same time.</div>`) : ""}
      ${actionable.map(i => raw(dueItem(i)))}
      <div class="card">
        <h2>Business information</h2>
        <p class="small muted">Check this once. We send it to each agency in this filing that keeps a copy.</p>
        <dl class="facts"><dt>Principal office</dt><dd>${addr(biz.entity.principal_address)}</dd>
          <dt>Registered agent</dt><dd>${biz.entity.registered_agent.name}, ${addr(biz.entity.registered_agent)}</dd></dl>
        <label class="inline"><input type="checkbox" name="agent_ok" checked> The registered agent is still correct</label>
        <label for="ce">New contact email (optional)</label><input id="ce" name="email" type="email">
      </div>
      <p>Total fees: <strong id="total">${d.total_fees}</strong> <span class="small muted">(not collected)</span></p>
      <p><button>File selected items</button></p>
      <div id="out"></div>
    </form>`) : raw(`<div class="notice ok">Nothing is due. Every agency on the exchange says this business is up to date.</div>`)}
    ${items.filter(i => !i.action).map(i => raw(h`<div class="notice small"><strong>${i.authority}:</strong> ${i.title}. ${i.detail || ""}</div>`))}
    ${sourcesBox(d.sources, d.correlation)}`;
  const f = document.getElementById("f");
  if (!f) return;
  f.onsubmit = async e => {
    e.preventDefault();
    const v = new FormData(f);
    const chosen = actionable.filter(i => v.get("pick_" + i.id));
    const answers = {};
    chosen.forEach(i => {
      if (i.periods) answers[i.id] = { tax_cents: Object.fromEntries(i.periods.map(p => [p, Math.round(parseFloat(v.get(`tax_${i.id}_${p}`) || "0") * 100)])) };
      if (Array.isArray(i.fields) && i.fields.length && typeof i.fields[0] === "object") {
        const vals = Object.fromEntries(v.entries());
        answers[i.id] = { fields: Object.fromEntries(i.fields.map(fl => [fl.id, readField(fl, vals)]).filter(([, x]) => x !== undefined)) };
      }
    });
    const body = { items: chosen.map(i => i.id), answers, registered_agent_confirmed: !!v.get("agent_ok"), updates: {} };
    if (v.get("email")) body.updates.contact = { email: v.get("email") };
    const btn = f.querySelector("button"); btn.disabled = true; btn.textContent = "Filing…";
    try {
      const r = await api(`/businesses/${abi}/filings`, { body });
      location.hash = `#/application/${r.application_id}`;
    } catch (err) {
      document.getElementById("out").innerHTML = errorBox(err);
      btn.disabled = false; btn.textContent = "File selected items";
    }
  };
}

function dueItem(i) {
  const id = i.id;
  let extra = "";
  if (i.periods) {
    extra = h`<div class="row small">${i.periods.map(p => h`<label class="inline">${p} tax due $<input name="tax_${id}_${p}" type="number" min="0" step="0.01" value="0" style="width:7rem"></label>`)}</div>`;
  } else if (Array.isArray(i.fields) && i.fields.length && typeof i.fields[0] === "object") {
    extra = i.fields.map(f => fieldInput(f, undefined)).join("");
  }
  return h`<div class="card">
    <div class="spread"><label class="inline" style="font-weight:700"><input type="checkbox" name="pick_${id}" checked> ${i.title}</label><span>${i.fee || ""}</span></div>
    <div class="small muted">${i.authority}</div>
    <p class="small">${i.detail || ""}</p>
    ${raw(extra)}
  </div>`;
}

// --- Access: grants to software ---------------------------------------------------------------

async function accessPage(params, abi) {
  if (!state.me) return needSignIn(location.hash);
  loading();
  const principal = `business:${abi}`;
  const [g, clients, actions, biz] = await Promise.all([
    api("/grants" + qs({ principal })), api("/clients"), api("/actions"), api(`/businesses/${abi}`)]);
  app.innerHTML = h`
    <p class="small"><a href="#/business/${abi}">${biz.entity.name}</a></p>
    <h1>Who can file for ${biz.entity.name}</h1>
    <p class="lead">Owners and managers on the Secretary of State's record can always file. Bookkeepers and software can
      file only what you allow, until the permission ends or you take it back. Each agency checks the permission
      itself before it accepts a filing.</p>
    <div class="card" style="padding:0"><table>
      <tr><th>Who</th><th>May</th><th>Until</th><th></th></tr>
      ${g.grants.length ? g.grants.map(x => h`<tr>
        <td>${x.actor_name || x.actor}<div class="small muted mono">${x.grant_id}</div></td>
        <td class="small">${x.actions.map(a => actions.actions[a] || a).join("; ")}</td>
        <td>${x.active ? x.expires_on : badge(x.revoked_at ? "rejected" : "expired")}${x.revoked_at ? raw(`<div class="small muted">revoked</div>`) : ""}</td>
        <td>${x.active ? raw(`<button class="secondary" data-revoke="${esc(x.grant_id)}">Revoke</button>`) : ""}</td></tr>`)
        : raw(`<tr><td colspan="4" class="empty">No grants.</td></tr>`)}
    </table></div>
    <form id="f" class="card">
      <h2>Authorize software</h2>
      <label for="c">Service</label>
      <select id="c" name="client_id">${clients.clients.map(c => raw(`<option value="${esc(c.client_id)}">${esc(c.name)}${c.kind === "agent" ? " (AI agent)" : ""}</option>`))}</select>
      <fieldset><legend>It may</legend>
        ${Object.entries(actions.actions).filter(([a]) => a !== "business.form").map(([a, label]) =>
          raw(h`<label class="inline" style="display:flex"><input type="checkbox" name="a" value="${a}" ${["requirements.read", "annual_report.file", "tax.returns.file", "license.renew"].includes(a) ? "checked" : ""}> ${label}</label>`))}
      </fieldset>
      <label for="days">For how many days</label><input id="days" name="days" type="number" min="1" max="1095" value="365" style="max-width:8rem">
      <p><button>Grant access</button></p><div id="out"></div>
    </form>`;
  app.querySelectorAll("[data-revoke]").forEach(b => b.onclick = async () => {
    await api(`/grants/${b.dataset.revoke}/revoke`, { body: {} });
    accessPage(params, abi);
  });
  document.getElementById("f").onsubmit = async e => {
    e.preventDefault();
    const v = new FormData(e.target);
    try {
      await api("/grants", { body: { principal, client_id: v.get("client_id"), actions: v.getAll("a"), days: parseInt(v.get("days"), 10) } });
      accessPage(params, abi);
    } catch (err) { document.getElementById("out").innerHTML = errorBox(err); }
  };
}

// --- Under the hood ---------------------------------------------------------------------------

async function exchangePage(params) {
  loading();
  const x = await api("/exchange");
  const members = x.listed.filter(m => m.id);
  app.innerHTML = h`
    <h1>Under the hood</h1>
    <p class="lead">The portal is one participant on the exchange (<span class="mono">${x.instance}/GOV/SOS/PORTAL</span>).
      It holds no agency's records. It asks each agency over the exchange, and each agency checks who is acting and
      what they're allowed to do before it answers.</p>
    <p>Exchange: <strong>${x.mode === "x-road" ? "X-Road Security Servers" : "reference router"}</strong> at <span class="mono">${x.exchange_url}</span></p>
    <form id="t">
      <label for="txn">Trace a transaction</label>
      <div class="search-big"><input id="txn" name="txn" placeholder="txn-…" value="${params.txn || ""}"><button>Show messages</button></div>
    </form>
    <div id="trace"></div>
    <section class="card"><h2>Participants</h2>
      <p class="small muted">As the exchange lists them (<span class="mono">listClients</span>).</p>
      <table class="fit stack">${members.map(m => h`<tr><td class="mono small">${[m.id.member_class, m.id.member_code, m.id.subsystem_code].filter(Boolean).join("/")}</td><td class="small">${m.name}</td></tr>`)}</table>
    </section>
    <section class="card"><h2>Who may call whom</h2>
      <table class="fit stack">${x.access_rights.map(r => h`<tr><td class="mono small">${r.client}</td><td class="mono small"><span aria-hidden="true">→ </span>${r.service}</td></tr>`)}</table>
    </section>
    <section class="card"><h2>Cities and counties on the exchange</h2>
      <ul>${x.local_authorities.map(a => h`<li>${a.name}: ${(a.jurisdiction.place_ids || []).join(", ")}</li>`)}</ul>
    </section>`;
  document.getElementById("t").onsubmit = e => { e.preventDefault(); location.hash = "#/exchange" + qs({ txn: form(e.target).txn.trim() }); };
  if (params.txn) showTrace(params.txn);
}

// Long identifiers may wrap after a slash, so a wide table still fits beside the guide. They never break mid-name.
function slashes(v) { return raw(esc(v).replace(/\//g, "/<wbr>")); }

async function showTrace(txn) {
  const el = document.getElementById("trace");
  el.innerHTML = `<p class="loading">Loading…</p>`;
  const t = await api(`/transactions/${encodeURIComponent(txn)}`);
  const sent = t.events.filter(e => e.kind === "sent");
  const checks = t.events.filter(e => e.kind === "received" && e.path && e.path.endsWith("/verify"));
  el.innerHTML = t.events.length ? h`
    <div class="card">
      <h2>${sent.length} exchange call${sent.length === 1 ? "" : "s"} for <span class="mono">${txn}</span></h2>
      <p class="small muted">${checks.length} permission check${checks.length === 1 ? "" : "s"}. Each message carries the tracking number, the business or person it's about, who is acting and, when someone files for an owner, the permission they used.</p>
      <table class="trace"><tr><th>From</th><th>To</th><th>Request</th><th>Acting</th><th>Result</th></tr>
      ${sent.map(e => h`<tr data-path="${e.path}">
        <td class="mono">${slashes(e.client)}</td><td class="mono">${slashes(e.service)}</td>
        <td class="mono">${e.method} ${slashes(e.path)}<div class="muted">${e.action || ""}${e.xroad_id ? ` · X-Road-Id ${e.xroad_id.slice(0, 8)}` : ""}</div></td>
        <td class="small">${e.actor || ""}${e.grant ? raw(h`<div class="muted mono">${e.grant}</div>`) : ""}</td>
        <td>${e.response && e.response.allowed === false
          ? raw(h`<span class="badge bad">Refused</span><div class="small">${e.response.reason || ""}</div>`)
          : e.status < 300 ? raw(`<span class="badge ok">Answered</span>`) : raw(`<span class="badge bad">Error ${esc(e.status)}</span>`)} <span class="muted">${e.ms} ms</span>
          ${e.response ? raw(h`<details><summary>response</summary><pre class="json">${JSON.stringify(e.response, null, 2)}</pre></details>`) : ""}</td></tr>`)}
      </table>
    </div>` : `<p class="empty">No messages recorded for that id.</p>`;
}

const AGENCIES = { sos: "Secretary of State", dor: "Department of Revenue", city: "City of Kettle Butte", county: "Kettle Butte County", authority: "Authority register" };

async function agenciesPage(params) {
  const key = params.a || "city";
  app.innerHTML = h`<h1>Agency consoles</h1>
    <p class="lead">Each agency's own screen for its own records. Staff reach these on the agency's network, outside the
      exchange. Decisions made here show up in the portal.</p>
    <div class="row">${Object.entries(AGENCIES).map(([k, v]) => raw(`<a class="button ${k === key ? "" : "secondary"}" href="#/agencies?a=${k}">${esc(v)}</a>`))}</div>
    <div id="agency"><p class="loading">Loading…</p></div>`;
  const d = await api(`/demo/agencies/${key}`);
  const counts = d.entities_by_status || d.accounts_by_standing || d.licenses_by_status || d.registrations_by_status || {};
  const reviews = d.pending_reviews || [];
  document.getElementById("agency").innerHTML = h`
    <div class="card"><h2>${d.authority}</h2><p class="small muted">Database <span class="mono">${d.database}</span></p>
      <div class="row">${Object.entries(counts).map(([k, v]) => h`<span>${badge(k)} ${v.toLocaleString()}</span>`)}</div></div>
    <div class="card"><h2>Waiting for review</h2>
      ${reviews.length ? raw(h`<table><tr><th>Business</th><th>Reason</th><th>Since</th><th></th></tr>${reviews.map(r => h`<tr>
        <td>${r.business_name}<div class="small mono muted">${r.abi}</div></td><td class="small">${r.reason}</td><td class="small">${r.created_at.slice(0, 10)}</td>
        <td class="row"><button data-d="approve" data-r="${r.review_id}">Approve</button><button class="secondary" data-d="deny" data-r="${r.review_id}">Deny</button></td></tr>`)}</table>`)
        : raw(`<p class="empty">Nothing waiting.</p>`)}
    </div>
    ${d.legacy_sample ? raw(h`<div class="card"><h2>Legacy records</h2><p class="small muted">Records as the county's old system stores them. An adapter translates them for the exchange.</p>
      <div style="overflow:auto"><table class="small mono"><tr>${Object.keys(d.legacy_sample[0] || {}).map(k => h`<th>${k}</th>`)}</tr>
      ${d.legacy_sample.map(r => h`<tr>${Object.values(r).map(v => h`<td>${v}</td>`)}</tr>`)}</table></div></div>`) : ""}
    ${d.recent_checks ? raw(h`<div class="card"><h2>Recent permission checks</h2><table class="small"><tr><th>Asked by</th><th>Actor</th><th>Action</th><th>Principal</th><th>Answer</th></tr>
      ${d.recent_checks.map(c => h`<tr><td class="mono">${c.asked_by || ""}</td><td>${c.actor}</td><td>${c.action}</td><td class="mono">${c.principal}</td><td>${c.allowed ? badge("approved") : badge("denied")} ${c.basis}</td></tr>`)}</table></div>`) : ""}`;
  app.querySelectorAll("[data-d]").forEach(b => b.onclick = async () => {
    b.disabled = true;
    await api(`/demo/agencies/${key}/reviews/${b.dataset.r}/${b.dataset.d}`, { body: {} });
    await agenciesPage(params);
    if (typeof guideRendered === "function") guideRendered();
  });
}

// --- Router ---------------------------------------------------------------------------------

const ROUTES = [
  [/^\/?$/, home], [/^\/sign-in$/, signInPage], [/^\/search$/, searchPage], [/^\/business\/([\w-]+)$/, businessPage],
  [/^\/start$/, startPage], [/^\/application\/([\w-]+)$/, applicationPage], [/^\/mine$/, minePage],
  [/^\/due\/([\w-]+)$/, duePage], [/^\/access\/([\w-]+)$/, accessPage], [/^\/exchange$/, exchangePage],
  [/^\/agencies$/, agenciesPage], [/^\/decisions$/, () => decisionsPage()],
  [/^\/(guide|tour)$/, () => guideOpen()],          // #/tour is the guide's old address
];

let routeCount = 0;

async function route() {
  const mine = ++routeCount;               // a slow page that finishes after the visitor moved on must not report over the new one
  const [path, query] = (location.hash.slice(1) || "/").split("?");
  const params = Object.fromEntries(new URLSearchParams(query || ""));
  document.querySelectorAll(".mainnav a").forEach(a => a.classList.toggle("active", a.getAttribute("href") === "#" + path));
  const current = document.querySelector(".mainnav a.active");
  if (current) current.scrollIntoView({ block: "nearest", inline: "nearest" });   // on phones the nav scrolls sideways
  for (const [re, fn] of ROUTES) {
    const m = path.match(re);
    if (m) {
      try { await fn(params, ...m.slice(1)); } catch (e) {
        if (mine !== routeCount) return;
        if (e.status === 401) { signOut(); return; }
        fail(e);
      }
      if (mine !== routeCount) return;
      app.focus({ preventScroll: true });
      window.scrollTo(0, 0);
      if (typeof guideRendered === "function") guideRendered();
      return;
    }
  }
  app.innerHTML = `<h1>Not found</h1><p><a href="#/">Home</a></p>`;
}

window.addEventListener("hashchange", route);
renderWho();
document.addEventListener("DOMContentLoaded", route);   // after guide.js has loaded
