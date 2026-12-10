# Tasks

## 1. SDD lifecycle and authority

- [ ] 1.1 Define the framework-neutral SDD lifecycle and map the initial `explore -> propose -> apply -> verify -> archive` phases to the platform execution and governance lifecycle; verify framework phases are recorded as references and evidence, not platform authorization.
- [ ] 1.2 Keep the specification framework configurable and replaceable; verify a project can select an approved framework without changing the platform lifecycle.
- [ ] 1.3 Enforce Control Plane authorization for SDD phase transitions; verify a GitHub label, pull-request state, or framework command cannot authorize a transition by itself.
- [ ] 1.4 Distinguish specification archival from final delivery completion; verify archival requires merge and verification evidence and does not record completion.
- [ ] 1.5 Verify asynchronous phase-transition events are processed idempotently through the platform messaging contract and require Control Plane authorization, and that the broker is not treated as the authority for specification lifecycle or archival.

## 2. Trigger and resolution

- [ ] 2.1 Implement a workflow triggered only by a merged change push to `main`; verify a branch or pull-request trigger makes no change to `openspec/specs/`.
- [ ] 2.2 Implement deterministic change resolution from the merged commit; verify an ambiguous merge fails safely.

## 3. Synchronization and traceability

- [ ] 3.1 Compute target main specs from the change deltas and validate them before writing; verify an invalid target aborts without partial writes.
- [ ] 3.2 Write and commit synchronized specs deterministically with a pinned OpenSpec version; verify the same commit yields an identical result.
- [ ] 3.3 Make the flow idempotent; verify a second run for the same merged commit produces no changes.
- [ ] 3.4 Preserve traceability links between execution requests, specifications and changes, implementation commits, pull requests, verification results, integration outcomes, and archival evidence; verify each link is an explicit reference.

## 4. Failure and recovery

- [ ] 4.1 Report failures with change name, commit, and reason; verify specs remain at the last successful state.
- [ ] 4.2 Support re-running synchronization to recover; verify convergence to the required state.

## 5. Validation

- [ ] 5.1 Add tests for pre-merge refusal, phase authorization, archival gating, traceability, determinism, idempotency, failure safety, and recovery; verify the suite passes.
- [ ] 5.2 Run `openspec validate add-spec-synchronization --strict` and verify the change validates.
