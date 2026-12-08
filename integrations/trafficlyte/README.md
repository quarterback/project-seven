# Trafficlyte integration

The Python host invokes the actual TypeScript decision engine as a Node subprocess. No copied authorization rules or mock engine. The dependency-free Project Seven package remains unchanged.

The reference adapter supports non-monetary Open311 submissions (zero USD minor units). The host binds each proposal to the processor, institution, delegation and exact request through a canonical SHA-256 resource identifier. Trusted grant records scope access independently of the agent's request. A matching grant ID is required. Evidence and review records are supplied by a trusted host, not the agent.

Every attempt, including a retry, evaluates current grants and policy. Only execute opens an attempt; verify/escalate/specialist/deny leave it blocked. The original decision is stored in SQLite with its ID and linked from the attempt receipt. The receiving-side path separately evaluates its own policy before appending acceptance. Both sides are simulated in one local process.

## Run locally

From Project Seven's checkout:

```sh
git clone https://github.com/quarterback/trafficlyte.git ../trafficlyte
git -C ../trafficlyte checkout 52baec3cf93a7bebba1ae9a4193472907ef573a2
npm install --prefix ../trafficlyte
python -m pip install .
export TRAFFICLYTE_SDK="$(cd ../trafficlyte && pwd)/dist/index.js"
python -m unittest discover -s integrations/trafficlyte -v
python integrations/trafficlyte/demo.py --sdk "$TRAFFICLYTE_SDK"
```

The engine revision is pinned by CI and the setup instructions, not cryptographically verified by the Python adapter. The supplied JS file is trusted executable code. The receipt binding is not a signature. Host code owns clock, authentication, integrity validation, policy loading, consent evidence, dispatch ownership, atomicity and receiving-side deduplication. This example does not connect to a live Open311 endpoint, X-Road or a real identity service. It does not protect the ledger from callers that bypass this adapter. No automatic network sends occur.

The independent policy example runs against the same local journal, not a second independent deployment. Next: actual processor and municipal HTTP endpoints, authenticated requests, durable outbox, recipient-side deduplication and X-Road transport.
