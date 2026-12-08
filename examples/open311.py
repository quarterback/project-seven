"""Synthetic example; no network calls or real municipal records."""
from pathlib import Path
import tempfile
from p7_transactions import Ledger

NOW = "2026-12-08T12:00:00Z"

def demo(path):
    ledger = Ledger(path)
    tx = ledger.create(principal="resident-001", processor="processor-a",
        institution="tallmere", agent="agent-a", action="open311.submit",
        delegation_id="grant-001", idempotency_key="request-001",
        request={"service_code":"pothole","location":"Fictional Main Street"},timestamp=NOW)
    i = tx["id"]
    def emit(rid, actor, kind, **kwargs):
        return ledger.append(i,receipt_id=rid,actor=actor,kind=kind,timestamp=NOW,**kwargs)
    emit("r1","processor-a","validated",reference="synthetic-authority-check-001")
    emit("r2","processor-a","attempt_started",attempt_id="attempt-1")
    emit("r3","processor-a","submitted",attempt_id="attempt-1")
    print("Response lost:",emit("r4","processor-a","delivery_uncertain",attempt_id="attempt-1")["findings"])
    # After process restart, the durable journal retains the original transaction.
    ledger = Ledger(path)
    print("Recovered:",ledger.snapshot(i)["status"],"retry eligible:",ledger.snapshot(i)["retry_eligible"])
    emit("r5","tallmere","acknowledged",attempt_id="attempt-1",reference="311-123")
    emit("r6","tallmere","accepted",attempt_id="attempt-1",reference="311-123")
    emit("r7","tallmere","fulfilled",attempt_id="attempt-1",reference="311-123",evidence_refs=["work-order-9"])
    s = emit("r8","resident-001","disputed",note="Pothole remains",evidence_refs=["resident-photo-1"])
    print("Institution:",s["institution_status"],"Reconciled:",s["status"],"Receipts:",len(s["receipts"]))
    return s

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        demo(Path(d)/"transactions.sqlite")
