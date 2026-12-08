import tempfile
from pathlib import Path
import unittest
from concurrent.futures import ThreadPoolExecutor
from p7_transactions import Ledger, Conflict, InvalidTransition, TransactionError

NOW="2026-12-08T12:00:00Z"

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"test.sqlite"
        self.ledger=Ledger(self.path)
        self.args=dict(principal="resident",processor="processor",institution="city",agent="agent",
            action="open311.submit",delegation_id="grant",idempotency_key="key",
            request={"service":"pothole"},timestamp=NOW)
        self.tx=self.ledger.create(**self.args)
        self.id=self.tx["id"]

    def emit(self,i,actor,kind,**kwargs):
        return self.ledger.append(self.id,receipt_id=i,actor=actor,kind=kind,timestamp=NOW,**kwargs)

    def start(self):
        self.emit("v","processor","validated",reference="auth-check")
        self.emit("a","processor","attempt_started",attempt_id="a1")

    def official(self,i,kind,ref="311-1"):
        return self.emit(i,"city",kind,attempt_id="a1",reference=ref)

    def test_idempotency_and_changed_request(self):
        self.assertEqual(self.ledger.create(**self.args)["id"],self.id)
        with self.assertRaises(Conflict):
            self.ledger.create(**{**self.args,"request":{"service":"graffiti"}})

    def test_concurrent_creation(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:Ledger(self.path).create(**self.args)["id"],range(12)))
        self.assertEqual(set(results),{self.id})

    def test_receipt_idempotency(self):
        first=self.emit("v","processor","validated",reference="auth-check")
        self.assertEqual(first,self.emit("v","processor","validated",reference="auth-check"))
        with self.assertRaises(Conflict):
            self.emit("v","processor","validated",reference="other")

    def test_cannot_send_before_validation(self):
        with self.assertRaises(InvalidTransition):
            self.emit("a","processor","attempt_started",attempt_id="a1")

    def test_actor_cannot_claim_official_fulfillment(self):
        self.start()
        with self.assertRaises(InvalidTransition):
            self.emit("f","agent","fulfilled",attempt_id="a1",reference="311-1")
        s=self.emit("c","agent","reported_fulfilled")
        self.assertNotEqual(s["status"],"fulfilled")
        self.assertIn("AGENT_FULFILLMENT_UNSUPPORTED",[f["code"] for f in s["findings"]])

    def test_lost_response_and_restart(self):
        self.start()
        self.emit("s","processor","submitted",attempt_id="a1")
        self.emit("u","processor","delivery_uncertain",attempt_id="a1")
        self.ledger=Ledger(self.path)
        self.assertTrue(self.ledger.snapshot(self.id)["delivery_uncertain"])
        with self.assertRaises(InvalidTransition):
            self.emit("retry","processor","attempt_started",attempt_id="a2")
        with self.assertRaises(InvalidTransition):
            self.emit("fail","processor","failed_before_send")
        s=self.official("ack","acknowledged")
        self.assertFalse(s["delivery_uncertain"])
        self.assertEqual(s["status"],"acknowledged")

    def test_write_ahead_uncertainty(self):
        self.start()
        self.ledger=Ledger(self.path)
        s=self.ledger.snapshot(self.id)
        self.assertEqual(s["status"],"validated")
        self.assertTrue(s["delivery_uncertain"])
        self.assertFalse(s["retry_eligible"])

    def test_retry_after_authoritative_lookup(self):
        self.start()
        s=self.emit("lookup","city","not_received",attempt_id="a1",reference="lookup-1")
        self.assertTrue(s["retry_eligible"])
        s=self.emit("retry","processor","attempt_started",attempt_id="a2")
        self.assertEqual(s["active_attempt"],"a2")
        self.assertFalse(s["retry_eligible"])
        self.assertEqual(s["transaction"]["idempotency_key"],"key")

    def test_ack_is_not_fulfillment(self):
        self.start()
        self.assertEqual(self.official("ack","acknowledged")["status"],"acknowledged")
        self.assertEqual(self.official("accept","accepted")["status"],"accepted")
        self.assertEqual(self.official("pending","pending")["status"],"pending")

    def test_dispute_preserves_institution_claim(self):
        self.start()
        self.official("f","fulfilled")
        s=self.emit("d","resident","disputed",note="Still broken")
        self.assertEqual(s["status"],"disputed")
        self.assertEqual(s["institution_status"],"fulfilled")
        self.assertEqual(s["open_disputes"],["d"])
        s=self.emit("w","resident","dispute_withdrawn",reference="d")
        self.assertEqual(s["status"],"fulfilled")
        self.assertEqual(len(s["receipts"]),5)

    def test_conflicting_official_outcomes(self):
        self.start()
        self.official("f","fulfilled")
        s=self.official("d","denied")
        self.assertEqual(s["status"],"disputed")
        self.assertIsNone(s["institution_status"])
        self.assertEqual(set(s["institution_terminal_assertions"]),{"fulfilled","denied"})
        self.assertEqual(self.official("p","pending")["status"],"disputed")

    def test_reference_conflict(self):
        self.start()
        self.official("ack","acknowledged")
        s=self.official("f","fulfilled","other-311")
        self.assertEqual(s["status"],"disputed")

    def test_late_ack_no_regression(self):
        self.start()
        self.official("f","fulfilled")
        self.assertEqual(self.official("ack","acknowledged")["status"],"fulfilled")

    def test_cancel_request_not_cancellation(self):
        self.start()
        self.official("ack","acknowledged")
        s=self.emit("c","resident","cancel_requested")
        self.assertTrue(s["cancellation_requested"])
        self.assertEqual(s["status"],"acknowledged")
        self.assertEqual(self.official("cancel","cancelled")["status"],"cancelled")

    def test_delayed_receipt_conflicts_with_not_received(self):
        self.start()
        self.emit("lookup","city","not_received",attempt_id="a1",reference="lookup-1")
        s=self.official("ack","acknowledged")
        self.assertEqual(s["status"],"disputed")
        self.assertFalse(s["retry_eligible"])

    def test_late_old_receipt_does_not_settle_new_attempt(self):
        self.start()
        self.emit("lookup","city","not_received",attempt_id="a1",reference="lookup-1")
        self.emit("retry","processor","attempt_started",attempt_id="a2")
        s=self.official("late","acknowledged")
        self.assertEqual(s["status"],"disputed")
        self.assertTrue(s["delivery_uncertain"])
        self.assertFalse(s["retry_eligible"])

    def test_open_dispute_blocks_retry(self):
        self.start()
        self.emit("lookup","city","not_received",attempt_id="a1",reference="lookup-1")
        s=self.emit("dispute","resident","disputed",note="Request location wrong")
        self.assertFalse(s["retry_eligible"])

    def test_missing_timestamp_and_unknown_attempt(self):
        with self.assertRaises(TransactionError):
            self.ledger.create(**{**self.args,"timestamp":"yesterday"})
        self.start()
        with self.assertRaises(InvalidTransition):
            self.emit("f","city","fulfilled",attempt_id="unknown",reference="311")

if __name__=="__main__":
    unittest.main()
