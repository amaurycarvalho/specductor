# Proposal

## Why

Execution completion can be recorded without evidence, runtime rejection after authorization cannot transition and leaves the execution stranded, approval requirements are not enforced, and approval audit correlation is incomplete. This is **HIGH-03**, **HIGH-04**, **MEDIUM-01**, with **LOW-02** and **LOW-05**.

## What Changes

- Require validated, correlated evidence for terminal success and failure.
- Persist the received state and define runtime rejection after authorization.
- Enforce the approval lifecycle, binding, and terminal-execution behavior.
- Reject self-approval, replayed, fabricated, uncorrelated, and terminal-execution approval decisions.
- Preserve execution correlation identifiers and correct audit entity typing.
- Prevent a runtime terminal claim from becoming a governed outcome without Control Plane validation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-lifecycle`: Adds terminal evidence validation, rejection-path persistence, approval governance, and audit correlation/entity typing.

## Impact

Affected code: execution domain/application, approval persistence, audit integration, tests. Depends on `add-control-plane-orchestration` baseline and `enforce-trusted-execution-authorization` for authorized approval decisions. Blocks archiving `add-control-plane-orchestration`: yes.
