# One Stop Business Portal SDK (experimental 0.1)

**This Python library keeps a record of requests that pass between organizations.**

Suppose a resident reports a pothole. The city closes the work order. The resident sends a photo showing the hole is still there. The library keeps both accounts on the same request. A reviewer can see the city’s decision and the resident’s objection side by side.

If a connection drops after your application sends a request, the library remembers the attempt. Your application can check with the recipient before it sends the request again. [See the 311 example](https://github.com/quarterback/project-seven/blob/main/examples/open311.py).

This is an initial standalone prototype of the transaction, receipts and reconciliation components in the [Delegated Authority Exchange PRD](delegated-authority-exchange.md), not the full exchange or a completed X-Road implementation.

Python 3.10+, standard library only. SQLite provides persistence and serializes local writes. No model, API key, or network service is needed.

### Run

```sh
python -m pip install .
python -m unittest discover -s tests -p test_ledger.py -v
python examples/open311.py
```

Install from GitHub:

```sh
python -m pip install 'git+https://github.com/quarterback/project-seven.git'
```

Or install the release from PyPI:

```sh
python -m pip install project-seven-transactions
```

### Use

```python
from p7_transactions import Ledger

ledger = Ledger("transactions.sqlite")
tx = ledger.create(
    principal="resident-001", processor="processor-a",
    institution="tallmere", agent="agent-a",
    action="open311.submit", delegation_id="grant-001",
    idempotency_key="request-001",
    request={"service_code": "pothole"},
    timestamp="2026-12-08T12:00:00Z",
)
```

The host validates authority, then records the authorization reference with a processor-issued `validated` receipt. Before a network request, persist `attempt_started`; a crash after that point leaves delivery uncertain. Record `submitted` only when transmission is known. Ask the receiving institution for status before retrying.

```python
ledger.append(tx["id"], receipt_id="auth-1", actor="processor-a",
    kind="validated", reference="verified-authority-decision-1",
    timestamp="2026-12-08T12:00:01Z")
ledger.append(tx["id"], receipt_id="attempt-event-1", actor="processor-a",
    kind="attempt_started", attempt_id="a1",
    timestamp="2026-12-08T12:00:02Z")
```

The complete synthetic [Open311 example](../examples/open311.py) demonstrates lost response, recovery from disk, receipt of the institutional outcome and a resident dispute. Inspect an existing journal using `p7-transactions --db transactions.sqlite TRANSACTION_ID`.

### What it implements

- Durable transaction ID; exact idempotency replay, with conflicting reuse rejected.
- Attributed receipts with actor, transaction, delegation, timestamp, evidence references and optional integrity reference.
- Created, validated, submitted, acknowledged, accepted, pending, fulfilled, denied, cancelled, failed and disputed states.
- Write-ahead attempt journal, uncertainty after interruption, no blind resubmission.
- An institution's explicit not-received lookup can make another attempt eligible. The recipient must still deduplicate the original stable request key. The SDK never sends a request or retries automatically. The host must coordinate dispatch ownership; replaying an already-recorded attempt is not permission to send it again. Open disputes block retry eligibility.
- Resident disputes and withdrawals without erasing the institutional record; incompatible terminal assertions and institution references remain visible.
- Read-only snapshots and replay from stored receipts. Older progress receipts cannot regress a terminal result.

### Trafficlyte integration

The [reference adapter](../integrations/trafficlyte/README.md) invokes the actual Trafficlyte SDK at a pinned source revision. It gates each submission attempt and retry, stores the resulting authorization receipt, and independently checks the receiving policy before accepting. The example runs locally with synthetic consent records and simulated transport; the core transaction SDK remains dependency-free.

### Responsibility boundaries

Trafficlyte (used in the reference adapter) or another host authorization service decides whether the action is permitted. The host authenticates actors, verifies receipt integrity, enforces delegation scope/revocation before sending, and passes trusted identifiers and references into the journal. The SDK does not independently verify those facts; an actor string is not authentication. X-Road is a potential transport, not required by this library. The recipient independently authorizes execution and enforces idempotency.

The local SQLite ledger is not a distributed consensus system, signed audit log, production security guarantee, or exactly-once delivery mechanism. Receipt IDs are globally unique within the database. The host must preserve them on replay. A dispute is a separate resident assertion; conflicting official outcomes have no automatic adjudication. The first institutional reference is retained for correlation while conflicting references are reported. The journal processes append order, not remote clock order; timestamps are recorded but do not determine truth. No data minimization/encryption or network federation is provided. Use synthetic records only for this prototype.

### Roadmap

The PRD calls for an independently deployed processor, institutional gateway, actual X-Road exchange, and a second participant and processor. The Absaroka Business Exchange now exists alongside this standalone SDK. The exchange does not yet consume this package; integrating the two remains separate work. The SDK itself includes no registry, real government integration or production deployment.
