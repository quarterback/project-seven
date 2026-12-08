"""Durable, local transaction journal. No network or authorization engine."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

VERSION = "p7.transaction/0.1"
PROCESSOR = {"validated", "attempt_started", "submitted", "delivery_uncertain", "failed_before_send"}
INSTITUTION = {"not_received", "acknowledged", "accepted", "pending", "fulfilled", "denied", "cancelled", "failed"}
PRINCIPAL = {"confirmed", "disputed", "dispute_withdrawn", "cancel_requested"}
AGENT = {"reported_fulfilled"}
OFFICIAL = {"acknowledged", "accepted", "pending", "fulfilled", "denied", "cancelled", "failed"}
TERMINAL = {"fulfilled", "denied", "cancelled", "failed"}
RANK = {"acknowledged": 1, "accepted": 2, "pending": 3}
ATTEMPT_EVENTS = {"attempt_started", "submitted", "delivery_uncertain", "not_received"} | OFFICIAL

class TransactionError(ValueError):
    pass

class Conflict(TransactionError):
    """A reused identifier has different content."""
    pass

class InvalidTransition(TransactionError):
    """A receipt cannot be applied to the current transaction."""
    pass

def _require(condition, message):
    if not condition:
        raise InvalidTransition(message)

def _string(value, field):
    if not isinstance(value, str) or not value.strip():
        raise TransactionError(field + " must be a nonempty string")
    return value

def _time(value):
    _string(value, "timestamp")
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if d.utcoffset() is None:
            raise ValueError()
    except ValueError as exc:
        raise TransactionError("timestamp must be ISO 8601 with a timezone") from exc
    return value

def _json(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (ValueError, TypeError) as exc:
        raise TransactionError("request and receipts must be JSON data") from exc

def _project(tx, receipts):
    status = "created"
    official = None
    ref = None
    attempts = {}
    active = None
    uncertain = False
    disputes = {}
    confirmed = []
    claims = []
    conflicts = []
    cancellation_requested = False
    authority_ref = None
    terminal_receipts = {}
    for e in receipts:
        k, a = e["kind"], e.get("attempt_id")
        if k == "validated":
            status = "validated"
            authority_ref = e["reference"]
        elif k == "attempt_started":
            active = a
            attempts[a] = "in_flight"
            uncertain = True  # journal written before external call; crash is ambiguous
        elif k == "submitted":
            if attempts[a] not in ("not_received", "received"):
                attempts[a] = "submitted"
                uncertain = True  # delivery not yet established
            if official is None and status != "failed":
                status = "submitted"
        elif k == "delivery_uncertain":
            if attempts[a] not in ("not_received", "received"):
                attempts[a] = "uncertain"
                uncertain = True
        elif k == "not_received":
            if attempts[a] != "received":
                attempts[a] = "not_received"
                if a == active and official is None:
                    uncertain = False
            else:
                conflicts.append({"code": "DELIVERY_ASSERTIONS_CONFLICT", "receipt_id": e["id"], "attempt_id": a})
        elif k in OFFICIAL:
            if attempts[a] == "not_received":
                conflicts.append({"code": "DELIVERY_ASSERTIONS_CONFLICT", "receipt_id": e["id"], "attempt_id": a})
            attempts[a] = "received"
            uncertain = False
            if ref is None:
                ref = e["reference"]
            if ref != e["reference"]:
                conflicts.append({"code": "INSTITUTION_REFERENCE_CONFLICT", "receipt_id": e["id"],
                                  "expected": ref, "asserted": e["reference"]})
            if k in TERMINAL:
                terminal_receipts.setdefault(k, []).append(e["id"])
                if official not in TERMINAL:
                    official = k
            elif official not in TERMINAL and (official is None or RANK[k] > RANK[official]):
                official = k
            status = official
        elif k == "failed_before_send":
            status = "failed"
        elif k == "reported_fulfilled":
            claims.append(e["id"])
        elif k == "confirmed":
            confirmed.append(e["id"])
        elif k == "disputed":
            disputes[e["id"]] = e
        elif k == "dispute_withdrawn":
            disputes.pop(e["reference"], None)
        elif k == "cancel_requested":
            cancellation_requested = True
    if len(terminal_receipts) > 1:
        conflicts.append({"code": "INSTITUTION_OUTCOME_CONFLICT", "outcomes": terminal_receipts})
    # A late receipt for an old attempt cannot settle a newer in-flight attempt.
    uncertain = active is not None and attempts[active] in ("in_flight", "submitted", "uncertain")
    findings = list(conflicts)
    if uncertain:
        findings.append({"code": "DELIVERY_UNCONFIRMED", "attempt_id": active})
    if claims and official != "fulfilled":
        findings.append({"code": "AGENT_FULFILLMENT_UNSUPPORTED", "receipt_ids": claims})
    if disputes:
        findings.append({"code": "RESIDENT_DISPUTE_OPEN", "receipt_ids": list(disputes)})
    # A conflicting official outcome is never silently replaced by a later assertion.
    effective = "disputed" if disputes or conflicts else status
    retry = bool(official is None and not conflicts and not disputes and not uncertain and
                 active and attempts[active] == "not_received" and status != "failed")
    return {"schema": VERSION, "transaction": tx, "status": effective,
            "institution_status": official if len(terminal_receipts) <= 1 else None,
            "institution_reference": ref, "institution_terminal_assertions": terminal_receipts,
            "delivery_uncertain": uncertain, "active_attempt": active, "attempts": attempts,
            "retry_eligible": retry, "authority_reference": authority_ref,
            "open_disputes": list(disputes), "resident_confirmations": confirmed,
            "cancellation_requested": cancellation_requested, "findings": findings,
            "receipts": receipts}

class Ledger:
    """SQLite journal. The caller authenticates actors and supplies verified receipts.

    Use a persistent local file; do not put this store on an unsafe shared filesystem.
    Each mutation is serialized by BEGIN IMMEDIATE. This is not a distributed lock.
    """
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path == ":memory:" or not self.path.strip():
            raise TransactionError("a persistent database path is required")
        with self._db(write=True) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS transactions (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL UNIQUE, body TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS receipts (
                seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE,
                transaction_id TEXT NOT NULL REFERENCES transactions(id), body TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS receipt_transaction ON receipts(transaction_id,seq)")

    @contextmanager
    def _db(self, write=False):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, *, principal, processor, institution, agent, action,
               delegation_id, idempotency_key, request, timestamp):
        """Return existing transaction on exact replay; reject changed requests under the same key."""
        identity = dict(principal=principal, processor=processor, institution=institution, agent=agent)
        for k,v in identity.items():
            _string(v,k)
        if len(set(identity.values())) != len(identity):
            raise TransactionError("participant identities must be distinct in v0.1")
        for k,v in (("action",action),("delegation_id",delegation_id),("idempotency_key",idempotency_key)):
            _string(v,k)
        if not isinstance(request,dict):
            raise TransactionError("request must be a JSON object")
        _time(timestamp)
        immutable = dict(**identity, action=action, delegation_id=delegation_id,
                         idempotency_key=idempotency_key, request=request)
        scope = _json([principal,processor,institution,action,idempotency_key])
        with self._db(write=True) as db:
            row = db.execute("SELECT body FROM transactions WHERE scope=?", (scope,)).fetchone()
            if row:
                tx = json.loads(row[0])
                old = {k:v for k,v in tx.items() if k not in ("id","created_at")}
                if _json(old) != _json(immutable):
                    raise Conflict("idempotency key already belongs to a different request")
                return tx
            tx = dict(**immutable, id=str(uuid4()), created_at=timestamp)
            db.execute("INSERT INTO transactions VALUES(?,?,?)", (tx["id"],scope,_json(tx)))
            return json.loads(_json(tx))

    @staticmethod
    def _load(db, tx_id):
        row = db.execute("SELECT body FROM transactions WHERE id=?", (tx_id,)).fetchone()
        if not row:
            raise TransactionError("unknown transaction")
        events = [json.loads(r[0]) for r in db.execute(
            "SELECT body FROM receipts WHERE transaction_id=? ORDER BY seq", (tx_id,))]
        return json.loads(row[0]), events

    def snapshot(self, tx_id):
        with self._db() as db:
            tx, receipts = self._load(db,tx_id)
            return _project(tx,receipts)

    def append(self, tx_id, *, receipt_id, actor, kind, timestamp, attempt_id=None,
               reference=None, evidence_refs=(), integrity_ref=None, note=None):
        """Append an attributed receipt. Actor is an authenticated host assertion, not a credential."""
        for k,v in (("receipt_id",receipt_id),("actor",actor),("kind",kind)):
            _string(v,k)
        _time(timestamp)
        for k,v in (("attempt_id",attempt_id),("reference",reference),("integrity_ref",integrity_ref),("note",note)):
            if v is not None:
                _string(v,k)
        if not isinstance(evidence_refs,(tuple,list)) or any(not isinstance(x,str) or not x.strip() for x in evidence_refs):
            raise TransactionError("evidence_refs must be a list of nonempty strings")
        with self._db(write=True) as db:
            tx, events = self._load(db,tx_id)
            event = {"schema": VERSION, "id": receipt_id, "transaction_id": tx_id,
                     "delegation_id": tx["delegation_id"], "actor": actor, "kind": kind,
                     "timestamp": timestamp, "attempt_id": attempt_id, "reference": reference,
                     "evidence_refs": list(evidence_refs), "integrity_ref": integrity_ref, "note": note}
            encoded = _json(event)
            previous = db.execute("SELECT body FROM receipts WHERE id=?", (receipt_id,)).fetchone()
            if previous:
                if previous[0] != encoded:
                    raise Conflict("receipt ID already exists with different content")
                return _project(tx, events)
            roles = {"processor":PROCESSOR,"institution":INSTITUTION,"principal":PRINCIPAL,"agent":AGENT}
            _require(any(actor == tx[role] and kind in kinds for role,kinds in roles.items()),
                     "actor cannot issue this kind of receipt")
            state = _project(tx,events)
            self._validate(state,event)
            db.execute("INSERT INTO receipts(id,transaction_id,body) VALUES(?,?,?)", (receipt_id,tx_id,encoded))
            return _project(tx,events+[event])

    @staticmethod
    def _validate(s,e):
        k,a,ref = e["kind"],e["attempt_id"],e["reference"]
        attempts,active,official = s["attempts"],s["active_attempt"],s["institution_status"]
        if k in ATTEMPT_EVENTS:
            _require(bool(a),"attempt_id required")
        else:
            _require(a is None,"attempt_id not valid for this receipt")
        if k == "validated":
            _require(s["status"] == "created" and bool(ref),"validation requires a trusted authorization record reference and a created transaction")
        elif k == "attempt_started":
            _require(bool(s["authority_reference"]) and a not in attempts,"new attempt requires prior validation and unique attempt ID")
            _require((not attempts and s["status"]=="validated") or s["retry_eligible"],
                     "cannot resend an unresolved or completed transaction; reconcile first")
        elif k in {"submitted","delivery_uncertain","not_received"} | OFFICIAL:
            _require(a in attempts,"unknown submission attempt")
            if k in OFFICIAL:
                _require(bool(ref),"institutional transaction reference required")
            if k == "not_received":
                _require(bool(ref),"institutional lookup reference required")
        elif k == "failed_before_send":
            _require(not attempts and s["status"] in ("created","validated"),"cannot declare failure after an attempt; delivery may be uncertain")
        elif k == "confirmed":
            _require(official == "fulfilled" and s["status"]=="fulfilled","confirmation requires undisputed official fulfillment")
        elif k == "disputed":
            _require(bool(attempts) and bool(e["note"]),"dispute requires an attempted transaction and explanation")
        elif k == "dispute_withdrawn":
            _require(ref in s["open_disputes"],"reference must name an open dispute receipt")
        elif k == "cancel_requested":
            _require(bool(attempts),"cancellation request requires an attempted transaction")
