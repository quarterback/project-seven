"""Absaroka Department of Revenue: business tax registration.

Authoritative for: which tax accounts a business holds, which returns are filed and
whether the business is current with the Department. Reads the Secretary of State's
registry through the exchange; never opens its database.

Exchange API (mounted at /x/tax, reached as GOV/DOR/TAX/tax).
"""
import json
from datetime import date
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ..common import (REVIEW_SCHEMA, Context, Exchange, ExchangeError, Store, add_review_routes, money, new_id,
                      now_iso, open_review, receipt, receiving_middleware, registry_entity, today, verify_authority)

RULES = json.loads((Path(__file__).resolve().parent.parent / "rules" / "dor.json").read_text())
AUTHORITY_NAME = RULES["authority"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
  account_id TEXT PRIMARY KEY, abi TEXT NOT NULL, kind TEXT NOT NULL, opened_on TEXT NOT NULL,
  status TEXT NOT NULL, filed_through TEXT, closed_on TEXT
);
CREATE INDEX IF NOT EXISTS accounts_abi ON accounts(abi);
CREATE TABLE IF NOT EXISTS returns (
  return_id TEXT PRIMARY KEY, account_id TEXT NOT NULL, period TEXT NOT NULL, filed_on TEXT NOT NULL,
  tax_cents INTEGER NOT NULL, penalty_cents INTEGER NOT NULL, correlation TEXT, actor TEXT
);
""" + REVIEW_SCHEMA

store = Store("dor", SCHEMA)
exchange = Exchange("dor", "GOV/DOR/TAX")
app = FastAPI(title="Absaroka Department of Revenue — tax registration", version="0.1")
receiving_middleware(app, "dor")
X = "/x/tax"


# --- Periods -------------------------------------------------------------------------

def quarter_of(d):
    return d.year, (d.month - 1) // 3 + 1


def period_name(y, q):
    return f"{y}-Q{q}"


def parse_period(p):
    y, q = p.split("-Q")
    return int(y), int(q)


def next_period(y, q):
    return (y + 1, 1) if q == 4 else (y, q + 1)


def due_on(y, q):
    month = q * 3 + 1                 # the month after the quarter ends
    yy = y + (1 if month > 12 else 0)
    month = month - 12 if month > 12 else month
    nxt = date(yy + (1 if month == 12 else 0), 1 if month == 12 else month + 1, 1)
    return date.fromordinal(nxt.toordinal() - 1)


def missing_returns(acct, on=None):
    """Periods whose return is past due and not filed."""
    on = on or today()
    if acct["status"] != "open":
        return []
    y, q = parse_period(acct["filed_through"]) if acct["filed_through"] else quarter_of(date.fromisoformat(acct["opened_on"]))
    if acct["filed_through"]:
        y, q = next_period(y, q)
    out = []
    while due_on(y, q) < on:
        out.append({"period": period_name(y, q), "due": due_on(y, q).isoformat()})
        y, q = next_period(y, q)
    return out


def account_view(a):
    missing = missing_returns(a)
    status = a["status"]
    standing = "pending_review" if status == "pending" else ("closed" if status == "closed" else
                                                              ("delinquent" if missing else "current"))
    return {"account_id": a["account_id"], "kind": a["kind"], "label": RULES["accounts"][a["kind"]]["label"],
            "opened_on": a["opened_on"], "status": status, "standing": standing, "filed_through": a["filed_through"],
            "missing_returns": missing, "frequency": RULES["accounts"][a["kind"]]["frequency"]}


def accounts_of(abi):
    return [account_view(a) for a in store.all("SELECT * FROM accounts WHERE abi = ? ORDER BY kind", abi)]


def check_authority(request, action, principal):
    ctx = Context.from_headers(request.headers)
    try:
        answer = verify_authority(exchange, ctx, action, principal)
    except ExchangeError as err:
        raise HTTPException(502, {"type": "AuthorityUnavailable", "message": "Could not reach the authority register", "detail": err.body})
    if not answer.get("allowed"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": answer.get("reason"), "authority_check": answer})
    return ctx


# --- Exchange API --------------------------------------------------------------------

@app.get(X + "/capabilities")
def capabilities():
    return {"authority": AUTHORITY_NAME, "transactions": ["tax.register", "tax.returns.file"],
            "questions": RULES["questions"], "accounts": RULES["accounts"],
            "registration_fee": money(RULES["registration_fee_cents"]),
            "reviewed_activities": RULES["review_activities"], "return_due": RULES["return_due"]}


@app.get(X + "/accounts")
def accounts(abi: str):
    accts = accounts_of(abi)
    standing = "none" if not accts else ("delinquent" if any(a["standing"] == "delinquent" for a in accts) else
                                         ("pending_review" if any(a["standing"] == "pending_review" for a in accts) else "current"))
    return {"authority": AUTHORITY_NAME, "abi": abi, "standing": standing, "accounts": accts}


@app.get(X + "/requirements")
def requirements(abi: str):
    items = []
    for a in accounts_of(abi):
        if a["missing_returns"]:
            n = len(a["missing_returns"])
            items.append({"id": f"dor.returns.{a['account_id']}", "kind": "returns", "action": "tax.returns.file",
                          "title": f"File {n} overdue {a['label'].lower()} return{'s' if n > 1 else ''}",
                          "detail": f"Overdue since {a['missing_returns'][0]['due']}. Late returns carry a {money(RULES['late_return_penalty_cents'])} penalty each.",
                          "account_id": a["account_id"], "periods": [m["period"] for m in a["missing_returns"]],
                          "fee_cents": n * RULES["late_return_penalty_cents"], "fee": money(n * RULES["late_return_penalty_cents"]),
                          "fields": ["tax_cents per period"]})
    return {"authority": AUTHORITY_NAME, "abi": abi, "requirements": items}


@app.post(X + "/registrations")
def register(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    ctx = check_authority(request, "tax.register", f"business:{abi}")
    entity = registry_entity(exchange, abi, ctx)
    if not entity:
        return JSONResponse(receipt(AUTHORITY_NAME, "tax.register", "rejected", ctx,
                                    messages=[f"The Secretary of State has no business {abi}."]), status_code=422)
    if entity["status"] == "administratively_dissolved":
        return JSONResponse(receipt(AUTHORITY_NAME, "tax.register", "requires_action", ctx,
                                    messages=["The business is administratively dissolved. Reinstate it with the Secretary of State first."]),
                            status_code=409)
    answers = body.get("answers") or {}
    activity = (body.get("activity") or entity.get("activity") or {}).get("code")
    wanted = [q["opens"] for q in RULES["questions"] if answers.get(q["id"])]
    existing = {a["kind"] for a in accounts_of(abi) if a["status"] != "closed"}
    opened, pending, msgs = [], [], []
    for kind in wanted:
        if kind in existing:
            msgs.append(f"{RULES['accounts'][kind]['label']} is already open.")
            continue
        aid = new_id("dor")
        status = "open"
        if kind == "sales" and activity in RULES["review_activities"]:
            status = "pending"
            rid = open_review(store, abi, entity["name"], aid, "special_tax_endorsement", RULES["review_activities"][activity], ctx)
            pending.append({"account_id": aid, "review_id": rid, "reason": RULES["review_activities"][activity]})
        store.run("INSERT INTO accounts VALUES (?,?,?,?,?,?,?)", aid, abi, kind, today().isoformat(), status, None, None)
        (opened if status == "open" else msgs).append(
            {"account_id": aid, "label": RULES["accounts"][kind]["label"]} if status == "open"
            else f"{RULES['accounts'][kind]['label']} is waiting for review: {RULES['review_activities'][activity]}")
    if not wanted:
        return receipt(AUTHORITY_NAME, "tax.register", "approved", ctx,
                       record={"abi": abi, "accounts": []},
                       messages=["No tax account is needed for now. Register when the business starts selling taxable goods or hires employees."])
    status = "pending" if pending else "approved"
    msgs = [f"Opened {o['label'].lower()} {o['account_id']}." for o in opened] + msgs
    return receipt(AUTHORITY_NAME, "tax.register", status, ctx, record={"abi": abi, "opened": opened, "pending": pending},
                   messages=msgs, next_steps=["First returns are due " + due_on(*quarter_of(today())).isoformat() + "."] if opened else [])


@app.post(X + "/returns")
def file_returns(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    ctx = check_authority(request, "tax.returns.file", f"business:{abi}")
    accts = {a["account_id"]: a for a in store.all("SELECT * FROM accounts WHERE abi = ?", abi)}
    filed, problems, penalty = [], [], 0
    for item in body.get("returns") or []:
        a = accts.get(item.get("account_id"))
        if not a:
            problems.append(f"No account {item.get('account_id')} for {abi}.")
            continue
        missing = [m["period"] for m in missing_returns(a)]
        if not missing or item.get("period") != missing[0]:
            problems.append(f"{a['account_id']}: file the oldest missing period first ({missing[0] if missing else 'none due'}).")
            continue
        tax = int(item.get("tax_cents", 0))
        if tax < 0:
            problems.append("tax_cents cannot be negative")
            continue
        p = RULES["late_return_penalty_cents"]
        store.run("INSERT INTO returns VALUES (?,?,?,?,?,?,?,?)", new_id("ret"), a["account_id"], item["period"],
                  today().isoformat(), tax, p, ctx.correlation, ctx.actor)
        store.run("UPDATE accounts SET filed_through = ? WHERE account_id = ?", item["period"], a["account_id"])
        a = store.one("SELECT * FROM accounts WHERE account_id = ?", a["account_id"])
        accts[a["account_id"]] = a
        penalty += p
        filed.append({"account_id": a["account_id"], "period": item["period"], "tax": money(tax)})
    if problems and not filed:
        return JSONResponse(receipt(AUTHORITY_NAME, "tax.returns.file", "rejected", ctx, messages=problems), status_code=422)
    left = sum(len(missing_returns(a)) for a in accts.values())
    status = "approved" if not left else "requires_action"
    return receipt(AUTHORITY_NAME, "tax.returns.file", status, ctx, fee_cents=penalty,
                   record={"abi": abi, "filed": filed, "still_missing": left},
                   messages=[f"Filed {len(filed)} return(s)."] + problems
                            + ([f"{left} return(s) still missing."] if left else ["The business is current with the Department."]))


# --- Agency console --------------------------------------------------------------------

def on_decide(review, status):
    store.run("UPDATE accounts SET status = ? WHERE account_id = ?", "open" if status == "approved" else "closed", review["ref"])


add_review_routes(app, store, on_decide)


@app.get("/admin/summary")
def admin_summary():
    counts = {}
    for a in store.all("SELECT * FROM accounts"):
        s = account_view(a)["standing"]
        counts[s] = counts.get(s, 0) + 1
    return {"authority": AUTHORITY_NAME, "database": store.path.name, "accounts_by_standing": counts,
            "recent_returns": store.all("SELECT r.*, a.abi FROM returns r JOIN accounts a ON a.account_id = r.account_id "
                                        "WHERE r.correlation IS NOT NULL ORDER BY r.filed_on DESC LIMIT 25"),
            "pending_reviews": store.all("SELECT * FROM reviews WHERE status = 'pending' ORDER BY created_at DESC"),
            "rules": RULES}
