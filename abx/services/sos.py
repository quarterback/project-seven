"""Absaroka Secretary of State: the business entity registry.

Authoritative for: whether a business exists, its legal name, type, registered agent,
governors, annual reports and standing (active, delinquent or administratively
dissolved). Knows nothing about taxes or local licenses.

Exchange API (mounted at /x/registry, reached as GOV/SOS/REGISTRY/registry).
"""
import calendar
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ..common import (COUNTIES, PLACES, Context, Exchange, ExchangeError, Store, make_abi, money, new_id, now_iso,
                      receipt, receiving_middleware, today, valid_abi, verify_authority)

RULES = json.loads((Path(__file__).resolve().parent.parent / "rules" / "sos.json").read_text())
AUTHORITY_NAME = RULES["authority"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS entities (
  abi TEXT PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL, type TEXT NOT NULL,
  formed_on TEXT NOT NULL, place_id TEXT NOT NULL, county_id TEXT NOT NULL, line1 TEXT NOT NULL, zip TEXT NOT NULL,
  agent_name TEXT NOT NULL, agent_line1 TEXT NOT NULL, agent_place_id TEXT NOT NULL, agent_zip TEXT NOT NULL,
  activity_code TEXT, activity_description TEXT, email TEXT, phone TEXT,
  reinstated_on TEXT
);
CREATE INDEX IF NOT EXISTS entities_name_key ON entities(name_key);
CREATE INDEX IF NOT EXISTS entities_place ON entities(place_id);
CREATE TABLE IF NOT EXISTS governors (
  abi TEXT NOT NULL, person_id TEXT, name TEXT NOT NULL, role TEXT NOT NULL, email TEXT
);
CREATE INDEX IF NOT EXISTS governors_abi ON governors(abi);
CREATE INDEX IF NOT EXISTS governors_person ON governors(person_id);
CREATE TABLE IF NOT EXISTS annual_reports (
  abi TEXT NOT NULL, year INTEGER NOT NULL, filed_on TEXT NOT NULL, PRIMARY KEY (abi, year)
);
CREATE TABLE IF NOT EXISTS filings (
  filing_id TEXT PRIMARY KEY, abi TEXT NOT NULL, kind TEXT NOT NULL, filed_on TEXT NOT NULL, fee_cents INTEGER NOT NULL,
  summary TEXT NOT NULL, correlation TEXT, actor TEXT, grant_id TEXT, received_at TEXT
);
CREATE INDEX IF NOT EXISTS filings_abi ON filings(abi);
"""

store = Store("sos", SCHEMA)
exchange = Exchange("sos", "GOV/SOS/REGISTRY")
app = FastAPI(title="Absaroka Secretary of State — business registry", version="0.1")
receiving_middleware(app, "sos")

DESIGNATORS = r"\b(llc|l l c|inc|incorporated|corp|corporation|co|company|limited liability company|limited partnership|lp|l p|ltd|limited|the)\b"


def name_key(name):
    key = re.sub(r"[^a-z0-9 ]+", " ", name.lower().replace("&", " and "))
    key = re.sub(DESIGNATORS, " ", key)
    return re.sub(r"\s+", "", key)


# --- Standing ------------------------------------------------------------------------

def due_date(month, year):
    return date(year, month, calendar.monthrange(year, month)[1])


def standing(entity, filed_years, on=None):
    """Derive standing from the formation date and the annual reports on file."""
    on = on or today()
    formed = date.fromisoformat(entity["formed_on"])
    month = formed.month
    overdue, upcoming = [], None
    year = formed.year + 1
    while True:
        due = due_date(month, year)
        if year not in filed_years:
            if due < on:
                overdue.append({"year": year, "due": due.isoformat()})
            else:
                upcoming = {"year": year, "due": due.isoformat(),
                            "window_opens": (due - timedelta(days=RULES["annual_report"]["window_days"])).isoformat()}
                break
        elif due >= on:
            # Already filed ahead; keep looking for the next unfiled year.
            pass
        year += 1
        if year > on.year + 2:
            break
    status, dissolved_on, reinstate_by = "active", None, None
    if overdue:
        first_due = date.fromisoformat(overdue[0]["due"])
        dissolve = first_due + timedelta(days=RULES["administrative_dissolution_after_days"])
        if dissolve <= on:
            status = "administratively_dissolved"
            dissolved_on = dissolve.isoformat()
            reinstate_by = date(dissolve.year + RULES["reinstatement"]["within_years"], dissolve.month,
                                min(dissolve.day, 28)).isoformat()
        else:
            status = "delinquent"
    in_window = bool(upcoming) and date.fromisoformat(upcoming["window_opens"]) <= on
    return {"status": status, "overdue_reports": overdue, "next_report": upcoming, "report_window_open": in_window,
            "dissolved_on": dissolved_on, "reinstate_by": reinstate_by}


def filed_years(abi):
    return {r["year"] for r in store.all("SELECT year FROM annual_reports WHERE abi = ?", abi)}


def summary(e, st=None):
    st = st or standing(e, filed_years(e["abi"]))
    return {"abi": e["abi"], "name": e["name"], "type": e["type"], "type_label": RULES["entity_types"][e["type"]]["label"],
            "status": st["status"], "place_id": e["place_id"], "place": PLACES[e["place_id"]]["name"],
            "county_id": e["county_id"], "county": COUNTIES[e["county_id"]]["name"], "zip": e["zip"],
            "formed_on": e["formed_on"]}


def address(line1, place_id, zip_code):
    return {"line1": line1, "place_id": place_id, "place": PLACES[place_id]["name"], "state": "AB", "zip": zip_code,
            "county_id": PLACES[place_id]["county"], "county": COUNTIES[PLACES[place_id]["county"]]["name"]}


def detail(e):
    years = filed_years(e["abi"])
    st = standing(e, years)
    filings = store.all("SELECT * FROM filings WHERE abi = ? ORDER BY filed_on, received_at", e["abi"])
    history = [{"date": f["filed_on"], "event": f["summary"], "kind": f["kind"], "filing_id": f["filing_id"],
                "fee": money(f["fee_cents"])} for f in filings]
    if st["dissolved_on"]:
        history.append({"date": st["dissolved_on"], "event": "Administratively dissolved for failure to file an annual report",
                        "kind": "administrative_dissolution"})
    history.sort(key=lambda h: h["date"])
    governors = store.all("SELECT person_id, name, role FROM governors WHERE abi = ?", e["abi"])
    return {**summary(e, st),
            "principal_address": address(e["line1"], e["place_id"], e["zip"]),
            "registered_agent": {"name": e["agent_name"], **address(e["agent_line1"], e["agent_place_id"], e["agent_zip"])},
            "governors": [{"name": g["name"], "role": g["role"]} for g in governors],
            "activity": {"code": e["activity_code"], "description": e["activity_description"]},
            "standing": st,
            "annual_reports_filed": sorted(years),
            "history": history,
            "authority": AUTHORITY_NAME}


def get_entity(abi):
    e = store.one("SELECT * FROM entities WHERE abi = ?", abi)
    if not e:
        raise HTTPException(404, {"type": "NotFound", "message": f"No business with identifier {abi}"})
    return e


def requirements(e):
    st = standing(e, filed_years(e["abi"]))
    ar = RULES["annual_report"]
    items = []
    if st["status"] == "administratively_dissolved":
        if st["reinstate_by"] and date.fromisoformat(st["reinstate_by"]) < today():
            items.append({"id": "sos.reinstatement_expired", "kind": "blocked", "action": None,
                          "title": "Reinstatement period has ended",
                          "detail": f"The business was dissolved on {st['dissolved_on']}; reinstatement closed on {st['reinstate_by']}. Form a new business instead."})
        else:
            fee = RULES["reinstatement"]["fee_cents"] + len(st["overdue_reports"]) * (ar["fee_cents"] + ar["late_fee_cents"])
            items.append({"id": "sos.reinstatement", "kind": "reinstatement", "action": "business.reinstate",
                          "title": "Reinstate the business",
                          "detail": f"Dissolved {st['dissolved_on']}. File {len(st['overdue_reports'])} overdue annual report(s) and confirm the registered agent by {st['reinstate_by']}.",
                          "years": [o["year"] for o in st["overdue_reports"]], "fee_cents": fee, "fee": money(fee),
                          "fields": ["registered_agent_confirmed"]})
    elif st["overdue_reports"]:
        fee = len(st["overdue_reports"]) * (ar["fee_cents"] + ar["late_fee_cents"])
        items.append({"id": "sos.annual_report_overdue", "kind": "renewal", "action": "annual_report.file",
                      "title": "File overdue annual report", "detail": f"Overdue since {st['overdue_reports'][0]['due']}. The business is delinquent and will be administratively dissolved if it stays overdue.",
                      "years": [o["year"] for o in st["overdue_reports"]], "fee_cents": fee, "fee": money(fee)})
    elif st["report_window_open"]:
        items.append({"id": "sos.annual_report_due", "kind": "renewal", "action": "annual_report.file",
                      "title": f"File the {st['next_report']['year']} annual report",
                      "detail": f"Due {st['next_report']['due']}.", "years": [st["next_report"]["year"]],
                      "fee_cents": ar["fee_cents"], "fee": money(ar["fee_cents"])})
    return {"authority": AUTHORITY_NAME, "abi": e["abi"], "status": st["status"], "requirements": items}


def check_authority(request, action, principal=None):
    ctx = Context.from_headers(request.headers)
    try:
        answer = verify_authority(exchange, ctx, action, principal)
    except ExchangeError as err:
        raise HTTPException(502, {"type": "AuthorityUnavailable", "message": "Could not reach the authority register", "detail": err.body})
    if not answer.get("allowed"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": answer.get("reason", "Not authorized"), "authority_check": answer})
    return ctx, answer


def record_filing(abi, kind, fee_cents, text, ctx, filed_on=None):
    fid = new_id("sos")
    store.run("INSERT INTO filings VALUES (?,?,?,?,?,?,?,?,?,?)", fid, abi, kind, (filed_on or today()).isoformat(),
              fee_cents, text, ctx.correlation, ctx.actor, ctx.grant or None, now_iso())
    return fid


def apply_updates(abi, updates):
    """Changes the owner supplied with a filing: addresses, agent, contact."""
    changed = []
    pa = updates.get("principal_address")
    if pa:
        place = PLACES[pa["place_id"]]
        store.run("UPDATE entities SET line1 = ?, place_id = ?, county_id = ?, zip = ? WHERE abi = ?",
                  pa["line1"], pa["place_id"], place["county"], pa["zip"], abi)
        changed.append("principal address")
    ra = updates.get("registered_agent")
    if ra:
        store.run("UPDATE entities SET agent_name = ?, agent_line1 = ?, agent_place_id = ?, agent_zip = ? WHERE abi = ?",
                  ra["name"], ra["line1"], ra["place_id"], ra["zip"], abi)
        changed.append("registered agent")
    contact = updates.get("contact")
    if contact:
        store.run("UPDATE entities SET email = coalesce(?, email), phone = coalesce(?, phone) WHERE abi = ?",
                  contact.get("email"), contact.get("phone"), abi)
        changed.append("contact")
    return changed


def validate_address(a, label):
    if not a or not a.get("line1") or a.get("place_id") not in PLACES or not a.get("zip"):
        return [f"{label}: street, place and ZIP code are required"]
    if a["zip"] not in PLACES[a["place_id"]]["zips"]:
        return [f"{label}: ZIP code {a['zip']} does not serve {PLACES[a['place_id']]['name']}"]
    return []


# --- Exchange API --------------------------------------------------------------------

X = "/x/registry"


@app.get(X + "/capabilities")
def capabilities():
    return {"authority": AUTHORITY_NAME, "transactions": ["business.form", "annual_report.file", "business.reinstate"],
            "entity_types": {k: {"label": v["label"], "fee": money(v["formation_fee_cents"]), "fee_cents": v["formation_fee_cents"]}
                             for k, v in RULES["entity_types"].items()},
            "annual_report": {**RULES["annual_report"], "fee": money(RULES["annual_report"]["fee_cents"])},
            "reinstatement": {**RULES["reinstatement"], "fee": money(RULES["reinstatement"]["fee_cents"])},
            "governor_roles": RULES["governor_roles"]}


@app.get(X + "/entities")
def search(q: str = "", abi: str = "", place: str = "", county: str = "", status: str = "", type: str = "",
           limit: int = 25, offset: int = 0):
    limit = max(1, min(limit, 100))
    where, args = [], []
    if abi:
        where.append("abi = ?"); args.append(abi.strip())
    if q:
        terms = [t for t in re.split(r"\s+", q.strip()) if t]
        for t in terms:
            where.append("(name LIKE ? OR abi LIKE ?)"); args += [f"%{t}%", f"{t}%"]
    if place:
        where.append("place_id = ?"); args.append(place)
    if county:
        where.append("county_id = ?"); args.append(county)
    if type:
        where.append("type = ?"); args.append(type)
    sql = "SELECT * FROM entities" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY name"
    rows = store.all(sql, *args)
    results = [summary(e) for e in rows]
    if status:
        results = [r for r in results if r["status"] == status]
    return {"total": len(results), "limit": limit, "offset": offset, "results": results[offset:offset + limit]}


@app.get(X + "/entities/{abi}")
def entity(abi: str):
    return detail(get_entity(abi))


@app.get(X + "/entities/{abi}/governors")
def governors(abi: str):
    get_entity(abi)
    formed = store.one("SELECT actor, grant_id, filed_on FROM filings WHERE abi = ? AND kind = 'formation'", abi)
    return {"abi": abi, "governors": store.all("SELECT person_id, name, role FROM governors WHERE abi = ?", abi),
            "formation": {"actor": formed["actor"], "grant_id": formed["grant_id"], "filed_on": formed["filed_on"]} if formed else None}


@app.get(X + "/entities/{abi}/requirements")
def entity_requirements(abi: str):
    return requirements(get_entity(abi))


@app.get(X + "/persons/{person_id}/entities")
def person_entities(person_id: str):
    rows = store.all("SELECT e.*, g.role FROM governors g JOIN entities e ON e.abi = g.abi WHERE g.person_id = ? ORDER BY e.name", person_id)
    return {"person_id": person_id, "results": [{**summary(e), "role": e["role"]} for e in rows]}


@app.get(X + "/name-availability")
def name_availability(name: str):
    key = name_key(name)
    clash = [e for e in store.all("SELECT * FROM entities WHERE name_key = ?", key)
             if standing(e, filed_years(e["abi"]))["status"] != "administratively_dissolved"
             or (standing(e, filed_years(e["abi"]))["reinstate_by"] or "9999") >= today().isoformat()]
    return {"name": name, "available": not clash and bool(key),
            "conflicts": [{"abi": e["abi"], "name": e["name"]} for e in clash]}


@app.post(X + "/formations")
def form(request: Request, body: dict = Body(...)):
    ctx, _ = check_authority(request, "business.form")
    problems = []
    etype = body.get("entity_type")
    if etype not in RULES["entity_types"]:
        problems.append(f"entity_type must be one of {sorted(RULES['entity_types'])}")
    name = (body.get("legal_name") or "").strip()
    if not name:
        problems.append("legal_name is required")
    elif etype in RULES["entity_types"]:
        suffixes = RULES["entity_types"][etype]["suffixes"]
        if suffixes and not any(name.lower().endswith(s.lower()) for s in suffixes):
            problems.append(f"A {RULES['entity_types'][etype]['label'].lower()} name must end with one of: {', '.join(suffixes)}")
    problems += validate_address(body.get("principal_address"), "principal_address")
    agent = body.get("registered_agent") or {}
    if not agent.get("name"):
        problems.append("registered_agent.name is required")
    problems += validate_address(agent, "registered_agent")
    govs = body.get("governors") or []
    if not govs:
        problems.append("at least one governor is required")
    if problems:
        return JSONResponse(receipt(AUTHORITY_NAME, "business.form", "rejected", ctx, messages=problems), status_code=422)
    availability = name_availability(name)
    if not availability["available"]:
        return JSONResponse(receipt(AUTHORITY_NAME, "business.form", "requires_action", ctx,
                                    messages=[f"The name {name!r} is not distinguishable from a business already on record."],
                                    next_steps=["Choose a different name and submit again."],
                                    record={"conflicts": availability["conflicts"]}), status_code=409)

    rng = random.Random()
    abi = make_abi(rng)
    while store.one("SELECT abi FROM entities WHERE abi = ?", abi):
        abi = make_abi(rng)
    pa = body["principal_address"]
    store.run("INSERT INTO entities (abi, name, name_key, type, formed_on, place_id, county_id, line1, zip, agent_name, agent_line1, "
              "agent_place_id, agent_zip, activity_code, activity_description, email, phone) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              abi, name, name_key(name), etype, today().isoformat(), pa["place_id"], PLACES[pa["place_id"]]["county"], pa["line1"],
              pa["zip"], agent["name"], agent["line1"], agent["place_id"], agent["zip"],
              (body.get("activity") or {}).get("code"), (body.get("activity") or {}).get("description"),
              (body.get("contact") or {}).get("email"), (body.get("contact") or {}).get("phone"))
    applicant = ctx.principal.removeprefix("person:") if ctx.principal.startswith("person:") else None
    for i, g in enumerate(govs):
        person = g.get("person_id") or (applicant if i == 0 else None)
        store.run("INSERT INTO governors VALUES (?,?,?,?,?)", abi, person, g["name"], g.get("role", "member"), g.get("email"))
    fee = RULES["entity_types"][etype]["formation_fee_cents"]
    fid = record_filing(abi, "formation", fee, f"Formed as a {RULES['entity_types'][etype]['label'].lower()}", ctx)
    e = get_entity(abi)
    return receipt(AUTHORITY_NAME, "business.form", "approved", ctx, fee_cents=fee,
                   record={"abi": abi, "name": name, "filing_id": fid, "status": "active",
                           "first_annual_report_due": standing(e, set())["next_report"]["due"]},
                   messages=[f"{name} is registered. Its Absaroka Business Identifier is {abi}."])


@app.post(X + "/annual-reports")
def annual_report(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    e = get_entity(abi)
    ctx, _ = check_authority(request, "annual_report.file", f"business:{abi}")
    st = standing(e, filed_years(abi))
    if st["status"] == "administratively_dissolved":
        return JSONResponse(receipt(AUTHORITY_NAME, "annual_report.file", "requires_action", ctx,
                                    messages=["The business is administratively dissolved. File a reinstatement instead."],
                                    next_steps=["Submit a reinstatement with the overdue annual reports."]), status_code=409)
    years = [o["year"] for o in st["overdue_reports"]]
    if not years and st["report_window_open"]:
        years = [st["next_report"]["year"]]
    if not years:
        return JSONResponse(receipt(AUTHORITY_NAME, "annual_report.file", "rejected", ctx,
                                    messages=[f"No annual report is due. The next one opens {st['next_report']['window_opens']}."]), status_code=422)
    problems = []
    for key, label in (("principal_address", "principal_address"), ("registered_agent", "registered_agent")):
        if (body.get("updates") or {}).get(key):
            problems += validate_address(body["updates"][key], label)
    if problems:
        return JSONResponse(receipt(AUTHORITY_NAME, "annual_report.file", "rejected", ctx, messages=problems), status_code=422)
    changed = apply_updates(abi, body.get("updates") or {})
    ar = RULES["annual_report"]
    late = len(st["overdue_reports"])
    fee = len(years) * ar["fee_cents"] + late * ar["late_fee_cents"]
    for y in years:
        store.run("INSERT INTO annual_reports VALUES (?,?,?)", abi, y, today().isoformat())
    text = f"Annual report{'s' if len(years) > 1 else ''} filed for {', '.join(map(str, years))}"
    if changed:
        text += f"; updated {', '.join(changed)}"
    fid = record_filing(abi, "annual_report", fee, text, ctx)
    new = standing(get_entity(abi), filed_years(abi))
    return receipt(AUTHORITY_NAME, "annual_report.file", "approved", ctx, fee_cents=fee,
                   record={"abi": abi, "filing_id": fid, "years": years, "status": new["status"],
                           "next_report_due": new["next_report"]["due"] if new["next_report"] else None, "updated": changed},
                   messages=[text + "."] + ([f"Includes {late} late fee(s)."] if late else []))


@app.post(X + "/reinstatements")
def reinstate(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    e = get_entity(abi)
    ctx, _ = check_authority(request, "business.reinstate", f"business:{abi}")
    st = standing(e, filed_years(abi))
    if st["status"] != "administratively_dissolved":
        return JSONResponse(receipt(AUTHORITY_NAME, "business.reinstate", "rejected", ctx,
                                    messages=[f"The business is {st['status'].replace('_', ' ')}, not dissolved. File an annual report instead."]), status_code=422)
    if date.fromisoformat(st["reinstate_by"]) < today():
        return JSONResponse(receipt(AUTHORITY_NAME, "business.reinstate", "rejected", ctx,
                                    messages=[f"Reinstatement closed on {st['reinstate_by']}."],
                                    next_steps=["Form a new business."]), status_code=422)
    if not body.get("registered_agent_confirmed") and not (body.get("updates") or {}).get("registered_agent"):
        return JSONResponse(receipt(AUTHORITY_NAME, "business.reinstate", "requires_action", ctx,
                                    messages=["Confirm the registered agent on record or name a new one."]), status_code=409)
    problems = []
    for key in ("principal_address", "registered_agent"):
        if (body.get("updates") or {}).get(key):
            problems += validate_address(body["updates"][key], key)
    if problems:
        return JSONResponse(receipt(AUTHORITY_NAME, "business.reinstate", "rejected", ctx, messages=problems), status_code=422)
    changed = apply_updates(abi, body.get("updates") or {})
    years = [o["year"] for o in st["overdue_reports"]]
    ar = RULES["annual_report"]
    fee = RULES["reinstatement"]["fee_cents"] + len(years) * (ar["fee_cents"] + ar["late_fee_cents"])
    for y in years:
        store.run("INSERT INTO annual_reports VALUES (?,?,?)", abi, y, today().isoformat())
    store.run("UPDATE entities SET reinstated_on = ? WHERE abi = ?", today().isoformat(), abi)
    # The dissolution stays on the record after the reinstatement cures it.
    store.run("INSERT INTO filings VALUES (?,?,?,?,?,?,?,?,?,?)", new_id("sos"), abi, "administrative_dissolution",
              st["dissolved_on"], 0, "Administratively dissolved for failure to file an annual report", None, "sos:registry", None, None)
    text = f"Reinstated; annual reports filed for {', '.join(map(str, years))}"
    if changed:
        text += f"; updated {', '.join(changed)}"
    fid = record_filing(abi, "reinstatement", fee, text, ctx)
    new = standing(get_entity(abi), filed_years(abi))
    return receipt(AUTHORITY_NAME, "business.reinstate", "approved", ctx, fee_cents=fee,
                   record={"abi": abi, "filing_id": fid, "years": years, "status": new["status"],
                           "next_report_due": new["next_report"]["due"] if new["next_report"] else None},
                   messages=[text + "."])


# --- Agency console (internal; not on the exchange) ---------------------------------

@app.get("/admin/summary")
def admin_summary():
    counts = {}
    for e in store.all("SELECT * FROM entities"):
        s = standing(e, filed_years(e["abi"]))["status"]
        counts[s] = counts.get(s, 0) + 1
    recent = store.all("SELECT f.*, e.name FROM filings f JOIN entities e ON e.abi = f.abi "
                       "WHERE f.received_at IS NOT NULL ORDER BY f.received_at DESC LIMIT 25")
    return {"authority": AUTHORITY_NAME, "database": str(store.path.name), "entities_by_status": counts,
            "recent_filings": recent, "rules": RULES, "pending_reviews": []}
