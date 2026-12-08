"""Kettle Butte County: the exchange adapter in front of the county's old registration file.

The county keeps its 1994 system (county_legacy.py) and its own rules. This adapter
is all the county adds to join the exchange: it publishes the same standard
licensing interface as the City of Kettle Butte, translates each standard request
into the old file's coded records, and translates the old records back.

Exchange API (mounted at /x/licensing, reached as LOC/KETTLE-BUTTE-COUNTY/LICENSING/licensing).
"""
import json
from datetime import date
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ..common import (PLACES, Context, Exchange, ExchangeError, money, now_iso, receipt, receiving_middleware,
                      registry_entity, today, verify_authority)
from . import county_legacy as legacy

RULES = json.loads((Path(__file__).resolve().parent.parent / "rules" / "county-kettle-butte.json").read_text())
AUTHORITY_NAME = RULES["authority"]
REG = RULES["registration"]
COUNTY = RULES["jurisdiction"]["county_id"]
COVERED = sorted(p["id"] for p in PLACES.values() if p["county"] == COUNTY and p["type"] == "unincorporated")

exchange = Exchange("county", "LOC/KETTLE-BUTTE-COUNTY/LICENSING")
app = FastAPI(title="Kettle Butte County — business registration adapter", version="0.1")
receiving_middleware(app, "county")
X = "/x/licensing"
STATUS = {"A": "active", "P": "pending_review", "D": "denied"}


def term_end(on):
    """Registrations run to June 30; one issued after the window opens runs a year longer."""
    m, d = map(int, REG["renewal_window_opens"].split("-"))
    year = on.year if on < date(on.year, 7, 1) else on.year + 1
    if date(on.year, m, d) <= on < date(on.year, 7, 1):
        year += 1
    return date(year, 6, 30)


def window_open(exp, on):
    m, d = map(int, REG["renewal_window_opens"].split("-"))
    return date(exp.year, m, d) <= on <= exp


def to_standard(r):
    """Old record -> standard license record."""
    on = today()
    exp = date.fromisoformat(f"{r['EXP_DT'][:4]}-{r['EXP_DT'][4:6]}-{r['EXP_DT'][6:]}") if r["EXP_DT"] else None
    status = STATUS.get(r["STAT_CD"], "unknown")
    if status == "active" and exp and exp < on:
        status = "expired"
    hist = legacy.db.all("SELECT * FROM BUSHIST WHERE REG_NO = ? ORDER BY TRAN_DT", r["REG_NO"])
    return {"authority": AUTHORITY_NAME, "license_no": r["REG_NO"], "license": REG["name"], "abi": r["UBI_NO"],
            "business_name": r["BUS_NM"].title(), "location": f"{r['SITUS_LN'].title()}, {r['SITUS_CTY'].title()}, AB {r['ZIP_CD']}",
            "activity": legacy.SIC_BACK.get(r["SIC_CD"], "other"),
            "operated_from_residence": r["HOME_FL"] == "Y", "daily_road_traffic": r["TRAF_FL"] == "Y",
            "status": status, "renewal_due": status == "active" and bool(exp) and window_open(exp, on),
            "first_issued_on": _iso(r["ORIG_DT"]), "expires_on": exp.isoformat() if exp else None,
            "events": [{"on_date": _iso(h["TRAN_DT"]), "event": legacy.TRAN.get(h["TRAN_CD"], h["TRAN_CD"]) +
                        (f" — {h['REMARK']}" if h["REMARK"] else ""), "fee_cents": legacy.cents(h["FEE_AMT"])} for h in hist],
            "legacy_record": r}


def _iso(ymd):
    return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}" if ymd else None


def fee_for(home):
    return REG["home_based_fee_cents"] if home else REG["fee_cents"]


def check_authority(request, action, principal):
    ctx = Context.from_headers(request.headers)
    try:
        answer = verify_authority(exchange, ctx, action, principal)
    except ExchangeError as err:
        raise HTTPException(502, {"type": "AuthorityUnavailable", "message": "Could not reach the authority register", "detail": err.body})
    if not answer.get("allowed"):
        raise HTTPException(403, {"type": "NotAuthorized", "message": answer.get("reason"), "authority_check": answer})
    return ctx


def hist(reg_no, code, cents, remark, ctx):
    legacy.db.run("INSERT INTO BUSHIST VALUES (?,?,?,?,?)", reg_no, legacy.ymd(today()), code, legacy.amt(cents),
                  (remark or "")[:40] + (f" TXN {ctx.correlation[-8:]}" if ctx else ""))


def reviews_for(activity, home, traffic):
    out = []
    if traffic and not home:
        out.append(("RD", RULES["reviews"]["road_access"]))
    if activity in RULES["reviews"]:
        out.append(("EH", RULES["reviews"][activity]))
    return out


# --- Exchange API --------------------------------------------------------------------

@app.get(X + "/capabilities")
def capabilities():
    return {"authority": AUTHORITY_NAME, "standard": "absaroka-common-application/0.1",
            "jurisdiction": {**RULES["jurisdiction"], "kind": "county_unincorporated", "place_ids": COVERED},
            "transactions": ["license.apply", "license.renew"], "registration": REG["name"], "term": REG["term"],
            "fees": [{"case": "run from a residence", "fee": money(REG["home_based_fee_cents"])},
                     {"case": "all others", "fee": money(REG["fee_cents"])},
                     {"case": "renewal after June 30", "fee": "+" + money(REG["late_fee_cents"])}],
            "fields": RULES["fields"], "reviewed_activities": {k: v for k, v in RULES["reviews"].items() if k != "road_access"},
            "other_reviews": {"road_access": RULES["reviews"]["road_access"]}, "behind_the_adapter": RULES["legacy_system"]}


@app.get(X + "/licenses")
def licenses(abi: str):
    rows = legacy.db.all("SELECT * FROM BUSREG WHERE UBI_NO = ?", abi)
    return {"authority": AUTHORITY_NAME, "abi": abi, "licenses": [to_standard(r) for r in rows]}


@app.get(X + "/requirements")
def requirements(abi: str):
    items = []
    for r in legacy.db.all("SELECT * FROM BUSREG WHERE UBI_NO = ?", abi):
        v = to_standard(r)
        fee = fee_for(r["HOME_FL"] == "Y")
        renewal_fields = [f for f in RULES["fields"] if f.get("renewal")]
        if v["status"] == "expired":
            items.append({"id": f"county.renew.{r['REG_NO']}", "kind": "license_renewal", "action": "license.renew",
                          "title": f"Renew expired county registration {r['REG_NO']}",
                          "detail": f"Expired {v['expires_on']}. A late fee applies.", "license_no": r["REG_NO"],
                          "fee_cents": fee + REG["late_fee_cents"], "fee": money(fee + REG["late_fee_cents"]),
                          "fields": renewal_fields})
        elif v["renewal_due"]:
            items.append({"id": f"county.renew.{r['REG_NO']}", "kind": "license_renewal", "action": "license.renew",
                          "title": f"Renew county registration {r['REG_NO']}", "detail": f"Expires {v['expires_on']}.",
                          "license_no": r["REG_NO"], "fee_cents": fee, "fee": money(fee), "fields": renewal_fields})
    return {"authority": AUTHORITY_NAME, "abi": abi, "requirements": items}


@app.post(X + "/applications")
def apply(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    ctx = check_authority(request, "license.apply", f"business:{abi}")
    business = body.get("business") or {}
    addr = business.get("principal_address") or {}
    if addr.get("place_id") not in COVERED:
        place = PLACES.get(addr.get("place_id"), {}).get("name", addr.get("place_id"))
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "rejected", ctx,
                                    messages=[f"{place} is not in unincorporated Kettle Butte County."]), status_code=422)
    entity = registry_entity(exchange, abi, ctx)
    if not entity:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "rejected", ctx,
                                    messages=[f"The Secretary of State has no business {abi}."]), status_code=422)
    fields = body.get("fields") or {}
    missing = [f["label"] for f in RULES["fields"] if f["required"] and fields.get(f["id"]) is None]
    if missing:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "requires_action", ctx,
                                    messages=[f"{m} is required" for m in missing],
                                    next_steps=["Answer the county's questions and submit again."]), status_code=409)
    if any(r["STAT_CD"] in ("A", "P") for r in legacy.db.all("SELECT * FROM BUSREG WHERE UBI_NO = ?", abi)):
        return JSONResponse(receipt(AUTHORITY_NAME, "license.apply", "rejected", ctx,
                                    messages=["The business already has a county registration."]), status_code=422)
    activity = (business.get("activity") or entity.get("activity") or {}).get("code") or "other"
    home, traffic = bool(fields["operated_from_residence"]), bool(fields["daily_road_traffic"])
    reviews = reviews_for(activity, home, traffic)
    fee = fee_for(home)
    reg_no = legacy.next_reg_no()
    # Translate the standard request into the old file's record. The old file has no ZIP+4 field, so the add-on is dropped.
    record = {"REG_NO": reg_no, "UBI_NO": abi, "BUS_NM": entity["name"].upper()[:30], "SITUS_LN": addr["line1"].upper()[:30],
              "SITUS_CTY": PLACES[addr["place_id"]]["name"].upper(), "ZIP_CD": addr["zip"][:5], "SIC_CD": legacy.SIC.get(activity, "ZZ"),
              "HOME_FL": "Y" if home else "N", "TRAF_FL": "Y" if traffic else "N", "APN": (fields.get("parcel_number") or None),
              "STAT_CD": "P" if reviews else "A", "ORIG_DT": None if reviews else legacy.ymd(today()),
              "EXP_DT": None if reviews else legacy.ymd(term_end(today())), "FEE_AMT": legacy.amt(fee)}
    legacy.db.run("INSERT INTO BUSREG VALUES (" + ",".join("?" * len(record)) + ")", *record.values())
    hist(reg_no, "NEW", fee, "VIA STATE EXCHANGE", ctx)
    for code, _ in reviews:
        legacy.db.run("INSERT INTO PENDQ (REG_NO, Q_CD, Q_DT, Q_STAT) VALUES (?,?,?,?)", reg_no, code, legacy.ymd(today()), "OPEN")
    if reviews:
        return receipt(AUTHORITY_NAME, "license.apply", "pending", ctx, fee_cents=fee,
                       record={"license_no": reg_no, "status": "pending_review", "legacy_record": record},
                       messages=[f"County registration {reg_no} received."] + [r for _, r in reviews],
                       next_steps=["The county will contact the business to complete its review."])
    return receipt(AUTHORITY_NAME, "license.apply", "approved", ctx, fee_cents=fee,
                   record={"license_no": reg_no, "status": "active", "expires_on": term_end(today()).isoformat(), "legacy_record": record},
                   messages=[f"Kettle Butte County business registration {reg_no} issued, valid through {term_end(today()).isoformat()}."])


@app.post(X + "/renewals")
def renew(request: Request, body: dict = Body(...)):
    abi = body.get("abi", "")
    ctx = check_authority(request, "license.renew", f"business:{abi}")
    rows = [r for r in legacy.db.all("SELECT * FROM BUSREG WHERE UBI_NO = ?", abi)
            if to_standard(r)["status"] == "expired" or to_standard(r)["renewal_due"]]
    if not rows:
        return JSONResponse(receipt(AUTHORITY_NAME, "license.renew", "rejected", ctx,
                                    messages=["No county registration for this business is due for renewal."]), status_code=422)
    r = rows[0]
    fields = body.get("fields") or {}
    home = fields.get("operated_from_residence", r["HOME_FL"] == "Y")
    traffic = fields.get("daily_road_traffic", r["TRAF_FL"] == "Y")
    late = to_standard(r)["status"] == "expired"
    fee = fee_for(home) + (REG["late_fee_cents"] if late else 0)
    exp = term_end(today())
    legacy.db.run("UPDATE BUSREG SET HOME_FL = ?, TRAF_FL = ?, EXP_DT = ?, FEE_AMT = ? WHERE REG_NO = ?",
                  "Y" if home else "N", "Y" if traffic else "N", legacy.ymd(exp), legacy.amt(fee), r["REG_NO"])
    hist(r["REG_NO"], "LRN" if late else "RNW", fee, "VIA STATE EXCHANGE", ctx)
    return receipt(AUTHORITY_NAME, "license.renew", "approved", ctx, fee_cents=fee,
                   record={"license_no": r["REG_NO"], "status": "active", "expires_on": exp.isoformat()},
                   messages=[f"County registration {r['REG_NO']} renewed through {exp.isoformat()}."] + (["Includes a late fee."] if late else []))


# --- Agency console: the county's clerks still work the old queue ------------------------

@app.get("/admin/reviews")
def reviews(status: str = "pending"):
    q = legacy.db.all("SELECT q.*, b.BUS_NM, b.UBI_NO FROM PENDQ q JOIN BUSREG b ON b.REG_NO = q.REG_NO WHERE q.Q_STAT = ?",
                      "OPEN" if status == "pending" else status.upper())
    labels = {"RD": RULES["reviews"]["road_access"], "EH": "Environmental health review"}
    return {"reviews": [{"review_id": str(r["Q_NO"]), "abi": r["UBI_NO"], "business_name": r["BUS_NM"].title(), "ref": r["REG_NO"],
                         "kind": r["Q_CD"], "reason": labels.get(r["Q_CD"], r["Q_CD"]), "status": "pending",
                         "created_at": _iso(r["Q_DT"])} for r in q]}


@app.post("/admin/reviews/{review_id}/{decision}")
def decide(review_id: str, decision: str):
    q = legacy.db.one("SELECT * FROM PENDQ WHERE Q_NO = ? AND Q_STAT = 'OPEN'", int(review_id))
    if not q or decision not in ("approve", "deny"):
        raise HTTPException(404, "No open queue item with that number")
    legacy.db.run("UPDATE PENDQ SET Q_STAT = ? WHERE Q_NO = ?", "DONE" if decision == "approve" else "DENY", q["Q_NO"])
    open_left = legacy.db.one("SELECT COUNT(*) AS n FROM PENDQ WHERE REG_NO = ? AND Q_STAT = 'OPEN'", q["REG_NO"])["n"]
    if decision == "deny":
        legacy.db.run("UPDATE BUSREG SET STAT_CD = 'D' WHERE REG_NO = ?", q["REG_NO"])
        hist(q["REG_NO"], "DNY", 0, f"{q['Q_CD']} REVIEW", None)
    elif not open_left:
        legacy.db.run("UPDATE BUSREG SET STAT_CD = 'A', ORIG_DT = ?, EXP_DT = ? WHERE REG_NO = ?",
                      legacy.ymd(today()), legacy.ymd(term_end(today())), q["REG_NO"])
        hist(q["REG_NO"], "APV", 0, f"{q['Q_CD']} REVIEW", None)
    return {"review_id": review_id, "status": "approved" if decision == "approve" else "denied", "open_items_left": open_left}


@app.get("/admin/summary")
def admin_summary():
    counts = {}
    for r in legacy.db.all("SELECT * FROM BUSREG"):
        s = to_standard(r)["status"]
        counts[s] = counts.get(s, 0) + 1
    return {"authority": AUTHORITY_NAME, "database": legacy.db.path.name, "registrations_by_status": counts,
            "pending_reviews": reviews()["reviews"],
            "legacy_sample": legacy.db.all("SELECT * FROM BUSREG ORDER BY rowid DESC LIMIT 8"),
            "recent_history": legacy.db.all("SELECT * FROM BUSHIST ORDER BY rowid DESC LIMIT 20"), "rules": RULES}
