# Design

## Context

The review found caller-controlled `policy_capabilities`, structural-only actor validation, optional messaging security, and no project-scope enforcement. The existing platform-security-governance capability already owns authorization decisions; this change defines the execution-operation contract it must supply and the application checks that consume it.

## Trust boundary and identity model

The trust boundary has four distinct layers:

1. **Human or agent actor identity** — attribution and subject identity supplied by a trusted authentication boundary; a structurally valid `ActorContext` alone is not authentication.
2. **Authenticated internal service identity** — identifies a platform component (Control Plane, adapter, consumer) and authorizes its permitted broker operations; it does not grant project-scoped actor permissions.
3. **Authorization decision** — produced by the `platform-security-governance` boundary for a specific actor, project, operation, target, and capability set; it is the only accepted proof of execution authority.
4. **Runtime-reported identity and event metadata** — untrusted report content, validated independently against execution binding, correlation, authorization context, and allowed transition even when it arrives over an authenticated service connection.

Messages and runtime events carry references and reports, never authority. A message payload cannot establish its own producer, actor, service identity, capability, scope, or approval.

## Decisions

### 1. One authorization authority

The Control Plane security-governance boundary remains the only policy authority and owns authorization contracts and policy semantics. The execution application layer consumes a trusted decision; it does not implement roles, policy matching, or a second permission model. `ActorContext` remains attribution only. The MVP policy persistence adapter is an implementation of this authority, not an independent authority.

### 2. Decision contents

A trusted execution authorization decision identifies the actor, project, operation, target, authorized capabilities, decision outcome, and a validity/expiry window. The application validates the decision's actor, project, operation, and target before acting. Missing, mismatched, expired, or malformed decisions fail closed.

### 3. Operation matrix

Authorization is required for request, cancel, report processing, recovery, reconciliation, approval request, and approval decision. Project scope is checked against the execution binding. Messaging publish and consume decisions use the same authority and fail closed when no policy is configured.

### 4. Trusted capability policy

Requested capabilities are compared with the trusted decision's authorized set. The caller's `policy_capabilities` field is removed as an authority input. The execution contract contains only the intersection of the trusted decision and the requested operation needs.

### 5. Initial trusted policy source

The initial implementation provides an execution-facing policy adapter over persisted project-scoped actor permissions and capability policy records. It is the concrete implementation of the single security-governance authority, not a second policy engine. A future external IAM adapter can implement the same port. Missing policy data fails closed.

Policy administration and bootstrap are separate administrative operations requiring explicit authorization. Ordinary execution and messaging callers cannot create, update, or override policy. The change includes the minimal policy persistence, bootstrap path, and test fixtures needed to exercise authorization without trusting request input.

### 6. Messaging service identity and runtime reports

Messaging authorization validates the authenticated internal service identity and the permitted message operation (publish/consume and message category), independent of any actor context carried in the envelope. The envelope's `ActorContext` is attribution, not authentication. Runtime events remain untrusted reports; the execution boundary validates execution/attempt binding, correlation, actor context validity, and the permitted state transition.

### 7. Audit and propagation

Allowed and denied decisions are recorded through the audit-trail contract with actor and correlation identifiers. The decision is propagated to asynchronous work through the platform envelope and revalidated at the consuming boundary; propagation is not authentication.

## Risks / Trade-offs

- [MVP policy model breadth] -> Keep the initial persisted model project-scoped and operation-oriented; do not build a general IAM system.
- [Decision freshness] -> Require validity/expiry and reject stale decisions.
- [Cross-project scope] -> Always bind the decision to the execution's project and association.
- [Service identity and actor identity confusion] -> Keep the contracts distinct and test substitution attempts.
- [Messaging policy migration] -> Default to deny-all and require explicit wiring; existing permissive defaults are removed.

## Migration Plan

1. Add the decision contract and authorization port.
2. Add persisted project-scoped actor permissions and capability policy tables with bootstrap/admin operations.
3. Replace caller-supplied policy and structural checks with decision validation.
4. Add operation-specific enforcement, service-identity validation, runtime-report validation, and denial auditing.
5. Make messaging authorization mandatory and fail closed.
6. Add cross-project, escalation, identity-separation, policy-administration, denial, and fail-closed tests.
