"""Shared pieces every participant uses: settings, the demo clock, storage, the
transaction context and the exchange client.

Nothing here is specific to one agency. Each agency keeps its own database and its
own rules; this module only gives them a common way to talk through the exchange.
"""
import hashlib
import json
import os
import random
import re
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("ABX_DATA", ROOT / "var"))
ABSAROKA = json.loads((ROOT / "data" / "absaroka.json").read_text())
INSTANCE = os.environ.get("ABX_INSTANCE", "AB")

# Headers that carry the transaction context between participants. X-Road passes
# headers it does not own through unchanged, so these work over the reference
# router and over real Security Servers alike.
H_CORRELATION = "X-Absaroka-Correlation"
H_PRINCIPAL = "X-Absaroka-Principal"
H_ACTOR = "X-Absaroka-Actor"
H_GRANT = "X-Absaroka-Grant"
H_ACTION = "X-Absaroka-Action"
CONTEXT_HEADERS = (H_CORRELATION, H_PRINCIPAL, H_ACTOR, H_GRANT, H_ACTION)


def today():
    """The demo clock. ABX_TODAY fixes it, so statuses and due dates are reproducible."""
    fixed = os.environ.get("ABX_TODAY")
    return date.fromisoformat(fixed) if fixed else date.today()


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def money(cents):
    return f"${cents / 100:,.2f}"


# --- Storage -------------------------------------------------------------------------

class Store:
    """A participant's own SQLite database. No participant opens another's file."""

    def __init__(self, name, schema):
        DATA.mkdir(parents=True, exist_ok=True)
        self.path = DATA / f"{name}.sqlite"
        self.schema = schema
        self.lock = threading.Lock()
        with self.connect() as db:
            db.executescript(schema)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        finally:
            db.close()

    def all(self, sql, *args):
        with self.connect() as db:
            return [dict(r) for r in db.execute(sql, args).fetchall()]

    def one(self, sql, *args):
        with self.connect() as db:
            row = db.execute(sql, args).fetchone()
            return dict(row) if row else None

    def run(self, sql, *args):
        with self.lock, self.connect() as db:
            return db.execute(sql, args).lastrowid


# --- Places --------------------------------------------------------------------------

PLACES = {p["id"]: p for p in ABSAROKA["places"]}
COUNTIES = {c["id"]: c for c in ABSAROKA["counties"]}


# --- ZIP and ZIP+4 ---------------------------------------------------------------------
# Many Absaroka places share a ZIP code, so a five-digit ZIP does not say which city (if any)
# a business answers to. Each place has its own ZIP+4 add-on ranges (absaroka.json 0.3), so a
# full ZIP+4 does.

def split_zip(value):
    """'57805-8812' or '578058812' -> ('57805', '8812'); '57805' -> ('57805', None); otherwise None."""
    m = re.fullmatch(r"(\d{5})(?:-?(\d{4}))?", (value or "").strip())
    return (m.group(1), m.group(2)) if m else None


def place_for_zip4(zip5, add_on):
    """The place a ZIP+4 names, or None (reserved for PO boxes and firms, or unused)."""
    for p in ABSAROKA["places"]:
        low, high = p.get("zip4", {}).get(zip5, (None, None))
        if low and low <= add_on <= high:
            return p["id"]
    return None


def places_for_zip(zip5):
    return [p["id"] for p in ABSAROKA["places"] if zip5 in p["zips"]]


def address_problem(zip_value, place_id):
    """Why this ZIP (or ZIP+4) does not fit this place, or None."""
    parts = split_zip(zip_value)
    if not parts:
        return f"{zip_value!r} is not a ZIP code (12345 or 12345-6789)"
    zip5, add_on = parts
    if place_id not in PLACES:
        return f"unknown place {place_id}"
    if zip5 not in PLACES[place_id]["zips"]:
        return f"ZIP code {zip5} does not serve {PLACES[place_id]['name']}"
    if add_on:
        named = place_for_zip4(zip5, add_on)
        if named and named != place_id:
            return f"ZIP+4 {zip5}-{add_on} is in {PLACES[named]['name']}, not {PLACES[place_id]['name']}"
        if not named and add_on < ABSAROKA["state"]["zip4"]["reserved"][0]:
            return f"ZIP+4 {zip5}-{add_on} is not assigned"
    return None


def example_zip4(zip5, place_id, key):
    """A plausible street ZIP+4 for an address in this place (stable for the same key)."""
    low, high = PLACES[place_id]["zip4"][zip5]
    return f"{zip5}-{random.Random(f'zip4-{key}').randint(int(low), int(high)):04d}"


def place_label(place_id):
    p = PLACES[place_id]
    return f"{p['name']}, {COUNTIES[p['county']]['name']}"


# --- Trace ---------------------------------------------------------------------------
# Demo instrumentation, not part of the architecture: every participant appends what it
# sent and received to a shared trace so the portal can show the message flow. In a
# real deployment each Security Server keeps its own signed message log instead.

TRACE_LOCK = threading.Lock()


def trace(participant, event):
    DATA.mkdir(parents=True, exist_ok=True)
    event = {"at": now_iso(), "t": time.time(), "participant": participant, **event}
    with TRACE_LOCK, open(DATA / "trace.jsonl", "a") as f:
        f.write(json.dumps(event) + "\n")


def read_trace(correlation):
    path = DATA / "trace.jsonl"
    if not path.exists():
        return []
    out = []
    with open(path) as f:
        for line in f:
            if correlation in line:
                e = json.loads(line)
                if e.get("correlation") == correlation:
                    out.append(e)
    return sorted(out, key=lambda e: e["t"])


# --- Transaction context -------------------------------------------------------------

class Context:
    """Who is acting, for whom, under what authority, as part of which transaction."""

    def __init__(self, principal, actor, action, grant=None, correlation=None):
        self.principal = principal
        self.actor = actor
        self.action = action
        self.grant = grant or ""
        self.correlation = correlation or new_id("txn")

    @classmethod
    def from_headers(cls, headers):
        return cls(headers.get(H_PRINCIPAL, ""), headers.get(H_ACTOR, ""), headers.get(H_ACTION, ""),
                   headers.get(H_GRANT, ""), headers.get(H_CORRELATION) or new_id("txn"))

    def headers(self, action=None):
        return {H_CORRELATION: self.correlation, H_PRINCIPAL: self.principal, H_ACTOR: self.actor,
                H_GRANT: self.grant, H_ACTION: action or self.action}

    def with_action(self, action, principal=None):
        return Context(principal or self.principal, self.actor, action, self.grant, self.correlation)

    def as_dict(self):
        return {"principal": self.principal, "actor": self.actor, "action": self.action,
                "grant": self.grant or None, "correlation": self.correlation}


# --- Exchange client -----------------------------------------------------------------

class ExchangeError(Exception):
    def __init__(self, status, body):
        self.status, self.body = status, body
        super().__init__(f"exchange returned {status}: {body}")


class Exchange:
    """Calls other participants' services through the exchange.

    The URL scheme is X-Road's REST message protocol:
        {exchange}/r1/{instance}/{class}/{member}/{subsystem}/{service}/{path}
    with the caller identified by the X-Road-Client header. `exchange` is the
    reference router in local mode, or the caller's own Security Server
    (for example http://ss1:8080) in X-Road mode.
    """

    def __init__(self, participant, client_id):
        self.participant = participant
        self.client_id = client_id          # e.g. "GOV/SOS/PORTAL", without the instance
        env = "ABX_EXCHANGE_" + participant.upper().replace("-", "_")
        self.base = os.environ.get(env) or os.environ.get("ABX_EXCHANGE", "http://127.0.0.1:8100")
        self.http = httpx.Client(timeout=30)

    def call(self, method, service, path, ctx=None, params=None, body=None, action=None):
        """service is "GOV/DOR/TAX/tax"; path is the service-relative path."""
        url = f"{self.base}/r1/{INSTANCE}/{service}{path}"
        headers = {"X-Road-Client": f"{INSTANCE}/{self.client_id}", "Accept": "application/json"}
        if ctx:
            headers.update(ctx.headers(action))
        content = json.dumps(body).encode() if body is not None else None
        if content is not None:
            headers["Content-Type"] = "application/json"
        started = time.time()
        try:
            r = self.http.request(method, url, params=params, content=content, headers=headers)
        except httpx.HTTPError as e:
            trace(self.participant, {"kind": "sent", "correlation": ctx.correlation if ctx else None,
                                     "client": self.client_id, "service": service, "method": method, "path": path,
                                     "status": None, "error": str(e), "action": action or (ctx.action if ctx else None)})
            raise ExchangeError(503, {"type": "Client.NetworkError", "message": str(e)})
        try:
            data = r.json()
        except ValueError:
            data = {"raw": r.text[:500]}
        trace(self.participant, {
            "kind": "sent", "correlation": ctx.correlation if ctx else None, "client": self.client_id,
            "service": service, "method": method, "path": path, "status": r.status_code,
            "ms": round((time.time() - started) * 1000), "xroad_id": r.headers.get("X-Road-Id"),
            "request_hash": hashlib.sha256(content or b"").hexdigest()[:16],
            "action": action or (ctx.action if ctx else None), "request": body, "response": data,
            "principal": ctx.principal if ctx else None, "actor": ctx.actor if ctx else None,
            "grant": (ctx.grant or None) if ctx else None,
        })
        if r.status_code >= 400:
            raise ExchangeError(r.status_code, data)
        return data

    def get(self, service, path, ctx=None, **params):
        return self.call("GET", service, path, ctx, params={k: v for k, v in params.items() if v is not None})

    def post(self, service, path, body, ctx=None, action=None):
        return self.call("POST", service, path, ctx, body=body, action=action)

    def list_clients(self):
        """X-Road metaservice: members and subsystems in the instance."""
        r = self.http.get(f"{self.base}/listClients", headers={"Accept": "application/json"})
        r.raise_for_status()
        return r.json()


def receiving_middleware(app, participant):
    """Records each request a provider receives through the exchange in the trace."""

    @app.middleware("http")
    async def _trace(request, call_next):
        if not request.url.path.startswith("/x/"):
            return await call_next(request)
        response = await call_next(request)
        trace(participant, {
            "kind": "received", "correlation": request.headers.get(H_CORRELATION),
            "client": request.headers.get("X-Road-Client"), "method": request.method,
            "path": request.url.path, "status": response.status_code,
            "action": request.headers.get(H_ACTION), "actor": request.headers.get(H_ACTOR),
            "principal": request.headers.get(H_PRINCIPAL), "grant": request.headers.get(H_GRANT) or None,
        })
        return response


# --- Authority check -----------------------------------------------------------------

AUTHORITY = "GOV/SOS/AUTHORITY/grants"


def verify_authority(exchange, ctx, action, principal=None):
    """Every agency asks the register itself before acting; none takes the caller's word.

    Returns the register's answer: {"allowed": bool, "basis": ..., "reason": ...}.
    """
    return exchange.get(AUTHORITY, "/verify", ctx.with_action("authority.verify"),
                        principal=principal or ctx.principal, actor=ctx.actor, action=action, grant=ctx.grant or None)


# --- Receipts ------------------------------------------------------------------------

def receipt(authority, action, status, ctx, record=None, fee_cents=0, messages=None, next_steps=None):
    """The common receipt every authority returns. Status is one of:
    approved, pending, requires_action, rejected."""
    return {
        "receipt_id": new_id("rcpt"),
        "authority": authority,
        "action": action,
        "status": status,
        "received_at": now_iso(),
        "correlation": ctx.correlation,
        "principal": ctx.principal,
        "actor": ctx.actor,
        "grant": ctx.grant or None,
        "record": record or {},
        "fee": {"cents": fee_cents, "display": money(fee_cents), "collected": False},
        "messages": messages or [],
        "next_steps": next_steps or [],
    }


# --- Absaroka Business Identifier ------------------------------------------------------
# One identifier follows a business to every authority, as Washington's UBI and
# Finland's Business ID do. The format and check digit follow the Finnish Business ID:
# seven digits, a hyphen, and a modulus-11 check digit.

ABI_WEIGHTS = (7, 9, 10, 5, 8, 4, 2)


def abi_check_digit(digits):
    r = sum(int(d) * w for d, w in zip(digits, ABI_WEIGHTS)) % 11
    if r == 1:
        return None          # this base is never issued
    return 0 if r == 0 else 11 - r


def make_abi(rng):
    while True:
        digits = f"{rng.randrange(1000000, 9999999)}"
        check = abi_check_digit(digits)
        if check is not None:
            return f"{digits}-{check}"


def valid_abi(abi):
    if len(abi) != 9 or abi[7] != "-" or not abi[:7].isdigit() or not abi[8].isdigit():
        return False
    return abi_check_digit(abi[:7]) == int(abi[8])


# --- Review queue ----------------------------------------------------------------------
# Some filings need a person at the authority to decide. Each authority keeps its own
# queue in its own database; the decision is the authority's alone.

REVIEW_SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
  review_id TEXT PRIMARY KEY, abi TEXT, business_name TEXT, ref TEXT, kind TEXT NOT NULL, reason TEXT NOT NULL,
  status TEXT NOT NULL, created_at TEXT NOT NULL, decided_at TEXT, note TEXT, correlation TEXT
);
"""


def add_review_routes(app, store, on_decide):
    """Agency console routes. Internal to the authority: not published on the exchange."""
    from fastapi import HTTPException

    @app.get("/admin/reviews")
    def reviews(status: str = "pending"):
        return {"reviews": store.all("SELECT * FROM reviews WHERE status = ? ORDER BY created_at DESC", status)}

    @app.post("/admin/reviews/{review_id}/{decision}")
    def decide(review_id: str, decision: str, note: str = ""):
        if decision not in ("approve", "deny"):
            raise HTTPException(422, "decision must be approve or deny")
        r = store.one("SELECT * FROM reviews WHERE review_id = ?", review_id)
        if not r or r["status"] != "pending":
            raise HTTPException(404, "No pending review with that id")
        status = "approved" if decision == "approve" else "denied"
        store.run("UPDATE reviews SET status = ?, decided_at = ?, note = ? WHERE review_id = ?", status, now_iso(), note, review_id)
        on_decide(r, status)
        return store.one("SELECT * FROM reviews WHERE review_id = ?", review_id)


def open_review(store, abi, name, ref, kind, reason, ctx):
    rid = new_id("rev")
    store.run("INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?,?,?,?)", rid, abi, name, ref, kind, reason, "pending",
              now_iso(), None, None, ctx.correlation)
    return rid


def registry_entity(exchange, abi, ctx):
    """Ask the Secretary of State about a business. Returns None if it does not exist."""
    try:
        return exchange.get("GOV/SOS/REGISTRY/registry", f"/entities/{abi}", ctx.with_action("registry.read"))
    except ExchangeError as e:
        if e.status == 404:
            return None
        raise
