import os
from pathlib import Path
import tempfile
import unittest
from p7_transactions import Ledger, InvalidTransition
from processor import Processor, GateError, stamp
from demo import create, context, NOW

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger=Ledger(Path(self.tmp.name)/"p7.sqlite")
        self.host=Processor(self.ledger,os.environ["TRAFFICLYTE_SDK"])
        self.tx=create(self.ledger)
        self.id=self.tx["id"]

    def test_blocked_routes_do_not_create_attempts(self):
        for kwargs,route in [({"revoked":True},"deny"),({"expired":True},"deny"),({"missing":True},"verify")]:
            d=self.host.begin(self.id,"a1",context(self.tx,**kwargs),now=NOW)
            self.assertEqual(d["receipt"]["route"],route)
            self.assertEqual(self.ledger.snapshot(self.id)["status"],"created")
            self.assertEqual(self.ledger.snapshot(self.id)["receipts"],[])
        self.assertEqual(len(self.host.decisions(self.id)),3)

    def test_changed_scope_denied(self):
        tx=create(self.ledger,key="changed",request={"service_code":"pothole","location":"Different street"})
        d=self.host.begin(tx["id"],"a1",context(tx),now=NOW)
        self.assertEqual(d["receipt"]["route"],"deny")
        self.assertEqual(self.ledger.snapshot(tx["id"])["status"],"created")

    def test_reference_is_linked_to_real_engine_receipt(self):
        d=self.host.begin(self.id,"a1",context(self.tx),now=NOW)
        self.assertEqual(d["receipt"]["route"],"execute")
        s=self.ledger.snapshot(self.id)
        self.assertEqual(s["authority_reference"],d["id"])
        self.assertEqual(s["receipts"][-1]["reference"],d["id"])
        self.assertEqual(self.host.decisions(self.id)[0]["receipt"],d["receipt"])

    def test_retry_requires_new_authorization(self):
        self.host.begin(self.id,"a1",context(self.tx),now=NOW)
        with self.assertRaises(InvalidTransition):
            self.host.begin(self.id,"a2",context(self.tx),now=NOW)
        self.ledger.append(self.id,receipt_id="lookup",actor="tallmere",kind="not_received",
            attempt_id="a1",reference="lookup-1",timestamp=stamp(NOW))
        d=self.host.begin(self.id,"a2",context(self.tx,revoked=True),now=NOW)
        self.assertEqual(d["receipt"]["route"],"deny")
        self.assertEqual(self.ledger.snapshot(self.id)["active_attempt"],"a1")
        d=self.host.begin(self.id,"a2",context(self.tx),now=NOW)
        self.assertEqual(self.ledger.snapshot(self.id)["receipts"][-1]["reference"],d["id"])

    def test_independent_receiving_policy(self):
        self.host.begin(self.id,"a1",context(self.tx),now=NOW)
        d=self.host.receive(self.id,"a1","311",context(self.tx,receiving=True,revoked=True),now=NOW)
        self.assertEqual(d["receipt"]["route"],"deny")
        self.assertIsNone(self.ledger.snapshot(self.id)["institution_status"])
        d=self.host.receive(self.id,"a1","311",context(self.tx,receiving=True),now=NOW)
        self.assertEqual(d["receipt"]["policyId"],"tallmere-intake")
        s=self.ledger.snapshot(self.id)
        self.assertEqual(s["institution_status"],"accepted")
        self.assertEqual(s["receipts"][-1]["evidence_refs"],[d["id"]])

    def test_engine_failure_is_closed(self):
        host=Processor(self.ledger,Path(self.tmp.name)/"missing.js")
        with self.assertRaises(GateError):
            host.begin(self.id,"a1",context(self.tx),now=NOW)
        self.assertEqual(self.ledger.snapshot(self.id)["receipts"],[])

    def test_declared_delegation_must_match(self):
        ctx=context(self.tx)
        ctx["grants"][0]["id"]="other-grant"
        d=self.host.begin(self.id,"a1",ctx,now=NOW)
        self.assertEqual(d["receipt"]["route"],"deny")

if __name__=="__main__":
    unittest.main()
