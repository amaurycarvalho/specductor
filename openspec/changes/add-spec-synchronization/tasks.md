# Tasks

## 1. Trigger and resolution

- [ ] 1.1 Implement a workflow triggered only by a merged change push to `main`; verify a branch or pull-request trigger makes no change to `openspec/specs/`.
- [ ] 1.2 Implement deterministic change resolution from the merged commit; verify an ambiguous merge fails safely.

## 2. Synchronization

- [ ] 2.1 Compute target main specs from the change deltas and validate them before writing; verify an invalid target aborts without partial writes.
- [ ] 2.2 Write and commit synchronized specs deterministically with a pinned OpenSpec version; verify the same commit yields an identical result.
- [ ] 2.3 Make the flow idempotent; verify a second run for the same merged commit produces no changes.

## 3. Failure and recovery

- [ ] 3.1 Report failures with change name, commit, and reason; verify specs remain at the last successful state.
- [ ] 3.2 Support re-running synchronization to recover; verify convergence to the required state.

## 4. Validation

- [ ] 4.1 Add tests for pre-merge refusal, determinism, idempotency, failure safety, and recovery; verify the suite passes.
- [ ] 4.2 Run `openspec validate add-spec-synchronization --strict` and verify the change validates.
