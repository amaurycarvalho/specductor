# Proposal

## Why

The architectural review found that execution authorization is not trusted: callers supply their own `policy_capabilities`, any structurally valid `ActorContext` is accepted, and messaging security is optional. The Control Plane therefore cannot prove that an execution request, cancellation, recovery decision, report, or approval was authorized for the actor, project, or operation. This is **BLOCK-01** and **HIGH-02**.

## What Changes

- Introduce a trusted execution authorization boundary owned by the Control Plane security-governance contract.
- Keep `platform-security-governance` as the authoritative owner of authorization contracts and policy semantics.
- Implement the MVP execution-facing trusted policy source over persisted project-scoped actor permissions and capability policy; an external IAM implementation can later replace it behind the same port.
- Restrict policy administration and bootstrap to explicitly authorized administrative operations; callers cannot write or supply trusted policy decisions.
- Distinguish human/agent actor identity, authenticated internal service identity, authorization decisions, and runtime-reported identity/event metadata.
- Require a trusted authorization decision before execution request, cancellation, report processing, recovery, approval request/decision, and reconciliation actions.
- Derive capability policy from trusted project/operation policy, not from caller-supplied policy claims.
- Enforce actor permission and project scope on every execution operation; a valid `ActorContext` remains attribution only.
- Make messaging producer and consumer authorization fail closed default and validate trusted service identity and permitted operations.
- Treat runtime events as untrusted reports even when received through an authenticated service connection.
- Validate decision actor, scope, operation, and target before applying the operation and audit denials.
- Preserve a single policy authority; do not create a parallel authorization engine.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `platform-security-governance`: Adds the trusted execution authorization decision contract, decision validation, actor/project scope enforcement, and fail-closed messaging authorization.
- `execution-lifecycle`: Replaces caller-supplied capability policy and structural actor checks with trusted authorization enforcement across all execution operations.
- `messaging-infrastructure`: Makes producer/consumer authorization mandatory and fail-closed instead of optional.

## Impact

Affected code: execution application service, authorization ports, persisted project-scoped policy tables, policy administration/bootstrap, messaging security policy, audit usage, tests. Affected specs: execution lifecycle, messaging infrastructure, platform security governance. Depends on the existing `platform-security-governance`, `actor-identity`, `audit-trail`, and `project-registration` contracts, and on the execution/messaging baseline from `add-control-plane-orchestration`. No external IAM provider or duplicate policy engine is introduced. Blocks archiving `add-control-plane-orchestration`: yes.
