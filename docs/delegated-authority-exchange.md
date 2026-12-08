# PRD: Delegated Authority Exchange

**Status:** Experimental research and engineering project  
**Version:** 0.1  
**Date:** December 2026  
**Research program:** Agent Experience (AX)  
**Reference environment:** Absaroka  
**Upstream infrastructure:** X-Road 7

## 1. Purpose

Develop an open-source reference implementation of institutional exchange infrastructure that allows authorized external software to conduct transactions with independently operated organizations.

The project investigates the separation of identity, delegated authority, transaction processing, institutional connectivity and official decision-making.

Its initial implementation will model a synthetic American state and participating municipal institutions.

## 2. Historical context

The project consolidates several strands of research and engineering conducted during 2025–2026.

| Work | Contribution |
|---|---|
| Service Design for AI: The Disintermediation Problem, February 2025 | Examined the changing relationship between people, institutions and AI intermediaries. |
| Netlify Agent Experience presentation, June 2025 | Explored agents as users of software and machine-readable interaction surfaces. |
| Agent Interface Standards for Public Service Systems, December 2025 | Proposed structured action surfaces, policy representation, handoffs and determination records. |
| Judgment Routing, 2026 | Investigated delegated judgment, institutional authority and escalation. |
| Who Holds the Pen?, 2026 | Examined managerial responsibility for autonomous decision-making. |
| Vloora and Tallmere | Explored intermediary-mediated access to municipal service systems. |
| Stenodisc, October 2026 | Proposed independent consumer supervision records for delegated activity. |
| ClosedTab | Published portable developer tooling related to agent accountability. |
| Project Six, November 2026 | Implemented synthetic institutional operations and independent decision verification. |

The exchange project moves these investigations toward reusable infrastructure connecting independently operated systems.

## 3. Research hypothesis

Existing institutional exchange infrastructure can accommodate autonomous actors through external extensions for scoped delegation, transaction processing and independent verification.

These extensions can produce independently useful software primitives without requiring participating institutions to adopt a common agent framework.

## 4. Objectives

1. Establish a functioning local X-Road exchange.
2. Implement an independent delegation registry.
3. Connect a synthetic institutional service through a gated endpoint.
4. Implement an external transaction processor.
5. Demonstrate authorized requests originating from an external agent.
6. Maintain distinguishable records of submission, acceptance and fulfillment.
7. Extract reusable software packages.
8. Test interoperability across multiple independent implementations.

## 5. Non-goals

The initial experiment will not:

- Operate against production government systems.
- Process real personal information.
- Confer legally recognized powers of attorney.
- Automate statutory determinations.
- Replace existing identity providers.
- Develop a new foundation model.
- Require a proprietary agent framework.
- Establish a production interstate network.
- Provide a production security or compliance guarantee.

## 6. Architectural principles

**Identity and authority are separate.** Authentication establishes the identity of an actor. Delegation establishes the activities that actor may undertake.

**Institutions retain decision authority.** Receiving institutions determine whether to accept, fulfill or deny requests according to their own rules.

**External actors use controlled interfaces.** Agents cannot directly access internal institutional systems.

**Transactions persist independently of agent sessions.** A transaction remains identifiable after an agent terminates, fails or loses context.

**Claims remain attributable.** Agent assertions, processor records and institutional determinations remain distinguishable.

**Components remain independently deployable.** Libraries should work outside the reference exchange where practical.

**Core infrastructure is model-independent.** Mandatory LLM calls are excluded from the authorization and transaction processing paths.

## 7. Upstream foundation

Begin with the NIIS X-Road 7 workshop repository.

https://github.com/nordic-institute/x-road-7-workshop

Use its existing Central Server, Security Servers, certificate infrastructure and example information systems.

Develop new capabilities as external services and adapters. Modify X-Road core only where a demonstrated technical requirement warrants it.

## 8. System participants

| Participant | Responsibility |
|---|---|
| Absaroka Exchange Operator | Registers network members and manages exchange configuration. |
| Authority Registry | Records, validates and revokes delegated permissions. |
| Resident | Authorizes a processor to undertake specified activities. |
| External Agent | Initiates a transaction under an established delegation. |
| Transaction Processor | Validates and transmits authorized requests. |
| Tallmere Municipality | Receives requests and retains operational authority. |
| Additional Institution | Tests portability and interoperability. |

## 9. Logical architecture

```text
Existing identification service
            |
     Delegation registry
            |
      External agent
            |
   Transaction processor
            |
     X-Road Security Server
            |
       X-Road exchange
            |
     X-Road Security Server
            |
    Institutional gateway
            |
    Existing service system
```

The receiving service must independently validate relevant authority and transaction requirements before performing an action.

## 10. Core components

### 10.1 Delegation registry

Provides operations to:

- Issue a scoped grant.
- Inspect a grant.
- Validate authority for a proposed transaction.
- Revoke a grant.
- Retrieve relevant authorization history.

A grant contains:

- Unique grant identifier.
- Issuing principal.
- Authorized delegate.
- Permitted actions.
- Applicable organization or service.
- Effective date.
- Expiration date.
- Transaction constraints.
- Revocation status.
- Issuer signature or equivalent integrity evidence.

The system must enforce grant semantics server-side.

### 10.2 Transaction processor

Provides an external interface for initiating and monitoring authorized requests.

Responsibilities include:

- Request validation.
- Delegation verification.
- Destination resolution.
- Idempotency.
- Transaction correlation.
- Transmission through X-Road.
- Response handling.
- Status reconciliation.
- Receipt delivery.

### 10.3 Institutional gateway

Connects an existing service to the exchange.

Responsibilities include:

- Network member authentication.
- Independent authorization checks.
- Transaction-specific validation.
- Translation into existing service operations.
- Response normalization.
- Attribution of official determinations.

### 10.4 Transaction lifecycle

The reference implementation must distinguish between:

- Created.
- Validated.
- Submitted.
- Acknowledged.
- Accepted.
- Pending.
- Fulfilled.
- Denied.
- Cancelled.
- Failed.
- Disputed.

Submission acknowledgment must not be treated as confirmation of fulfillment.

### 10.5 Evidence and receipts

Records must identify:

- The issuing actor.
- The associated transaction.
- The asserted event or outcome.
- The relevant delegation.
- The timestamp.
- Available integrity evidence.
- References to supporting records.

Multiple actors may issue different assertions concerning the same transaction.

The system must preserve attribution and avoid presenting conflicting assertions as settled outcomes.

## 11. Initial reference transaction

Implement a municipal Open311 service request.

Sequence:

1. A synthetic resident authenticates.
2. The resident authorizes a processor to submit and monitor a specified municipal request.
3. An external agent initiates the request.
4. The processor validates the grant and transaction.
5. The processor transmits the request through X-Road.
6. Tallmere independently validates the transaction.
7. Tallmere accepts the request and returns an institutional identifier.
8. The processor records the acknowledgment.
9. Tallmere subsequently reports an operational outcome.
10. The resident may acknowledge or dispute that outcome.

## 12. Required failure scenarios

| Scenario | Expected behavior |
|---|---|
| Expired delegation | Reject unauthorized submission. |
| Revoked delegation | Reject subsequent actions outside remaining authority. |
| Incorrect transaction scope | Reject request. |
| Unrecognized processor | Reject network access. |
| Duplicate submission | Return or reconcile the existing transaction. |
| Wrong jurisdiction | Reject or issue a traceable referral. |
| Processor interruption | Recover transaction state without unnecessary resubmission. |
| Lost institutional response | Identify uncertainty and reconcile before retrying. |
| Official closure disputed by resident | Preserve both assertions. |
| Agent session termination | Keep transaction records available. |

## 13. Interoperability requirements

The second implementation must test:

- Two independently configured institutional nodes.
- Two independent transaction processors.
- At least two transaction types.
- Shared delegation validation semantics.
- Portable receipt representations.
- Replacement of the external agent without modification to the receiving institutions.

A conventional non-AI client must also be capable of initiating authorized requests.

## 14. Open-source deliverables

Extract packages only after they demonstrate utility within the reference implementation.

Potential packages:

| Package | Purpose |
|---|---|
| Mandates | Delegation schemas and validation. |
| Transactions | Lifecycle management and correlation. |
| Receipts | Attributable transaction evidence. |
| Reconciliation | Comparison of independent transaction records. |
| Conformance | Tests for interoperable implementations. |
| Processor SDK | External integration interface. |

Package names and distribution scopes remain undecided.

## 15. Proposed repository structure

```text
delegated-authority-exchange/
  README.md
  docs/
    architecture.md
    research-history.md
    threat-model.md
    adr/
  upstream/
  registry/
  processor/
  gateway/
  adapters/
    open311/
  packages/
    mandates/
    transactions/
    receipts/
    reconciliation/
    conformance/
  fixtures/
  scenarios/
  tests/
  examples/
  infra/
```

## 16. Implementation phases

### Phase 0: Upstream investigation

Run the X-Road workshop environment. Document its existing capabilities, extension points and limitations.

### Phase 1: Delegation and submission

Implement the authority registry, one processor and one synthetic municipal endpoint.

### Phase 2: Transaction integrity

Implement persistent transaction state, receipts, retry handling and reconciliation.

### Phase 3: Institutional interoperability

Introduce another institutional participant and another processor. Test whether the shared components remain reusable.

### Phase 4: Package extraction

Publish independently useful libraries, documentation, examples and conformance tests.

### Phase 5: Federation investigation

Explore connections between separately governed exchanges.

Federation is a research objective, rather than an initial implementation requirement.

## 17. Success criteria

The initial research project succeeds when:

- The reference exchange runs reproducibly from documented setup instructions.
- An authorized external client completes a synthetic institutional transaction.
- Unauthorized requests are rejected.
- Duplicate and interrupted transactions are handled without silent loss of state.
- Independent actors can issue attributable records.
- A second participant integrates without requiring a redesign of the core components.
- At least one extracted package can be used outside the reference environment.

External adoption is desirable but is not required to establish initial technical feasibility.

## 18. Cost constraints

The initial implementation should prioritize:

- Local development.
- Containerized services.
- Synthetic data.
- Existing open-source infrastructure.
- Minimal hosted dependencies.
- Optional rather than mandatory model inference.

Target recurring operating expenditure: under $300 per month during the experimental phase.

This is a planning constraint, not a validated cost forecast.

## 19. Open research questions

- Which emerging delegation standards can be implemented without introducing proprietary dependencies?
- How should revocation affect transactions already accepted by another institution?
- How can a recipient independently validate an authorization issued elsewhere?
- What constitutes sufficient evidence of institutional fulfillment?
- How should competing claims be reconciled?
- Which responsibilities belong to processors rather than exchange operators?
- What legal arrangements would make processor participation institutionally recognizable?
- Which components provide sufficient standalone value to merit independent distribution?
- Where do existing X-Road capabilities eliminate the need for new engineering?

## 20. Commercial research hypothesis

The reference implementation may inform a future independent transaction processing business.

Potential commercial capabilities include managed processors, institutional integrations, conformance certification, verification services and transaction lifecycle management.

Commercial operation is outside the initial project scope.

The long-term opportunity concerns infrastructure that allows organizations to accept transactions from authorized external software while preserving their own decision authority.

## 21. Publication and community

Publish technical field notes alongside the implementation.

Initial subjects:

- What X-Road can teach the agent web.
- Identity and delegated authority.
- Institutional transaction clearinghouses.
- Independent transaction receipts.
- Persistent obligations.
- Cross-organizational reconciliation.
- Federation and institutional sovereignty.

Invite external developers and researchers to examine the implementation, share adjacent work and contribute interoperability experiments.

Agent Experience provides the broader research and convening context. Adoption of the exchange software is not a condition of participation.
