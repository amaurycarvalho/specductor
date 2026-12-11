# Tasks

## 1. Authorization contract

- [ ] 1.1 Define a trusted execution authorization decision value object with actor, project, operation, target, authorized capabilities, outcome, and validity; verify invalid or missing fields are rejected.
- [ ] 1.2 Define an authorization port consumed by the execution and messaging application layers without importing a policy engine; verify the domain layer has no authorization-provider dependency.
- [ ] 1.3 Replace caller-supplied `policy_capabilities` with trusted decision capabilities; verify an escalation attempt is denied and audited.

## 2. Operation enforcement

- [ ] 2.1 Enforce authorization for execution requests including actor permission, project scope, and capability narrowing; verify unauthorized and cross-project requests fail closed.
- [ ] 2.2 Enforce authorization for cancellation, runtime reports, recovery, and reconciliation; verify each operation rejects missing or mismatched decisions.
- [ ] 2.3 Enforce authorization for approval requests and decisions; verify unauthorized actors cannot request or decide approvals.
- [ ] 2.4 Audit every denial with actor, correlation identifier, attempted operation, target, and outcome; verify audit records are committed with the failure path.

## 3. Messaging authorization

- [ ] 3.1 Require producer authorization before Outbox publication and consumer authorization before Inbox processing; verify omitted policy denies both operations.
- [ ] 3.2 Revalidate consumed messages against current scenario state and policy; verify a message cannot grant capability, approval, or scope.
- [ ] 3.3 Add least-privilege credential policy coverage and verify no unrestricted broker account is required by the application contract.

## 4. Trusted policy source and administration

- [ ] 4.1 Add persisted project-scoped actor permissions and capability policy data with migration support; verify missing policy data fails closed.
- [ ] 4.2 Implement the execution-facing policy adapter that returns trusted decisions from that data and verify it ignores caller policy claims.
- [ ] 4.3 Add authorized policy administration and bootstrap operations and verify ordinary execution or messaging callers cannot create or override trusted policy.
- [ ] 4.4 Add test fixtures for authorized, unauthorized, cross-project, and capability-escalation scenarios; verify decisions are deterministic.

## 5. Identity and messaging trust

- [ ] 5.1 Add explicit types or contracts distinguishing human/agent actor identity, authenticated service identity, authorization decisions, and runtime-reported metadata; verify they cannot be substituted for one another.
- [ ] 5.2 Validate trusted service identity and permitted message operation before publish/consume; verify a message payload cannot establish producer, actor, service, capability, scope, or approval.
- [ ] 5.3 Validate runtime-reported events against execution binding, correlation, authorization context, and permitted transition; verify authenticated transport does not make the report trusted.

## 6. Verification

- [ ] 6.1 Add unit and PostgreSQL integration tests for unauthorized actors, cross-project attempts, capability escalation, denied cancellation, denied reports, denied recovery, and denied approvals.
- [ ] 6.2 Add tests proving `ActorContext` alone grants nothing, caller policy claims are ignored, and service identity does not grant actor permission.
- [ ] 6.3 Add tests proving messaging publication and consumption fail closed without a trusted decision and that payload claims grant nothing.
- [ ] 6.4 Add policy administration/bootstrap authorization tests and verify ordinary callers cannot mutate policy.
- [ ] 6.5 Run strict OpenSpec validation for this change and the affected capabilities.
