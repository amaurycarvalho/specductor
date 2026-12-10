# Tasks

## 1. Contract validation

- [ ] 1.1 Implement authenticated contract validation for identity, project, execution, image allowlist and digest; verify invalid or replayed contracts are rejected and recorded.
- [ ] 1.2 Implement mount and egress policy validation from the contract; verify host paths, other projects' paths, and unapproved destinations are rejected.

## 2. Runtime containment

- [ ] 2.1 Enforce non-root execution, no privileged containers, no added capabilities, and no Docker socket; verify privileged and socket requests are denied.
- [ ] 2.2 Implement project-scoped workspace allocation; verify a workload cannot access another project's workspace.
- [ ] 2.3 Enforce CPU, memory, process, and execution-time limits with termination on breach; verify a timeout is reported as a timeout outcome.

## 3. Cleanup and recovery

- [ ] 3.1 Implement deterministic, idempotent cleanup on completion, failure, cancellation, and interruption; verify temporary resources are removed.
- [ ] 3.2 Implement orphan reconciliation and record incomplete cleanup as a recoverable incident.

## 4. Validation

- [ ] 4.1 Implement the containment test from `docs/misc/threat-model.md` covering host escalation, untrusted instructions, and cross-project access; verify all three are denied.
- [ ] 4.2 Add automated tests for contract validation, isolation, limits, and cleanup; verify the suite passes.
- [ ] 4.3 Run `openspec validate add-restricted-execution-provisioning --strict` and verify the change validates.
