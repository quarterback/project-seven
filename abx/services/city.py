"""City of Kettle Butte: business licensing inside city limits.

A modern system with its own database and rules. Authoritative for: whether a
business holds a Kettle Butte license, its status and expiry, and the city's own
inspections. Reads the Secretary of State's registry through the exchange.

Exchange API (mounted at /x/licensing, reached as LOC/KETTLE-BUTTE/LICENSING/licensing).
"""
import json
from datetime import date
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ..common import (PLACES, REVIEW_SCHEMA, Context, Exchange, ExchangeError, Store, add_review_routes, money, now_iso,
                      open_review, receipt, receiving_middleware, registry_entity, today, verify_authority)

RULES = json.loads((Path(__file__).resolve().parent.parent / "rules" / "city-kettle-butte.json").read_text())
ACTIVITIES = json.loads((Path(__file__).resolve().parent.parent / "rules" / "activities.json").read_text())["activities"]
AUTHORITY_NAME = RULES["authority"]
LIC = RULES["license"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS licenses (
  license_no TEXT PRIMARY KEY, abi TEXT NOT NULL, business_name TEXT NOT NULL, line1 TEXT NOT NULL, zip TEXT NOT NULL,
  activity TEXT, employees_in_city INTEGER, customers_visit INTEGER, square_feet INTEGER,
  first_issued_on TEXT, expires_on TEXT, status TEXT NOT NULL, fee_cents INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS licenses_abi ON licenses(abi);
CREATE TABLE IF NOT EXISTS license_events (
  license_no TEXT NOT NULL, on_date TEXT NOT NULL, event TEXT NOT NULL, fee_cents INTEGER NOT NULL, correlation TEXT, actor TEXT
);
CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
""" + REVIEW_SCHEMA

store = Store("city-kettle-butte", SCHEMA)
exchange = Exchange("city", "LOC/KETTLE-BUTTE/LICENSING")
app = FastAPI(title="City of Kettle Butte — business licensing", version="0.1")
receiving_middleware(app, "city")
X = "/x/licensing"


def fee_for(employees):
    for tier in LIC["fee_by_employees_in_city"]:
        if tier["max"] is None or employees <= tier["max"]:
            return tier["fee_cents"]


def window_open(on):
    m, d = map(int, LIC["renewal_window_opens"].split("-"))
    return on >= date(on.year, m, d)


def next_license_no():
    with store.lock, store.connect() as db:
        row = db.execute("SELECT value FROM counters WHERE name = 'license'").fetchone()
        n = (row[0] if row else 4000) + 1
        db.execute("INSERT OR REPLACE INTO counters VALUES ('license', ?)", (n,))
    return f"KB-BL-{n:06d}"


def license_view(l):
    on = today()
    state = l["status"]
    if state == "active" and l["expires_on"] and date.fromisoformat(l["expires_on"]) < on:
        state = "expired"
    renewal_due = state == "active" and window_open(on) and l["expires_on"] == f"{on.year}-12-31"
    return {"authority": AUTHORITY_NAME, "license_no": l["license_no"], "license": LIC["name"], "abi": l["abi"],
            "business_name": l["business_name"], "location": f"{l['line1']}, Kettle Butte, AB {l['zip']}",
            "activity": l["activity"], "employees_in_city": l["employees_in_city"],
            "status": state, "renewal_due": renewal_due, "first_issued_on": l["first_issued_on"], "expires_on": l["expires_on"],
            "events": store.all("SELECT on_date, event, fee_cents FROM license_events WHERE license_no = ? ORDER BY on_date",
                                l["license_no"])}


def check_authority(request, action, principal):
    ctx = Context.from_headers(request.headers)
    try:
        answer = verify_authority(exchange, ctx, action, principal)
    except ExchangeError as err:
        raise HTTPException(502, {"type": "AuthorityUnavailable", "message": "Could not reach the authority register", "detail": err.body})
    if not answer.get("allowed"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": answer.get("reason"), "authority_check": answer})
    return ctx


def event(license_no, text, fee, ctx):
    store.run("INSERT INTO license_events VALUES (?,?,?,?,?,?)", license_no, today().isoformat(), text, fee,
              ctx.correlation, ctx.actor)


def term_end(on):
    """Licenses issued once the renewal window opens run through the next year."""
    return f"{on.year + (1 if window_open(on) else 0)}-12-31"


# --- Exchange API --------------------------------------------------------------------

@app.get(X + "/capabilities")
def capabilities():
    return {"authority": AUTHORITY_NAME, "standard": "absaroka-common-application/0.1",
            "jurisdiction": RULES["jurisdiction"], "transactions": ["license.apply", "license.renew"],
            "registration": LIC["name"], "term": LIC["term"],
            "fees": [{"employees_in_city_up_to": t["max"], "fee": money(t["fee_cents"])} for t in LIC["fee_by_employees_in_city"]],
            "fields": RULES["fields"], "reviewed_activities": RULES["reviews"]}


@app.get(X + "/licenses")
def licenses(abi: str):
    return {"authority": AUTHORITY_NAME, "abi": abi,
            "licenses": [license_view(l) for l in store.all("SELECT * FROM licenses WHERE abi = ?", abi)]}


@app.get(X + "/requirements")
def requirements(abi: str):
    items = []
    for l in store.all("SELECT * FROM licenses WHERE abi = ?", abi):
        v = license_view(l)
        fee = fee_for(l["employees_in_city"] or 0)
        if v["status"] == "expired":
            late = fee * LIC["late_fee_percent"] // 100
            items.append({"id": f"city.renew.{l['license_no']}", "kind": "license_renewal", "action": "license.renew",
                          "title": f"Renew expired license {l['license_no']}",
                          "detail": f"Expired {l['expires_on']}. Operating without a current license is not allowed in Kettle Butte. A {LIC['late_fee_percent']}% late fee applies.",
                          "license_no": l["license_no"], "fee_cents": fee + late, "fee": money(fee + late),
                          "fields": [f for f in RULES["fields"] if f.get("renewal")]})
        elif v["renewal_due"]:
            items.append({"id": f"city.renew.{l['license_no']}", "kind": "license_renewal", "action": "license.renew",
                          "title": f"Renew license {l['license_no']} for {today().year + 1}",
                          "detail": f"Expires {l['expires_on']}.", "license_no": l["license_no"],
                          "fee_cents": fee, "fee": money(fee), "fields": [f for f in RULES["fields"] if f.get("renewal")]})
    return {"authority": AUTHORITY_NAME, "abi": abi, "requirements": items}


@app.post(X + "/applications")
def apply(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    ctx = check_authority(request, "license.apply", f"business:{abi}")
    business = body.get("business") or {}
    addr = business.get("principal_address") or {}
    if addr.get("place_id") not in RULES["jurisdiction"]["place_ids"]:
        place = PLACES.get(addr.get("place_id"), {}).get("name", addr.get("place_id"))
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "rejected", ctx,
                                    messages=[f"{place} is outside Kettle Butte city limits."]), status_code=422)
    entity = registry_entity(exchange, abi, ctx)
    if not entity:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "rejected", ctx,
                                    messages=[f"The Secretary of State has no business {abi}."]), status_code=422)
    if entity["status"] == "administratively_dissolved":
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "requires_action", ctx,
                                    messages=["The city does not license a business the Secretary of State has dissolved."],
                                    next_steps=["Reinstate the business with the Secretary of State, then apply again."]), status_code=409)
    fields = body.get("fields") or {}
    problems = [f"{f['label']} is required" for f in RULES["fields"] if f["required"] and fields.get(f["id"]) is None]
    if problems:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "requires_action", ctx, messages=problems,
                                    next_steps=["Answer the city's questions and submit again."]), status_code=409)
    existing = [l for l in store.all("SELECT * FROM licenses WHERE abi = ?", abi) if l["status"] in ("active", "pending_review")]
    if existing:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "rejected", ctx,
                                    messages=[f"The business already holds license {existing[0]['license_no']}."]), status_code=422)
    activity = (business.get("activity") or entity.get("activity") or {}).get("code") or "other"
    employees = int(fields["employees_in_city"])
    fee = fee_for(employees)
    license_no = next_license_no()
    review = RULES["reviews"].get(activity)
    status = "pending_review" if review else "active"
    store.run("INSERT INTO licenses VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", license_no, abi, entity["name"], addr["line1"],
              addr["zip"], activity, employees, int(bool(fields.get("customers_visit"))), fields.get("square_feet"),
              None if review else today().isoformat(), None if review else term_end(today()), status, fee)
    event(license_no, "Application received" if review else "License issued", fee, ctx)
    if review:
        rid = open_review(store, abi, entity["name"], license_no, "inspection", review, ctx)
        return receipt(AUTHORITY_NAME, "license.apply", "pending", ctx, fee_cents=fee,
                       record={"license_no": license_no, "status": status, "review_id": rid},
                       messages=[f"Application {license_no} received.", review],
                       next_steps=["The city will schedule the inspection. The license is issued when it passes."])
    return receipt(AUTHORITY_NAME, "license.apply", "approved", ctx, fee_cents=fee,
                   record={"license_no": license_no, "status": "active", "expires_on": term_end(today())},
                   messages=[f"Kettle Butte business license {license_no} issued, valid through {term_end(today())}."])


@app.post(X + "/renewals")
def renew(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    ctx = check_authority(request, "license.renew", f"business:{abi}")
    rows = store.all("SELECT * FROM licenses WHERE abi = ?" + (" AND license_no = ?" if body.get("license_no") else ""),
                     abi, *([body["license_no"]] if body.get("license_no") else []))
    lic = next((l for l in rows if license_view(l)["status"] in ("expired",) or license_view(l)["renewal_due"]), None)
    if not lic:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.renew", "rejected", ctx,
                                    messages=["No Kettle Butte license for this business is due for renewal."]), status_code=422)
    entity = registry_entity(exchange, abi, ctx)
    if entity and entity["status"] == "administratively_dissolved":
        return JSONResponse(receipt(AUTHORITY_NAME, "license.renew", "requires_action", ctx,
                                    messages=["The city does not renew a license for a business the Secretary of State has dissolved."],
                                    next_steps=["Reinstate the business with the Secretary of State first."]), status_code=409)
    fields = body.get("fields") or {}
    employees = int(fields.get("employees_in_city", lic["employees_in_city"] or 0))
    fee = fee_for(employees)
    view = license_view(lic)
    late = fee * LIC["late_fee_percent"] // 100 if view["status"] == "expired" else 0
    on = today()
    expires = f"{on.year + 1}-12-31" if view["renewal_due"] else term_end(on)
    store.run("UPDATE licenses SET employees_in_city = ?, expires_on = ?, status = 'active', fee_cents = ? WHERE license_no = ?",
              employees, expires, fee, lic["license_no"])
    event(lic["license_no"], f"Renewed through {expires}" + (" (late)" if late else ""), fee + late, ctx)
    return receipt(AUTHORITY_NAME, "license.renew", "approved", ctx, fee_cents=fee + late,
                   record={"license_no": lic["license_no"], "status": "active", "expires_on": expires},
                   messages=[f"License {lic['license_no']} renewed through {expires}."] + (["Includes a late fee."] if late else []))


# --- Agency console --------------------------------------------------------------------

def on_decide(review, status):
    if status == "approved":
        store.run("UPDATE licenses SET status = 'active', first_issued_on = ?, expires_on = ? WHERE license_no = ?",
                  today().isoformat(), term_end(today()), review["ref"])
        store.run("INSERT INTO license_events VALUES (?,?,?,?,?,?)", review["ref"], today().isoformat(),
                  "Inspection passed; license issued", 0, review["correlation"], "city:clerk")
    else:
        store.run("UPDATE licenses SET status = 'denied' WHERE license_no = ?", review["ref"])
        store.run("INSERT INTO license_events VALUES (?,?,?,?,?,?)", review["ref"], today().isoformat(),
                  "Application denied", 0, review["correlation"], "city:clerk")


add_review_routes(app, store, on_decide)


@app.get("/admin/summary")
def admin_summary():
    counts = {}
    for l in store.all("SELECT * FROM licenses"):
        s = license_view(l)["status"]
        counts[s] = counts.get(s, 0) + 1
    return {"authority": AUTHORITY_NAME, "database": store.path.name, "licenses_by_status": counts,
            "pending_reviews": store.all("SELECT * FROM reviews WHERE status = 'pending' ORDER BY created_at DESC"),
            "recent_events": store.all("SELECT * FROM license_events WHERE correlation IS NOT NULL ORDER BY rowid DESC LIMIT 25"),
            "rules": RULES}
