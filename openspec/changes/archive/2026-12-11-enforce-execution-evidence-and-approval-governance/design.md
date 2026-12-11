# Design

## Context

The baseline accepts a terminal status from a runtime without evidence, does not persist `received`, has no post-authorization rejection path, and records approvals without enforcing them. Audit correlation is also inconsistent for approval decisions and eligibility denials.

## Decisions

### 1. Evidence is part of the governed outcome

Define evidence references with kind, reference, operation, execution, attempt, and correlation. Success and failure require evidence appropriate to the operation. The Control Plane validates evidence presence and correlation before committing a terminal outcome.

### 2. Received state and rejection path

Persist `received` when the request is recorded. Define a governed rejection transition from received and, where a dispatched runtime rejects work, from authorized to a governed failed or recoverable state. Do not leave the execution stranded.

### 3. Approval state machine

Approvals have pending, granted, and rejected states bound to execution, attempt, and operation. Operations with approval requirements cannot proceed without a valid granted approval. Decisions on terminal executions are rejected.

### 4. Decision integrity

Reject self-approval, replayed decisions, decisions on resolved approvals, decisions on terminal executions, and decisions that cannot be correlated. Record denials with execution correlation and correct entity typing.

## Risks / Trade-offs

- [Evidence schema breadth] -> Start with non-secret references and correlation; extend kinds through focused changes.
- [Rejection mapping] -> Define the exact target state in this change and test it.
- [Approval enforcement breadth] -> Enforce on governed operations explicitly listed in the execution contract.

## Migration Plan

1. Add evidence value objects and validation.
2. Persist received state and add the rejection path.
3. Enforce approval lifecycle and decision integrity.
4. Correct audit correlation and entity typing.
5. Add unit and PostgreSQL tests.
