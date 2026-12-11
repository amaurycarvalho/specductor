# Design

## Context

The baseline records local cancellation/timeout state but does not enqueue a runtime termination command, and reconciliation treats any persisted session as evidence of runtime progress. The runtime may be absent, slow, or non-cooperative.

## Decisions

### 1. Cancellation as a durable command

Cancellation creates an Outbox command with execution, attempt, correlation, and causation identity. The command consumer calls the adapter's runtime stop control. The Control Plane records its own outcome independently of runtime acknowledgement.

### 2. Timeout evaluation ownership

Timeout evaluation belongs to the Control Plane reconciliation/scheduler path. It compares persisted execution start/deadline to current time, records the timeout outcome, and enqueues termination. The adapter/runtime does not own the final timeout decision.

### 3. Expected-response windows

Persist expected response/progress windows or deadlines per execution attempt. Reconciliation detects missing responses from the absence of expected events, not merely the absence of a session row. It records incidents and drives retry, re-dispatch, or manual intervention.

### 4. Uncertain outcomes

External runtime calls can have unknown outcomes. The platform uses stable operation identifiers, current state checks, and reconciliation; it never assumes a failed call had no effect.

## Migration Plan

1. Add cancellation command construction and dispatch.
2. Add runtime stop invocation and outcome recording.
3. Add timeout evaluation and reconciliation.
4. Add expected-response tracking and missing-response detection.
5. Add tests with fail-closed and actual-runtime adapters.
