# Design

## Context

The foundation makes the Control Plane the owner of execution state and treats Hermes Agent as an initial orchestration integration. This change defines the contract and lifecycle without fixing a transport protocol or making any orchestrator authoritative. It builds on `add-project-registration` and feeds `add-restricted-execution-provisioning`.

## Goals / Non-Goals

**Goals:**

- Define a transport-agnostic governed execution contract.
- Define execution lifecycle states, transitions, and terminal versus recoverable outcomes.
- Define authorization, timeout, cancellation, status, evidence, and recovery semantics.
- Keep orchestration integrations replaceable.

**Non-Goals:**

- Choose a message transport, queue, or API framework.
- Define container provisioning controls, which belong to the provisioning change.
- Implement provider-specific orchestrator behavior.

## Decisions

### 1. Contract is data, transport is replaceable

The execution contract is a versioned record: execution identity, project and repository, authorized capabilities, input and output references, timeout, cancellation semantics, status channel, evidence references, and recovery policy. A transport adapter carries it. Fixing a transport now was rejected because it would bind the product to one integration.

### 2. Lifecycle states are explicit and separate

Execution states progress through received, authorized, provisioning, running, succeeded, failed, cancelled, and interrupted, with allowed transitions. These are separate from specification, governance, Git, and delivery states. A Git label or agent message cannot advance the execution state without a Control Plane evaluation.

### 3. Authorization precedes delegation

The Control Plane evaluates the requested work against project policy and the specification lifecycle before issuing a contract. Capabilities are narrowed to the intersection of the request, project policy, and execution needs. Instructions inside a repository cannot expand them.

### 4. Status reports are validated, not trusted

The orchestrator reports status and evidence; the Control Plane validates the report against the contract and current state, rejects invalid transitions, and records the evaluated result. This preserves accountability while allowing autonomous execution.

### 5. Recovery is a recorded decision

Interruptions and failures transition to a recoverable state with evidence. An authorized actor decides to retry, clean up, or abandon; each decision is audited. Silent retries are rejected because they obscure accountability and can repeat unsafe work.

## State model

| State | Meaning | Allowed next states |
| --- | --- | --- |
| received | Request recorded | authorized, rejected |
| authorized | Contract issued | provisioning, cancelled |
| provisioning | Provisioner acquiring environment | running, failed, cancelled |
| running | Work in progress | succeeded, failed, cancelled, interrupted |
| succeeded | Terminal success | none |
| failed | Terminal failure | none |
| cancelled | Terminal cancellation | none |
| interrupted | Recoverable stop | retry (new attempt), cleanup, abandoned |

## Interfaces and failure behavior

- **Issue contract:** input is an authorized request; output is a bound contract or a rejection with reason.
- **Report status:** input is an identity-bound report; output is an accepted state transition or a rejection.
- **Cancel:** input is an authorized cancellation; output is a recorded request and eventual outcome.
- Reports for unknown, expired, or mismatched identities are rejected and recorded. Duplicate reports are idempotent per identity and attempt.

## Risks / Trade-offs

- [Too many states too early] → Keep the minimal set above and extend only with a recorded decision.
- [Transport lock-in] → Keep the contract transport-agnostic; adapters implement delivery.
- [Orchestrator overreach] → Validate every report and preserve Control Plane authority.
- [Retry loops] → Require an explicit authorized retry decision with a new attempt identity.

## Migration Plan

1. Introduce the contract record and lifecycle state machine with persistence.
2. Implement authorization and status validation.
3. Integrate the first orchestrator adapter behind the contract.
4. No data migration is required because no executions exist yet.
