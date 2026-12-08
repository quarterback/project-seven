"""Reference host adapter, not part of the dependency-free journal package.

Only trusted host code may construct the authorization context or access the
ledger directly. This demo uses a single dispatch owner, no network transport.
"""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
from uuid import uuid4

PINNED_TRAFFICLYTE = "52baec3cf93a7bebba1ae9a4193472907ef573a2"
SCRIPT = Path(__file__).with_name("evaluate.mjs")
ROUTES = {"execute", "verify", "escalate", "specialist", "deny"}

class GateError(RuntimeError):
    pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def resource(tx):
    # Bind authorization to the actual processor, destination, delegation and
    # request content. Grant creation must use an independently approved scope.
    scope = {k:tx[k] for k in ("processor", "institution", "delegation_id", "request")}
    return "p7:sha256:" + hashlib.sha256(canonical(scope).encode()).hexdigest()

def proposal(tx):
    # This specific adapter handles non-monetary Open311 submissions only.
    if tx["action"] != "open311.submit":
        raise GateError("unsupported action for Open311 adapter")
    return {"id":tx["id"], "principal":tx["principal"], "agent":tx["agent"],
            "action":tx["action"], "resource":resource(tx),
            "amountMinor":0, "currency":"USD"}

def binding(p, policy):
    return json.dumps(["trafficlyte/0.1",policy["id"],policy["version"],p["id"],
                       p["principal"],p["agent"],p["action"],p["resource"],0,"USD"],
                      ensure_ascii=False,separators=(",",":"))

def stamp(now):
    return datetime.fromtimestamp(now/1000, timezone.utc).isoformat()

class Processor:
    def __init__(self, ledger, sdk_path, *, node="node"):
        self.ledger=ledger
        self.sdk_path=Path(sdk_path).resolve()
        self.node=node
        with sqlite3.connect(ledger.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS trafficlyte_decisions (
                id TEXT PRIMARY KEY, transaction_id TEXT NOT NULL,
                stage TEXT NOT NULL, engine_revision TEXT NOT NULL, body TEXT NOT NULL
            )""")

    def evaluate(self, tx_id, stage, context, *, now):
        if stage not in ("processor", "institution"):
            raise GateError("invalid evaluation stage")
        tx=self.ledger.snapshot(tx_id)["transaction"]
        p=proposal(tx)
        # Context is supplied by the trusted host; caller cannot override the
        # proposal or time via extra context keys. The SDK evaluates all rules.
        expected={"policy","grants","assessment","evidence","reviews"}
        if set(context)!=expected:
            raise GateError("invalid authorization context")
        selected=dict(context)
        selected["grants"]=[g for g in context["grants"] if g["id"]==tx["delegation_id"]]
        data={**selected,"proposal":p,"now":now}
        try:
            result=subprocess.run([self.node,str(SCRIPT),str(self.sdk_path)],
                input=canonical(data),text=True,capture_output=True,timeout=15,check=True)
            receipt=json.loads(result.stdout)
            if (receipt["schemaVersion"]!="0.1" or receipt["proposalId"]!=tx_id
                or receipt["binding"]!=binding(p,context["policy"])
                or receipt["policyId"]!=context["policy"]["id"]
                or receipt["policyVersion"]!=context["policy"]["version"]
                or receipt["evaluatedAt"]!=now or receipt["route"] not in ROUTES
                or receipt["executionAllowed"] is not (receipt["route"]=="execute")):
                raise ValueError("receipt does not match evaluation")
        except (OSError,subprocess.SubprocessError,ValueError,TypeError,KeyError) as exc:
            raise GateError("Trafficlyte evaluation failed; do not dispatch") from exc
        decision_id="tl-"+str(uuid4())
        with sqlite3.connect(self.ledger.path) as db:
            db.execute("INSERT INTO trafficlyte_decisions VALUES(?,?,?,?,?)",
                (decision_id,tx_id,stage,PINNED_TRAFFICLYTE,canonical(receipt)))
        return {"id":decision_id,"stage":stage,"receipt":receipt}

    def decisions(self, tx_id):
        with sqlite3.connect(self.ledger.path) as db:
            rows=db.execute("SELECT id,stage,engine_revision,body FROM trafficlyte_decisions WHERE transaction_id=? ORDER BY rowid",(tx_id,))
            return [{"id":r[0],"stage":r[1],"engine_revision":r[2],"receipt":json.loads(r[3])} for r in rows]

    def begin(self, tx_id, attempt_id, context, *, now):
        """Re-evaluate on every attempted dispatch, including retries.

        A successful return is a recorded attempt, not a sent request. Host
        code owns the actual send and must prevent concurrent dispatch/replay.
        """
        decision=self.evaluate(tx_id,"processor",context,now=now)
        if not decision["receipt"]["executionAllowed"]:
            return decision
        state=self.ledger.snapshot(tx_id)
        actor=state["transaction"]["processor"]
        if state["status"]=="created":
            self.ledger.append(tx_id,receipt_id="validated-"+str(uuid4()),actor=actor,
                kind="validated",timestamp=stamp(now),reference=decision["id"])
        self.ledger.append(tx_id,receipt_id="attempt-"+str(uuid4()),actor=actor,
            kind="attempt_started",attempt_id=attempt_id,timestamp=stamp(now),
            reference=decision["id"])
        return decision

    def receive(self, tx_id, attempt_id, institutional_reference, context, *, now):
        """Evaluate receiving-side policy independently before accepting.

        Denials are recorded as decisions, not automatically treated as final
        institutional determinations. This synthetic receiver performs no work.
        """
        decision=self.evaluate(tx_id,"institution",context,now=now)
        if not decision["receipt"]["executionAllowed"]:
            return decision
        actor=self.ledger.snapshot(tx_id)["transaction"]["institution"]
        self.ledger.append(tx_id,receipt_id="accepted-"+str(uuid4()),actor=actor,
            kind="accepted",attempt_id=attempt_id,timestamp=stamp(now),
            reference=institutional_reference,evidence_refs=[decision["id"]])
        return decision
