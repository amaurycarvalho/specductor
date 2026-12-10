# Tasks

## 1. Contract validation

- [ ] 1.1 Implement authenticated contract validation for identity, project, execution, image allowlist and digest; verify invalid or replayed contracts are rejected and recorded.
- [ ] 1.2 Implement mount and egress policy validation from the contract; verify host paths, other projects' paths, and unapproved destinations are rejected.
- [ ] 1.3 Verify the provisioner is the only component authorized to create and manage execution containers and that no orchestration runtime or workload receives Docker socket access.

## 2. Runtime containment

- [ ] 2.1 Enforce non-root execution, no privileged containers, no added capabilities, and no Docker socket; verify privileged and socket requests are denied.
- [ ] 2.2 Implement project-scoped workspace allocation; verify a workload cannot access another project's workspace.
- [ ] 2.3 Enforce CPU, memory, process, and execution-time limits with termination on breach; verify a timeout is reported as a timeout outcome.
- [ ] 2.4 Verify a single orchestration runtime can serve multiple projects while workspaces, credentials, networks, and evidence stay isolated, and that profiles or sessions are not relied on as security boundaries.

## 3. Credentials and untrusted input

- [ ] 3.1 Implement project- and execution-scoped credential injection with non-secret references and log/evidence redaction; verify a credential cannot be used outside its scope.
- [ ] 3.2 Verify an injected credential is treated as accessible to the agent and code in its environment and that least privilege limits its exposure.
- [ ] 3.3 Verify untrusted repository, specification, GitHub, external-document, and agent-generated content cannot expand capabilities, credentials, or execution policy, including after an authenticated webhook delivery.

## 4. Cleanup and recovery

- [ ] 4.1 Implement deterministic, idempotent cleanup on completion, failure, cancellation, and interruption; verify temporary resources are removed.
- [ ] 4.2 Implement orphan reconciliation and record incomplete cleanup as a recoverable incident.
- [ ] 4.3 Perform credential revocation and physical cleanup for a de-association or removal only after the owning state transition commits; verify no irreversible cleanup precedes the commit.
- [ ] 4.4 Keep logical de-association or removal distinct from physical cleanup and reconcile partial cleanup or revocation failures; verify idempotent retry and that pending or failed physical cleanup is tracked.

## 5. Asynchronous provisioning and messaging

- [ ] 5.1 Consume provisioning, termination, and cleanup commands from the platform messaging contract and publish started, completed, failed, and cleanup events; verify the Control Plane and provisioner do not require synchronous coupling for these operations.
- [ ] 5.2 Make provisioning commands idempotent per operation identity and record state before acknowledging; verify a duplicate command does not create a second environment or workspace.
- [ ] 5.3 Restrict provisioner broker access to the queues and least-privilege credentials it needs; verify a command outside the authorized contract is rejected and execution workloads receive no broker credentials.
- [ ] 5.4 Reconcile uncertain container outcomes using stable execution and operation identifiers; verify an unknown container result is reconciled rather than assumed to have had no effect.

## 6. Validation

- [ ] 6.1 Implement the containment test from `docs/misc/threat-model.md` covering host escalation, untrusted instructions, prompt injection, and cross-project access; verify each is denied.
- [ ] 6.2 Add automated tests for contract validation, image allowlists, isolation, credentials, limits, asynchronous provisioning lifecycle, idempotency, and cleanup; verify the suite passes.
- [ ] 6.3 Run `openspec validate add-restricted-execution-provisioning --strict` and verify the change validates.
