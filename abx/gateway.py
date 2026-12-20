"""Absaroka business filing API: the common application.

One public API for the portal and for authorized third-party software alike. It
collects information once, works out which authorities a transaction concerns,
discovers what each needs, and submits each authority's part through the exchange
as the exchange participant GOV/SOS/PORTAL. Every authority decides its own part.

The gateway holds no business records of its own: only applications and filings in
progress, and the receipts authorities return.
"""
import json
import os
import time
from datetime import timedelta
from pathlib import Path
from typing import Optional

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .common import (ABSAROKA, COUNTIES, DATA, PLACES, ROOT, Context, Exchange, ExchangeError, Store, address_problem,
                     money, new_id, now_iso, place_for_zip4, places_for_zip, read_trace, split_zip, today, valid_abi)

ACTIVITIES = json.loads((Path(__file__).parent / "rules" / "activities.json").read_text())["activities"]
CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text())
SECRET = os.environ.get("ABX_TOKEN_SECRET", "absaroka-demo-only-not-a-secret")
REGISTRY = "GOV/SOS/REGISTRY/registry"
AUTHORITY = "GOV/SOS/AUTHORITY/grants"
TAX = "GOV/DOR/TAX/tax"

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
  application_id TEXT PRIMARY KEY, kind TEXT NOT NULL, principal TEXT NOT NULL, actor TEXT NOT NULL, abi TEXT,
  body TEXT NOT NULL, parts TEXT NOT NULL, status TEXT NOT NULL, correlation TEXT NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
"""
store = Store("gateway", SCHEMA)
exchange = Exchange("gateway", "GOV/SOS/PORTAL")

app = FastAPI(
    title="Absaroka Business Filing API",
    version="0.1",
    description=(
        "One API for registering, renewing and reinstating a business in the fictional state of Absaroka, "
        "across the Secretary of State, the Department of Revenue and participating local governments. "
        "The state's own portal uses this API; so can any authorized software. No AI model is required. "
        "All records are synthetic. See docs/filing-api.md for a walkthrough."
    ),
    openapi_tags=[
        {"name": "Look up", "description": "Public business search and place lookup. No sign-in needed."},
        {"name": "Sign in", "description": "Demonstration sign-in for people and API clients. Not production identity."},
        {"name": "Register", "description": "The common application: register a new business with the state, Revenue and the local authority in one application."},
        {"name": "Renew and reinstate", "description": "Outstanding requirements, renewals and reinstatements."},
        {"name": "Authority", "description": "Owners grant third-party software authority for specific transactions."},
        {"name": "Under the hood", "description": "The exchange, its participants and the trace of a transaction."},
        {"name": "Demo", "description": "Demonstration helpers: personas and agency consoles."},
    ],
)


# --- Identity (demonstration only) ------------------------------------------------------

def load_json(name, default):
    path = DATA / name
    return json.loads(path.read_text()) if path.exists() else default


def personas():
    return load_json("personas.json", [])


def clients():
    return load_json("clients.json", [])


def issue_token(sub, name, kind):
    return jwt.encode({"sub": sub, "name": name, "kind": kind, "iat": int(time.time()), "exp": int(time.time()) + 8 * 3600},
                      SECRET, algorithm="HS256")


class Caller:
    def __init__(self, sub=None, name=None, kind=None):
        self.sub, self.name, self.kind = sub, name, kind

    @property
    def signed_in(self):
        return bool(self.sub)


def caller(authorization: Optional[str] = Header(None)):
    if not authorization:
        return Caller()
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, {"type": "Unauthenticated", "message": "Use Authorization: Bearer <token>"})
    try:
        claims = jwt.decode(authorization[7:], SECRET, algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise HTTPException(401, {"type": "Unauthenticated", "message": f"Invalid token: {e}"})
    return Caller(claims["sub"], claims.get("name"), claims.get("kind"))


def require(who: Caller):
    if not who.signed_in:
        raise HTTPException(401, {"type": "Unauthenticated", "message": "Sign in, or authenticate as an API client."})
    return who


def exchange_error(e: ExchangeError):
    body = e.body if isinstance(e.body, dict) else {"message": str(e.body)}
    detail = body.get("detail") if isinstance(body.get("detail"), dict) else body
    raise HTTPException(e.status if e.status < 500 else 502, detail)


def authorize(who, principal, action, correlation=None):
    """The gateway asks the register before it starts; each authority asks again on its own."""
    ctx = Context(principal, who.sub, action, correlation=correlation)
    try:
        answer = exchange.get(AUTHORITY, "/verify", ctx.with_action("authority.verify"), principal=principal,
                              actor=who.sub, action=action)
    except ExchangeError as e:
        exchange_error(e)
    if not answer["allowed"]:
        raise HTTPException(403, {"type": "NotAuthorized", "message": answer["reason"], "authority_check": answer,
                                  "correlation": ctx.correlation})
    if answer.get("grant"):
        ctx.grant = answer["grant"]["grant_id"]
    return ctx, answer


# --- Discovery ------------------------------------------------------------------------

_discovery = {"at": 0, "authorities": []}


def local_authorities():
    """Find every local government on the exchange that offers licensing, and what it covers.

    Uses the exchange's own member list (listClients), then asks each licensing
    service for its capabilities. Nothing here is configured per county or city."""
    if time.time() - _discovery["at"] < 30 and _discovery["authorities"]:
        return _discovery["authorities"]
    found, complete = [], True
    try:
        members = exchange.list_clients()["member"]
    except Exception:
        members, complete = [], False
    for m in members:
        i = m["id"]
        if i.get("object_type") == "SUBSYSTEM" and i.get("member_class") == "LOC" and i.get("subsystem_code") == "LICENSING":
            service = f"LOC/{i['member_code']}/LICENSING/licensing"
            try:
                caps = exchange.get(service, "/capabilities")
            except ExchangeError:
                complete = False
                continue
            found.append({"service": service, "member": f"LOC/{i['member_code']}", "name": m["name"], "capabilities": caps})
    if complete:          # an authority that did not answer is asked again next time, not forgotten for 30 seconds
        _discovery.update(at=time.time(), authorities=found)
    return found


def local_for(place_id):
    for a in local_authorities():
        if place_id in a["capabilities"]["jurisdiction"].get("place_ids", []):
            return a
    return None


def local_gap(place_id):
    """Who would license a business here, when no one on the exchange does."""
    p = PLACES[place_id]
    county = COUNTIES[p["county"]]["name"]
    who = f"City of {p['name']}" if p["type"] == "city" else county
    return {"authority": who, "on_exchange": False,
            "message": f"{who} is not on the exchange yet. If it requires a local business license, apply with it directly."}


def resolve_place(zip_value, place_id=None):
    """The place for an address: the one its ZIP+4 names, checked against place_id if both are given."""
    parts = split_zip(zip_value)
    if not parts:
        raise HTTPException(422, {"type": "Invalid", "message": f"{zip_value!r} is not a ZIP code (12345 or 12345-6789)"})
    zip5, add_on = parts
    named = place_for_zip4(zip5, add_on) if add_on else None
    if not place_id:
        if named:
            return named
        candidates = places_for_zip(zip5)
        if len(candidates) == 1:
            return candidates[0]
        raise HTTPException(422, {"type": "AmbiguousAddress",
                                  "message": f"ZIP code {zip5} serves {len(candidates)} places. Give the ZIP+4 or the place.",
                                  "places": [{"place_id": c, "name": PLACES[c]["name"]} for c in candidates]})
    problem = address_problem(zip_value, place_id)
    if problem:
        raise HTTPException(422, {"type": "Invalid", "message": problem})
    return place_id


def complete_address(a):
    """Fill in place_id from the ZIP+4 when missing; refuse an address whose ZIP+4 and place disagree."""
    a = dict(a)
    a["place_id"] = resolve_place(a["zip"], a.get("place_id"))
    return a


# --- Request models -------------------------------------------------------------------

class Address(BaseModel):
    line1: str = Field(..., examples=["215 Granary Street"])
    place_id: Optional[str] = Field(None, description="An Absaroka place id from GET /api/v1/places. Optional when zip is a "
                                    "full ZIP+4, which names its place.", examples=["kettle-butte"])
    zip: str = Field(..., description="ZIP code or ZIP+4. Many places share a ZIP code; a ZIP+4 names one place.",
                     examples=["57801-0215"])


class Agent(Address):
    name: str = Field(..., examples=["Dana Whitaker"])


class Governor(BaseModel):
    name: str
    role: str = "member"
    email: Optional[str] = None
    person_id: Optional[str] = None


class Activity(BaseModel):
    code: str = Field(..., description="One of GET /api/v1/activities", examples=["food_service"])
    description: Optional[str] = None


class Contact(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None


class Business(BaseModel):
    """The common business record: collected once, shared with every authority that needs it."""
    legal_name: str = Field(..., examples=["Prairie Lantern Bakery LLC"])
    entity_type: str = Field(..., description="llc, corporation, nonprofit, lp or trade_name", examples=["llc"])
    principal_address: Address
    registered_agent: Agent
    governors: list[Governor]
    activity: Activity
    contact: Contact = Contact()
    employees: int = Field(0, ge=0, description="Employees in Absaroka")
    sells_taxable: bool = Field(False, description="Will it sell goods or services subject to sales tax?")


class ApplicationIn(BaseModel):
    business: Business
    local_fields: dict = Field(default_factory=dict, description="Answers to the local authority's extra fields")
    on_behalf_of: Optional[str] = Field(None, description="person:<id>, when an API client applies for a founder under a grant")
    submit: bool = Field(True, description="false prepares the application and returns the plan without sending anything")


class ResubmitIn(BaseModel):
    business: Optional[dict] = Field(None, description="Changed common fields, e.g. {\"legal_name\": \"...\"}")
    local_fields: Optional[dict] = None


class FilingIn(BaseModel):
    items: Optional[list[str]] = Field(None, description="Requirement ids to resolve; all actionable ones if omitted")
    updates: dict = Field(default_factory=dict, description="Changes to the common record: principal_address, registered_agent, contact, employees")
    answers: dict = Field(default_factory=dict, description="Per requirement id: {\"tax_cents\": {period: cents}} or {\"fields\": {...}}")
    registered_agent_confirmed: bool = False
    submit: bool = True


class GrantIn(BaseModel):
    principal: str = Field(..., description="business:<ABI>, or person:<id> for forming a business", examples=["business:3254257-6"])
    client_id: str = Field(..., examples=["mercer-bookkeeping"])
    actions: list[str] = Field(..., examples=[["requirements.read", "annual_report.file", "license.renew"]])
    days: int = 365
    note: Optional[str] = None


class TokenIn(BaseModel):
    client_id: str
    client_secret: str


class SignInIn(BaseModel):
    person_id: str


# --- Look up --------------------------------------------------------------------------

@app.get("/api/v1/places", tags=["Look up"])
def places(q: str = "", county: str = "", limit: int = 20):
    """Find a city or unincorporated place by name, ZIP code or ZIP+4. Many places share a ZIP code; a ZIP+4 names one."""
    ql = q.lower().strip()
    parts = split_zip(ql)
    if parts and parts[1]:              # a ZIP+4 names one place
        named = place_for_zip4(*parts)
        out = [PLACES[named]] if named else []
    else:
        out = [p for p in ABSAROKA["places"] if (not ql or p["name"].lower().startswith(ql) or ql in p["zips"])
               and (not county or p["county"] == county)]
    out.sort(key=lambda p: -p["population"])
    return {"results": [{"place_id": p["id"], "name": p["name"], "type": p["type"], "class": p.get("class"),
                         "county_id": p["county"], "county": COUNTIES[p["county"]]["name"], "zips": p["zips"],
                         "zip4": p["zip4"], "population": p["population"]} for p in out[:max(1, min(limit, 100))]]}


@app.get("/api/v1/activities", tags=["Look up"])
def activities():
    return {"activities": ACTIVITIES}


@app.get("/api/v1/addresses/resolve", tags=["Look up"])
def resolve_address(zip: str, place_id: str = ""):
    """Which place, county and local licensing authority an address answers to. A ZIP+4 is enough; a five-digit ZIP
    shared by several places is ambiguous and the answer lists them."""
    pid = resolve_place(zip, place_id or None)
    p = PLACES[pid]
    local = local_for(pid)
    return {"zip": zip, "place": {"place_id": pid, "name": p["name"], "type": p["type"]},
            "county": {"county_id": p["county"], "name": COUNTIES[p["county"]]["name"]},
            "local_authority": {"name": local["name"], "service": local["service"], "on_exchange": True} if local else local_gap(pid)}


@app.get("/api/v1/businesses", tags=["Look up"])
def search(q: str = "", status: str = "", place: str = "", county: str = "", type: str = "", limit: int = 25, offset: int = 0):
    """Search the statewide registry by name, identifier, location or status."""
    abi = q.strip() if valid_abi(q.strip()) else ""
    try:
        return exchange.get(REGISTRY, "/entities", None, q="" if abi else q, abi=abi, status=status, place=place,
                            county=county, type=type, limit=limit, offset=offset)
    except ExchangeError as e:
        exchange_error(e)


def can_read(who, abi):
    if not who.signed_in:
        return False
    try:
        r = exchange.get(AUTHORITY, "/verify", None, principal=f"business:{abi}", actor=who.sub, action="requirements.read")
        return r["allowed"]
    except ExchangeError:
        return False


@app.get("/api/v1/businesses/{abi}", tags=["Look up"])
def business(abi: str, who: Caller = Depends(caller)):
    """One business across authorities: the state entity record, its local registrations and, for owners and
    authorized software, its tax accounts. Each part comes from the authority that holds it."""
    sources = []
    ctx = Context(f"business:{abi}", who.sub or "public", "business.read")
    try:
        entity = exchange.get(REGISTRY, f"/entities/{abi}", ctx)
        sources.append({"authority": entity["authority"], "service": REGISTRY, "ok": True})
    except ExchangeError as e:
        exchange_error(e)
    local = []
    for a in local_authorities():
        try:
            r = exchange.get(a["service"], "/licenses", ctx, abi=abi)
            local += r["licenses"]
            sources.append({"authority": a["name"], "service": a["service"], "ok": True})
        except ExchangeError as e:
            sources.append({"authority": a["name"], "service": a["service"], "ok": False, "error": e.body})
    for l in local:
        l.pop("legacy_record", None)
    full = can_read(who, abi)
    try:
        tax = exchange.get(TAX, "/accounts", ctx, abi=abi)
        sources.append({"authority": tax["authority"], "service": TAX, "ok": True})
        tax_view = tax if full else {"authority": tax["authority"], "registered": bool(tax["accounts"]),
                                     "accounts": [a["label"] for a in tax["accounts"] if a["status"] != "closed"],
                                     "note": "Tax account details are shown only to the business's governors and authorized software."}
    except ExchangeError as e:
        tax_view = None
        sources.append({"authority": "Absaroka Department of Revenue", "service": TAX, "ok": False, "error": e.body})
    place = PLACES[entity["place_id"]]
    expected = local_for(entity["place_id"])
    return {"entity": entity, "local_registrations": local, "tax": tax_view, "viewer_can_file": full,
            "local_authority": {"name": expected["name"], "service": expected["service"], "on_exchange": True} if expected
            else local_gap(entity["place_id"]),
            "place": {"place_id": place["id"], "name": place["name"], "type": place["type"]},
            "sources": sources, "correlation": ctx.correlation}


# --- Sign in --------------------------------------------------------------------------

@app.post("/api/v1/token", tags=["Sign in"])
def token(body: TokenIn):
    """Client credentials for registered third-party software."""
    c = next((c for c in clients() if c["client_id"] == body.client_id and c["client_secret"] == body.client_secret), None)
    if not c:
        raise HTTPException(401, {"type": "Unauthenticated", "message": "Unknown client or wrong secret"})
    return {"access_token": issue_token(f"client:{c['client_id']}", c["name"], "client"), "token_type": "bearer",
            "expires_in": 8 * 3600}


@app.post("/api/v1/demo/sign-in", tags=["Sign in"])
def sign_in(body: SignInIn):
    """Demonstration sign-in as a synthetic person. Production identity verification is out of scope."""
    p = next((p for p in personas() if p["person_id"] == body.person_id), None)
    if not p:
        raise HTTPException(404, {"type": "NotFound", "message": "No such demonstration person"})
    return {"access_token": issue_token(f"person:{p['person_id']}", p["name"], "person"), "token_type": "bearer",
            "person": p}


@app.get("/api/v1/me", tags=["Sign in"])
def me(who: Caller = Depends(caller)):
    require(who)
    out = {"actor": who.sub, "name": who.name, "kind": who.kind}
    if who.kind == "client":
        c = next((c for c in clients() if f"client:{c['client_id']}" == who.sub), {})
        out["software"] = c.get("kind", "software")
    try:
        if who.kind == "person":
            out["businesses"] = exchange.get(REGISTRY, f"/persons/{who.sub.removeprefix('person:')}/entities")["results"]
            out["grants_issued"] = []
        else:
            out["grants"] = exchange.get(AUTHORITY, "", None, actor=who.sub)["grants"]
    except ExchangeError as e:
        exchange_error(e)
    return out


# --- Register -------------------------------------------------------------------------

@app.get("/api/v1/requirements/new", tags=["Register"])
def new_requirements(place_id: str = "", zip: str = "", entity_type: str = "llc", activity: str = "other"):
    """Before applying: which authorities a new business here deals with, what each needs and what each costs.
    Give the place, or a ZIP+4. Local requirements come from the local authority's own published capabilities."""
    if zip:
        place_id = resolve_place(zip, place_id or None)
    if place_id not in PLACES:
        raise HTTPException(404, {"type": "NotFound", "message": "Unknown place"})
    try:
        sos = exchange.get(REGISTRY, "/capabilities")
        dor = exchange.get(TAX, "/capabilities")
    except ExchangeError as e:
        exchange_error(e)
    et = sos["entity_types"].get(entity_type)
    out = [{"authority": sos["authority"], "service": REGISTRY, "transaction": "business.form",
            "what": f"Register the {et['label'].lower() if et else 'business'}", "fee": et["fee"] if et else None,
            "fields": "common record"},
           {"authority": dor["authority"], "service": TAX, "transaction": "tax.register",
            "what": "Open the tax accounts the business needs", "fee": dor["registration_fee"], "questions": dor["questions"],
            "review": dor["reviewed_activities"].get(activity)}]
    local = local_for(place_id)
    if local:
        caps = local["capabilities"]
        review = caps.get("reviewed_activities", {}).get(activity)
        out.append({"authority": caps["authority"], "service": local["service"], "transaction": "license.apply",
                    "what": caps["registration"], "fees": caps["fees"], "term": caps["term"], "fields": caps["fields"],
                    "review": review, "other_reviews": caps.get("other_reviews")})
    place = PLACES[place_id]
    return {"place": {"place_id": place_id, "name": place["name"], "type": place["type"],
                      "county": COUNTIES[place["county"]]["name"]},
            "authorities": out, "local_not_on_exchange": None if local else local_gap(place_id),
            "fees_collected": False}


def plan_parts(body, local):
    parts = [{"part": "sos", "authority": "Absaroka Secretary of State", "service": REGISTRY, "action": "business.form", "status": "planned"},
             {"part": "dor", "authority": "Absaroka Department of Revenue", "service": TAX, "action": "tax.register", "status": "planned"}]
    if local:
        parts.append({"part": "local", "authority": local["name"], "service": local["service"], "action": "license.apply", "status": "planned"})
    else:
        gap = local_gap(body["business"]["principal_address"]["place_id"])
        parts.append({"part": "local", "authority": gap["authority"], "service": None, "action": "license.apply",
                      "status": "not_available", "receipt": {"messages": [gap["message"]]}})
    return parts


def overall(parts):
    states = [p["status"] for p in parts if p["status"] != "not_available"]
    if any(s in ("requires_action", "rejected", "failed") for s in states):
        return "action_required"
    if any(s in ("planned", "skipped") for s in states):
        return "prepared"
    if any(s == "pending" for s in states):
        return "pending"
    return "complete"


def save(app_id, parts, abi=None, body=None):
    sets = ["parts = ?", "status = ?", "updated_at = ?"]
    args = [json.dumps(parts), overall(parts), now_iso()]
    if abi:
        sets.append("abi = ?"); args.append(abi)
    if body is not None:
        sets.append("body = ?"); args.append(json.dumps(body))
    store.run(f"UPDATE applications SET {', '.join(sets)} WHERE application_id = ?", *args, app_id)


def run_part(part, ctx, method_path, payload):
    try:
        r = exchange.post(part["service"], method_path, payload, ctx, action=part["action"])
        part.update(status=r["status"], receipt=r)
    except ExchangeError as e:
        body = e.body if isinstance(e.body, dict) else {"message": str(e.body)}
        rec = body.get("detail") if isinstance(body.get("detail"), dict) and "status" in body.get("detail", {}) else body
        if isinstance(rec, dict) and rec.get("status") in ("rejected", "requires_action"):
            part.update(status=rec["status"], receipt=rec)
        else:
            part.update(status="failed", receipt={"messages": [rec.get("message") if isinstance(rec, dict) else str(rec)],
                                                  "error": rec, "http_status": e.status})
    part["at"] = now_iso()
    return part


def submit_application(row):
    body = json.loads(row["body"])
    parts = json.loads(row["parts"])
    b = body["business"]
    ctx = Context(row["principal"], row["actor"], "business.form", body.get("grant"), row["correlation"])
    by = {p["part"]: p for p in parts}
    abi = row["abi"]
    if by["sos"]["status"] not in ("approved",):
        run_part(by["sos"], ctx, "/formations", b)
        abi = by["sos"].get("receipt", {}).get("record", {}).get("abi")
    if not abi:
        for k in ("dor", "local"):
            if by[k]["status"] == "planned":
                by[k].update(status="skipped", receipt={"messages": ["Waiting for the Secretary of State to register the business."]})
        save(row["application_id"], parts)
        return
    # From here the principal is the business; the actor is unchanged.
    bctx = ctx.with_action("tax.register", principal=f"business:{abi}")
    if by["dor"]["status"] in ("planned", "skipped", "failed", "requires_action", "rejected"):
        run_part(by["dor"], bctx, "/registrations",
                 {"abi": abi, "activity": b["activity"], "answers": {"sells_taxable": b["sells_taxable"], "has_employees": b["employees"] > 0}})
    if by["local"]["status"] in ("planned", "skipped", "failed", "requires_action", "rejected"):
        run_part(by["local"], bctx.with_action("license.apply"), "/applications",
                 {"abi": abi, "business": b, "fields": body.get("local_fields") or {}})
    save(row["application_id"], parts, abi=abi)


def application_view(row):
    parts = json.loads(row["parts"])
    return {"application_id": row["application_id"], "kind": row["kind"], "status": row["status"], "abi": row["abi"],
            "principal": row["principal"], "actor": row["actor"], "correlation": row["correlation"],
            "created_at": row["created_at"], "updated_at": row["updated_at"], "business": json.loads(row["body"])["business"],
            "parts": parts,
            "fees": {"total": money(sum(p.get("receipt", {}).get("fee", {}).get("cents", 0) for p in parts
                                        if p["status"] in ("approved", "pending"))), "collected": False}}


def get_row(app_id, who):
    row = store.one("SELECT * FROM applications WHERE application_id = ?", app_id)
    if not row:
        raise HTTPException(404, {"type": "NotFound", "message": "No such application or filing"})
    if who.sub not in (row["actor"], row["principal"]) and not (row["abi"] and can_read(who, row["abi"])):
        raise HTTPException(403, {"type": "NotAuthorized", "message": "Not your application"})
    return row


@app.post("/api/v1/applications", tags=["Register"])
def create_application(body: ApplicationIn, who: Caller = Depends(caller)):
    """The common application. Collects the business record once, then (if submit is true) registers the business
    with the Secretary of State, opens tax accounts with the Department of Revenue and applies to the local
    authority for the business's location, each through the exchange."""
    require(who)
    principal = body.on_behalf_of or (who.sub if who.kind == "person" else None)
    if not principal or not principal.startswith("person:"):
        raise HTTPException(422, {"type": "Invalid", "message": "An API client must name the founder in on_behalf_of (person:<id>)."})
    b = body.business
    b.principal_address = Address(**complete_address(b.principal_address.model_dump()))
    b.registered_agent = Agent(**complete_address(b.registered_agent.model_dump()))
    if b.activity.code not in ACTIVITIES:
        raise HTTPException(422, {"type": "Invalid", "message": "Unknown activity code"})
    ctx, answer = authorize(who, principal, "business.form")
    data = {"business": b.model_dump(), "local_fields": body.local_fields, "grant": ctx.grant or None}
    parts = plan_parts(data, local_for(b.principal_address.place_id))
    app_id = new_id("app")
    store.run("INSERT INTO applications VALUES (?,?,?,?,?,?,?,?,?,?,?)", app_id, "registration", principal, who.sub, None,
              json.dumps(data), json.dumps(parts), overall(parts), ctx.correlation, now_iso(), now_iso())
    if body.submit:
        submit_application(store.one("SELECT * FROM applications WHERE application_id = ?", app_id))
    return application_view(store.one("SELECT * FROM applications WHERE application_id = ?", app_id))


def refresh_pending(row):
    """A local part can wait on the agency's own review (an inspection, say). Ask the agency again so the
    application shows its decision once it is made."""
    parts = json.loads(row["parts"])
    changed = False
    for p in parts:
        rec = (p.get("receipt") or {}).get("record") or {}
        if p["status"] != "pending" or not p.get("service") or not rec.get("license_no") or not row["abi"]:
            continue
        ctx = Context(f"business:{row['abi']}", row["actor"], "business.read", None, row["correlation"])
        try:
            lics = exchange.get(p["service"], "/licenses", ctx, abi=row["abi"])["licenses"]
        except ExchangeError:
            continue
        lic = next((l for l in lics if l["license_no"] == rec["license_no"]), None)
        if not lic or lic["status"] in ("pending_review", "pending"):
            continue
        ok = lic["status"] == "active"
        p["status"] = "approved" if ok else "rejected"
        p["receipt"] = {**p["receipt"], "status": p["status"],
                        "record": {**rec, "status": lic["status"], "expires_on": lic.get("expires_on")},
                        "messages": p["receipt"].get("messages", []) + [
                            f"{p['authority']} issued license {rec['license_no']} after its review." if ok
                            else f"{p['authority']} denied license {rec['license_no']} after its review."],
                        "next_steps": []}
        p["at"] = now_iso()
        changed = True
    if changed:
        save(row["application_id"], parts)
        row = store.one("SELECT * FROM applications WHERE application_id = ?", row["application_id"])
    return row


@app.get("/api/v1/applications/{app_id}", tags=["Register"])
def get_application(app_id: str, who: Caller = Depends(caller)):
    require(who)
    return application_view(refresh_pending(get_row(app_id, who)))


@app.post("/api/v1/applications/{app_id}/submit", tags=["Register"])
def submit(app_id: str, who: Caller = Depends(caller)):
    """Send a prepared application, or send again the parts that need it."""
    require(who)
    row = get_row(app_id, who)
    if row["kind"] == "registration":
        submit_application(row)
    else:
        submit_filing(row)
    return application_view(store.one("SELECT * FROM applications WHERE application_id = ?", app_id))


@app.post("/api/v1/applications/{app_id}/resubmit", tags=["Register"])
def resubmit(app_id: str, body: ResubmitIn, who: Caller = Depends(caller)):
    """Fix what an authority asked for (a different name, a missing local answer) and send the unfinished parts again.
    Parts already approved or pending are not sent twice."""
    require(who)
    row = get_row(app_id, who)
    data = json.loads(row["body"])
    if body.business:
        data["business"].update(body.business)
    if body.local_fields:
        data["local_fields"].update(body.local_fields)
    store.run("UPDATE applications SET body = ? WHERE application_id = ?", json.dumps(data), app_id)
    submit_application(store.one("SELECT * FROM applications WHERE application_id = ?", app_id))
    return application_view(store.one("SELECT * FROM applications WHERE application_id = ?", app_id))


# --- Renew and reinstate ------------------------------------------------------------------

def gather_requirements(abi, ctx):
    parts, sources = [], []
    calls = [(REGISTRY, f"/entities/{abi}/requirements", {})] + [(TAX, "/requirements", {"abi": abi})]
    calls += [(a["service"], "/requirements", {"abi": abi}) for a in local_authorities()]
    for service, path, params in calls:
        try:
            r = exchange.get(service, path, ctx, **params)
            for item in r["requirements"]:
                parts.append({**item, "authority": r["authority"], "service": service})
            sources.append({"authority": r["authority"], "service": service, "ok": True})
        except ExchangeError as e:
            sources.append({"service": service, "ok": False, "error": e.body})
    return parts, sources


@app.get("/api/v1/businesses/{abi}/requirements", tags=["Renew and reinstate"])
def business_requirements(abi: str, who: Caller = Depends(caller)):
    """Everything outstanding for a business, from every authority, in one list. State entity standing and local
    license status are reported separately because separate authorities decide them."""
    require(who)
    ctx, answer = authorize(who, f"business:{abi}", "requirements.read")
    items, sources = gather_requirements(abi, ctx)
    entity = exchange.get(REGISTRY, f"/entities/{abi}", ctx)
    total = sum(i.get("fee_cents", 0) for i in items)
    return {"abi": abi, "name": entity["name"], "state_status": entity["status"], "requirements": items,
            "total_fees": money(total), "fees_collected": False, "sources": sources, "authority_basis": answer["basis"],
            "correlation": ctx.correlation}


def filing_parts(abi, items, body):
    """Turn the chosen requirements into one part per authority call."""
    parts = []
    for it in items:
        ans = body.get("answers", {}).get(it["id"], {})
        if it["id"] in ("sos.annual_report_overdue", "sos.annual_report_due"):
            parts.append({"part": it["id"], "authority": it["authority"], "service": it["service"], "action": "annual_report.file",
                          "path": "/annual-reports", "payload": {"abi": abi, "updates": sos_updates(body)}, "status": "planned",
                          "title": it["title"]})
        elif it["id"] == "sos.reinstatement":
            parts.append({"part": it["id"], "authority": it["authority"], "service": it["service"], "action": "business.reinstate",
                          "path": "/reinstatements", "payload": {"abi": abi, "updates": sos_updates(body),
                                                                 "registered_agent_confirmed": body.get("registered_agent_confirmed", False)},
                          "status": "planned", "title": it["title"]})
        elif it["id"].startswith("dor.returns."):
            amounts = ans.get("tax_cents", {})
            parts.append({"part": it["id"], "authority": it["authority"], "service": it["service"], "action": "tax.returns.file",
                          "path": "/returns", "payload": {"abi": abi, "returns": [
                              {"account_id": it["account_id"], "period": p, "tax_cents": int(amounts.get(p, 0))} for p in it["periods"]]},
                          "status": "planned", "title": it["title"]})
        elif it["action"] == "license.renew":
            fields = dict(ans.get("fields", {}))
            if "employees" in body.get("updates", {}) and "employees_in_city" not in fields:
                fields["employees_in_city"] = body["updates"]["employees"]
            parts.append({"part": it["id"], "authority": it["authority"], "service": it["service"], "action": "license.renew",
                          "path": "/renewals", "payload": {"abi": abi, "license_no": it.get("license_no"), "fields": fields},
                          "status": "planned", "title": it["title"]})
    order = {"annual_report.file": 0, "business.reinstate": 0, "tax.returns.file": 1, "license.renew": 2}
    return sorted(parts, key=lambda p: order[p["action"]])


def sos_updates(body):
    u = body.get("updates", {})
    out = {k: u[k] for k in ("principal_address", "registered_agent", "contact") if u.get(k)}
    for k in ("principal_address", "registered_agent"):
        if k in out:
            out[k] = complete_address(out[k])
    return out


def submit_filing(row):
    parts = json.loads(row["parts"])
    body = json.loads(row["body"])
    ctx = Context(row["principal"], row["actor"], "filing", body.get("grant"), row["correlation"])
    sos_blocked = False
    for p in parts:
        if p["status"] in ("approved", "pending"):
            continue
        if sos_blocked and p["action"] == "license.renew":
            p.update(status="skipped", receipt={"messages": ["Waiting for the Secretary of State part to succeed."]})
            continue
        run_part(p, ctx.with_action(p["action"]), p["path"], p["payload"])
        if p["action"] in ("annual_report.file", "business.reinstate") and p["status"] not in ("approved",):
            sos_blocked = True
    save(row["application_id"], parts)


@app.post("/api/v1/businesses/{abi}/filings", tags=["Renew and reinstate"])
def create_filing(abi: str, body: FilingIn, who: Caller = Depends(caller)):
    """Renewal or reinstatement across authorities in one filing. Review or change the business's information once;
    each authority receives its part and applies its own rules. Use submit=false to see the plan first."""
    require(who)
    ctx, answer = authorize(who, f"business:{abi}", "requirements.read")
    items, _ = gather_requirements(abi, ctx)
    actionable = [i for i in items if i.get("action")]
    chosen = [i for i in actionable if body.items is None or i["id"] in body.items]
    if not chosen:
        raise HTTPException(422, {"type": "NothingToFile", "message": "No outstanding requirement matches.",
                                  "requirements": [i["id"] for i in items]})
    for action in sorted({i["action"] for i in chosen}):
        authorize(who, f"business:{abi}", action, ctx.correlation)
    data = body.model_dump()
    data["grant"] = ctx.grant or None
    parts = filing_parts(abi, chosen, data)
    kind = "reinstatement" if any(p["action"] == "business.reinstate" for p in parts) else "renewal"
    fid = new_id("fil")
    store.run("INSERT INTO applications VALUES (?,?,?,?,?,?,?,?,?,?,?)", fid, kind, f"business:{abi}", who.sub, abi,
              json.dumps({**data, "business": {"abi": abi}}), json.dumps(parts), overall(parts), ctx.correlation, now_iso(), now_iso())
    if body.submit:
        submit_filing(store.one("SELECT * FROM applications WHERE application_id = ?", fid))
    return application_view(store.one("SELECT * FROM applications WHERE application_id = ?", fid))


@app.get("/api/v1/filings/{filing_id}", tags=["Renew and reinstate"])
def get_filing(filing_id: str, who: Caller = Depends(caller)):
    require(who)
    return application_view(get_row(filing_id, who))


@app.post("/api/v1/filings/{filing_id}/submit", tags=["Renew and reinstate"])
def submit_existing_filing(filing_id: str, who: Caller = Depends(caller)):
    require(who)
    submit_filing(get_row(filing_id, who))
    return application_view(store.one("SELECT * FROM applications WHERE application_id = ?", filing_id))


@app.get("/api/v1/activity", tags=["Renew and reinstate"])
def my_activity(who: Caller = Depends(caller)):
    """Applications and filings this caller started."""
    require(who)
    rows = store.all("SELECT * FROM applications WHERE actor = ? OR principal = ? ORDER BY created_at DESC LIMIT 50", who.sub, who.sub)
    return {"results": [application_view(refresh_pending(r) if r["status"] == "pending" else r) for r in rows]}


# --- Authority ------------------------------------------------------------------------

@app.get("/api/v1/clients", tags=["Authority"])
def client_directory():
    """Third-party software registered to use this API."""
    return {"clients": [{"client_id": c["client_id"], "name": c["name"], "kind": c.get("kind", "software"),
                         "description": c["description"]} for c in clients()]}


@app.get("/api/v1/actions", tags=["Authority"])
def grantable_actions():
    try:
        return exchange.get(AUTHORITY, "/actions")
    except ExchangeError as e:
        exchange_error(e)


@app.post("/api/v1/grants", tags=["Authority"])
def create_grant(body: GrantIn, who: Caller = Depends(caller)):
    """An owner authorizes software to perform specific transactions for a business (or for themselves, to form one)."""
    require(who)
    c = next((c for c in clients() if c["client_id"] == body.client_id), None)
    if not c:
        raise HTTPException(404, {"type": "NotFound", "message": "No such registered client"})
    ctx = Context(body.principal, who.sub, "grant.issue")
    try:
        return exchange.post(AUTHORITY, "", {"principal": body.principal, "actor": f"client:{c['client_id']}",
                                             "actor_name": c["name"], "actions": body.actions, "days": body.days,
                                             "note": body.note}, ctx)
    except ExchangeError as e:
        exchange_error(e)


@app.get("/api/v1/grants", tags=["Authority"])
def list_grants(principal: str = "", who: Caller = Depends(caller)):
    """For a person: grants on a business they govern (principal=business:<ABI>). For a client: grants it holds."""
    require(who)
    try:
        if who.kind == "client":
            return exchange.get(AUTHORITY, "", None, actor=who.sub)
        if not principal:
            raise HTTPException(422, {"type": "Invalid", "message": "principal is required"})
        if principal != who.sub:
            authorize(who, principal, "requirements.read")
        return exchange.get(AUTHORITY, "", None, principal=principal)
    except ExchangeError as e:
        exchange_error(e)


@app.post("/api/v1/grants/{grant_id}/revoke", tags=["Authority"])
def revoke_grant(grant_id: str, who: Caller = Depends(caller)):
    require(who)
    try:
        return exchange.post(AUTHORITY, f"/{grant_id}/revoke", {}, Context("", who.sub, "grant.revoke"))
    except ExchangeError as e:
        exchange_error(e)


# --- Under the hood -------------------------------------------------------------------------

@app.get("/api/v1/exchange", tags=["Under the hood"])
def exchange_view():
    """The participants on the exchange, as the exchange itself lists them, and who may call whom."""
    try:
        listed = exchange.list_clients()["member"]
    except Exception as e:
        listed = [{"error": str(e)}]
    return {"instance": CATALOG["instance"], "exchange_url": exchange.base,
            "mode": os.environ.get("ABX_MODE", "reference-router"), "listed": listed,
            "access_rights": CATALOG["access_rights"],
            "local_authorities": [{"name": a["name"], "service": a["service"], "jurisdiction": a["capabilities"]["jurisdiction"]}
                                  for a in local_authorities()]}


@app.get("/api/v1/transactions/{correlation}", tags=["Under the hood"])
def transaction(correlation: str):
    """Every message sent, routed and received for one transaction. Demonstration instrumentation."""
    events = read_trace(correlation)
    return {"correlation": correlation, "events": events}


# --- Demo -------------------------------------------------------------------------------

AGENCIES = {
    "sos": ("Absaroka Secretary of State", "ABX_ADMIN_SOS", "http://127.0.0.1:8101"),
    "authority": ("Authority register", "ABX_ADMIN_AUTHORITY", "http://127.0.0.1:8105"),
    "dor": ("Absaroka Department of Revenue", "ABX_ADMIN_DOR", "http://127.0.0.1:8102"),
    "city": ("City of Kettle Butte", "ABX_ADMIN_CITY", "http://127.0.0.1:8103"),
    "county": ("Kettle Butte County", "ABX_ADMIN_COUNTY", "http://127.0.0.1:8104"),
}


def agency_url(key):
    if key not in AGENCIES:
        raise HTTPException(404, "No such agency")
    name, env, default = AGENCIES[key]
    return os.environ.get(env, default)


@app.get("/api/v1/demo/personas", tags=["Demo"])
def demo_personas():
    return {"personas": personas(), "clients": [{"client_id": c["client_id"], "name": c["name"], "kind": c.get("kind", "software"),
                                                 "client_secret": c["client_secret"],
                                                  "description": c["description"]} for c in clients()],
            "today": today().isoformat()}


@app.get("/api/v1/demo/agencies/{key}", tags=["Demo"])
def demo_agency(key: str):
    """An agency's own console, reached directly on its internal network, not through the exchange."""
    import httpx
    r = httpx.get(agency_url(key) + "/admin/summary", timeout=30)
    return r.json()


@app.post("/api/v1/demo/agencies/{key}/reviews/{review_id}/{decision}", tags=["Demo"])
def demo_decide(key: str, review_id: str, decision: str):
    import httpx
    r = httpx.post(agency_url(key) + f"/admin/reviews/{review_id}/{decision}", timeout=30)
    if r.status_code >= 400:
        raise HTTPException(r.status_code, r.text)
    _discovery["at"] = 0
    return r.json()


# --- Portal ---------------------------------------------------------------------------------

PORTAL = ROOT / "portal"


class FreshStatic(StaticFiles):
    """Static files a browser must check before reusing, so a deploy never leaves an old stylesheet on a new page."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def portal_version():
    """Changes whenever a portal file changes. The page adds it to each stylesheet and script address."""
    import hashlib
    digest = hashlib.sha256()
    for f in sorted(PORTAL.glob("*.*")):
        if f.suffix in (".css", ".js", ".html"):
            digest.update(f.read_bytes())
    return digest.hexdigest()[:10]


app.mount("/static", FreshStatic(directory=PORTAL), name="static")



# /demo used to be a separate scripted page. The guided demo now runs in the portal itself, so links to the
# old address land there. The read-only briefing resources stay under /demo/.
@app.get("/demo", include_in_schema=False)
@app.get("/demo/", include_in_schema=False)
@app.get("/demo/index.html", include_in_schema=False)
def guided_demo():
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/#/guide")


app.mount("/demo", StaticFiles(directory=PORTAL / "demo"), name="demo")


@app.get("/briefing", include_in_schema=False)
def briefing():
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/demo/briefing.html")


@app.get("/llms.txt", include_in_schema=False)
def agent_index():
    from fastapi.responses import PlainTextResponse
    index_text = (PORTAL / "demo" / "llms.txt").read_text().replace("](./", "](/demo/")
    return PlainTextResponse(index_text)


@app.get("/architecture.json", include_in_schema=False)
def architecture():
    return FileResponse(PORTAL / "demo" / "architecture.json", media_type="application/json")


@app.get("/briefing.md", include_in_schema=False)
def technical_brief():
    return FileResponse(PORTAL / "demo" / "briefing.md", media_type="text/markdown")


@app.get("/", include_in_schema=False)
def index(request: Request):
    # Link previews need absolute URLs for the card image, so fill in the address this page was reached at.
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    html = (PORTAL / "index.html").read_text().replace("{{ORIGIN}}", f"{proto.split(',')[0].strip()}://{host}")
    # A browser that visited before a deploy may hold old copies of these files. A new address makes it fetch them.
    version = portal_version()
    for name in ("tokens.css", "app.css", "app.js", "guide.js", "service-demos.js"):
        html = html.replace(f'"/static/{name}"', f'"/static/{name}?v={version}"')
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    # Served from the root so it can control the whole portal, and never cached so updates reach users.
    return FileResponse(PORTAL / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(PORTAL / "favicon-32.png", media_type="image/png")
