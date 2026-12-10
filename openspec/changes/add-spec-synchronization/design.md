# Design

## Context

`CONTRIBUTING.md` and the foundation's `spec-driven-execution` delta require that `openspec/specs/` reflect only merged behavior and be synchronized deterministically after merge. This change implements that flow.

## Goals / Non-Goals

**Goals:**

- Synchronize deltas only after a squash merge into `main`.
- Make synchronization deterministic and idempotent.
- Fail safely and support re-running.
- Keep unmerged deltas out of main specs.

**Non-Goals:**

- Archive changes automatically without review.
- Derive main specs from unmerged branches.
- Replace `openspec archive` where an explicit archive decision is required.

## Decisions

### 1. Merge to main is the only trigger

The workflow triggers on a push to `main` that results from a merged change. It reads the merged commit, finds the change directory it contains, and synchronizes that change's deltas. Running on a branch, pull request, or unmerged ref is rejected. This satisfies the "never before merge" requirement.

### 2. Determinism from a fixed input

The input is the merged commit on `main` and the pinned OpenSpec version. The process reads deltas from `openspec/changes/<change>/specs/`, applies them to `openspec/specs/`, and commits the result with a deterministic message. Given the same commit and version, the output is identical.

### 3. Atomic and fail-safe

Synchronization computes the full target state, verifies it with `openspec validate`, and only then writes. If any step fails, it does not partially write; it reports the failure. This prevents a main spec set that reflects half a change.

### 4. Idempotent and re-runnable

Running the flow for a commit whose deltas are already synchronized produces no changes. A failed run can be re-run to converge. State is derived from `main`, not from a mutable side channel.

### 5. Reported and observable

Failures are reported with the change name, commit, and reason, and remain visible until resolved. Recovery is a re-run, optionally with an explicit operator action, never manual reconstruction from memory.

## Flow

1. Trigger on a push to `main`.
2. Confirm the push is a merged change commit and resolve the change directory.
3. Compute target main specs from the change deltas.
4. Validate the target with `openspec validate`.
5. Write and commit the synchronized specs deterministically.
6. Report success or a failure that leaves specs at the last successful state.

## Failure behavior

- Pre-merge trigger: refuse and make no change.
- Validation failure: abort before writing.
- Write failure: abort and preserve the previous state.
- A reported failure is retried by re-running the same deterministic step.

## Risks / Trade-offs

- [Misidentifying the change from a merged commit] → Require an explicit change-scoped merge convention and fail when ambiguous.
- [Two changes in one merge] → Process each contained change deterministically or refuse if ambiguous.
- [Automation becomes an unreviewed authority] → Validate and report; keep archive as a separate explicit decision.
- [Tool version drift] → Pin the OpenSpec version used by the workflow.

## Migration Plan

1. Add the workflow trigger restricted to `main`.
2. Implement change resolution, target computation, and validation.
3. Enable deterministic write and reporting.
4. Test pre-merge refusal, idempotency, and failure recovery.
