"""Authority register: who may act for a person or a business.

Operated by the Secretary of State as a separate subsystem (GOV/SOS/AUTHORITY), with
its own database. It answers one question for every agency on the exchange: may this
actor take this action for this principal? It does not authenticate anyone; the
portal and filing API do that and name the actor.

An actor may act when
  - it is the principal itself (a person acting for themselves),
  - it is a person the registry lists as a governor of the business,
  - it holds an unexpired, unrevoked grant from such a person, for that action, or
  - it formed the business under a founder's grant (principal person:<id>) that lists the
    action, and that founder is a governor. This lets software that registers a business
    finish the same application (tax accounts, local license) for the new business. It
    covers only the business formed under that grant, not the founder's other businesses.

Exchange API (mounted at /x/grants, reached as GOV/SOS/AUTHORITY/grants).
"""
import json
from datetime import date, timedelta

from fastapi import Body, FastAPI, HTTPException, Request

from ..common import Context, Exchange, ExchangeError, Store, new_id, now_iso, receiving_middleware, today

ACTIONS = {
    "business.form": "Form a new business for the person",
    "requirements.read": "See outstanding requirements and filing status",
    "annual_report.file": "File annual reports with the Secretary of State",
    "business.reinstate": "Reinstate the business with the Secretary of State",
    "tax.register": "Open tax accounts with the Department of Revenue",
    "tax.returns.file": "File tax returns with the Department of Revenue",
    "license.apply": "Apply for local business licenses",
    "license.renew": "Renew local business licenses",
}
# A grant for any filing action also lets the holder read requirements.
READ_WITH = set(ACTIONS) - {"requirements.read"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS grants (
  grant_id TEXT PRIMARY KEY, principal TEXT NOT NULL, actor TEXT NOT NULL, actor_name TEXT,
  actions TEXT NOT NULL, issued_by TEXT NOT NULL, issued_at TEXT NOT NULL, expires_on TEXT NOT NULL,
  revoked_at TEXT, revoked_by TEXT, note TEXT, correlation TEXT
);
CREATE INDEX IF NOT EXISTS grants_principal ON grants(principal);
CREATE INDEX IF NOT EXISTS grants_actor ON grants(actor);
CREATE TABLE IF NOT EXISTS checks (
  at TEXT NOT NULL, principal TEXT, actor TEXT, action TEXT, grant_id TEXT, allowed INTEGER, basis TEXT,
  asked_by TEXT, correlation TEXT
);
"""

store = Store("authority", SCHEMA)
exchange = Exchange("authority", "GOV/SOS/AUTHORITY")
app = FastAPI(title="Absaroka authority register", version="0.1")
receiving_middleware(app, "authority")
X = "/x/grants"


def registry_governors(abi, ctx):
    try:
        return exchange.get("GOV/SOS/REGISTRY/registry", f"/entities/{abi}/governors", ctx.with_action("registry.read"))
    except ExchangeError as e:
        if e.status == 404:
            return None
        raise


def grant_view(g):
    return {"grant_id": g["grant_id"], "principal": g["principal"], "actor": g["actor"], "actor_name": g["actor_name"],
            "actions": json.loads(g["actions"]), "issued_by": g["issued_by"], "issued_at": g["issued_at"],
            "expires_on": g["expires_on"], "revoked_at": g["revoked_at"], "note": g["note"],
            "active": not g["revoked_at"] and g["expires_on"] >= today().isoformat()}


def decide(principal, actor, action, grant_id, ctx):
    if not principal or not actor or not action:
        return False, "incomplete", "principal, actor and action are required", None
    if principal == actor:
        return True, "self", "The actor is acting for themselves.", None
    reg = None
    if principal.startswith("business:"):
        reg = registry_governors(principal.removeprefix("business:"), ctx)
        if reg is None:
            return False, "unknown_principal", "No such business.", None
        govs = {g["person_id"] for g in reg["governors"] if g["person_id"]}
        if actor.startswith("person:") and actor.removeprefix("person:") in govs:
            return True, "governor", "The actor is a governor of the business on the Secretary of State's record.", None
        formed = reg.get("formation") or {}
        if formed.get("grant_id") and formed.get("actor") == actor and (not grant_id or grant_id == formed["grant_id"]):
            g = store.one("SELECT * FROM grants WHERE grant_id = ?", formed["grant_id"])
            if g and g["actor"] == actor and g["principal"].removeprefix("person:") in govs:
                v = grant_view(g)
                if v["active"] and (action in v["actions"] or (action == "requirements.read" and READ_WITH & set(v["actions"]))):
                    return True, "formation_grant", (f"{actor} formed this business under grant {g['grant_id']} from "
                                                     f"{g['principal']}, a governor, which allows {action}."), v
    candidates = store.all("SELECT * FROM grants WHERE principal = ? AND actor = ?" + (" AND grant_id = ?" if grant_id else ""),
                           principal, actor, *([grant_id] if grant_id else []))
    for g in candidates:
        v = grant_view(g)
        if not v["active"]:
            continue
        if action in v["actions"] or (action == "requirements.read" and READ_WITH & set(v["actions"])):
            return True, "grant", f"Grant {g['grant_id']} from {g['issued_by']} allows {action} until {g['expires_on']}.", v
    if grant_id and candidates:
        g = grant_view(candidates[0])
        why = "revoked" if g["revoked_at"] else ("expired" if g["expires_on"] < today().isoformat() else f"does not include {action}")
        return False, "grant_" + why.split()[0], f"Grant {grant_id} {why}.", g
    return False, "no_authority", f"{actor} has no authority to {action} for {principal}.", None


@app.get(X + "/actions")
def actions():
    return {"actions": ACTIONS}


@app.get(X + "/verify")
def verify(request: Request, principal: str, actor: str, action: str, grant: str = ""):
    ctx = Context.from_headers(request.headers)
    try:
        allowed, basis, reason, g = decide(principal, actor, action, grant or None, ctx)
    except ExchangeError as e:
        raise HTTPException(502, {"type": "RegistryUnavailable", "message": str(e)})
    store.run("INSERT INTO checks VALUES (?,?,?,?,?,?,?,?,?)", now_iso(), principal, actor, action, grant or None,
              int(allowed), basis, request.headers.get("X-Road-Client"), ctx.correlation)
    return {"allowed": allowed, "basis": basis, "reason": reason, "principal": principal, "actor": actor,
            "action": action, "grant": g, "checked_at": now_iso()}


@app.post(X + "")
def issue(request: Request, body: dict = Body(...)):
    """Issue a grant. The caller's actor must itself be able to act for the principal
    (a governor of the business, or the person); a grant cannot be passed on."""
    ctx = Context.from_headers(request.headers)
    principal, to = body.get("principal", ""), body.get("actor", "")
    acts = body.get("actions") or []
    unknown = [a for a in acts if a not in ACTIONS]
    if not to.startswith("client:") or not acts or unknown:
        raise HTTPException(422, {"type": "Invalid", "message": "actor must be a registered client and actions must be listed",
                                  "unknown_actions": unknown})
    if not ctx.actor.startswith("person:"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": "Only a person can issue a grant."})
    allowed, basis, reason, _ = decide(principal, ctx.actor, "grant.issue", None, ctx)
    if not allowed or basis not in ("self", "governor"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": f"{ctx.actor} cannot grant authority for {principal}."})
    days = max(1, min(int(body.get("days", 365)), 3 * 365))
    gid = new_id("grant")
    store.run("INSERT INTO grants VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", gid, principal, to, body.get("actor_name"),
              json.dumps(acts), ctx.actor, now_iso(), (today() + timedelta(days=days)).isoformat(), None, None,
              body.get("note"), ctx.correlation)
    return grant_view(store.one("SELECT * FROM grants WHERE grant_id = ?", gid))


@app.get(X + "")
def list_grants(principal: str = "", actor: str = ""):
    if not principal and not actor:
        raise HTTPException(422, {"type": "Invalid", "message": "principal or actor is required"})
    where, args = [], []
    if principal:
        where.append("principal = ?"); args.append(principal)
    if actor:
        where.append("actor = ?"); args.append(actor)
    rows = store.all("SELECT * FROM grants WHERE " + " AND ".join(where) + " ORDER BY issued_at DESC", *args)
    return {"grants": [grant_view(g) for g in rows]}


@app.post(X + "/{grant_id}/revoke")
def revoke(grant_id: str, request: Request):
    ctx = Context.from_headers(request.headers)
    g = store.one("SELECT * FROM grants WHERE grant_id = ?", grant_id)
    if not g:
        raise HTTPException(404, {"type": "NotFound", "message": "No such grant"})
    allowed, basis, _, _ = decide(g["principal"], ctx.actor, "grant.revoke", None, ctx)
    if not allowed or basis not in ("self", "governor"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": "Only the principal or a governor can revoke a grant."})
    store.run("UPDATE grants SET revoked_at = ?, revoked_by = ? WHERE grant_id = ?", now_iso(), ctx.actor, grant_id)
    return grant_view(store.one("SELECT * FROM grants WHERE grant_id = ?", grant_id))


@app.get("/admin/summary")
def admin_summary():
    return {"authority": "Absaroka authority register (Secretary of State)", "database": store.path.name,
            "grants": [grant_view(g) for g in store.all("SELECT * FROM grants ORDER BY issued_at DESC LIMIT 25")],
            "recent_checks": store.all("SELECT * FROM checks ORDER BY at DESC LIMIT 40"), "pending_reviews": []}
