# Design

## Context

`CONTRIBUTING.md` and the foundation's `spec-driven-execution` delta require that `openspec/specs/` reflect only merged behavior and be synchronized deterministically after merge. This change implements that flow.

This change is the primary owner of the SDD lifecycle, specification authority, specification-framework integration, phase transitions, archival, and traceability. It also owns the deterministic post-merge synchronization of deltas into main specifications.

## Goals / Non-Goals

**Goals:**

- Define the SDD lifecycle and its relationship to platform execution and governance.
- Keep the SDD framework configurable and replaceable.
- Synchronize deltas only after a squash merge into `main`.
- Make synchronization deterministic and idempotent.
- Fail safely and support re-running.
- Keep unmerged deltas out of main specs.
- Preserve traceability from execution to specification, implementation, pull request, verification, integration, and archival.

**Non-Goals:**

- Archive changes automatically without review.
- Derive main specs from unmerged branches.
- Replace `openspec archive` where an explicit archive decision is required.
- Make OpenSpec an immutable platform dependency.
- Treat archival as equivalent to final delivery completion.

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

### 6. The SDD lifecycle is explicit and framework-neutral

Specification-driven development remains the central execution methodology. The platform distinguishes specification authoring and refinement, validation, implementation, verification, integration, and archival. The selected SDD framework is configurable and replaceable.

For the initial OpenSpec integration, the expected lifecycle is `explore -> propose -> apply -> verify -> archive`. The platform defines how these framework-specific phases relate to its own execution and governance lifecycle rather than equating them:

| SDD phase | Platform relationship |
| --- | --- |
| explore | Pre-specification investigation; no execution authorization by itself |
| propose | Produces specification artifacts; a Control Plane execution may be requested after authorization |
| apply | Maps to an authorized execution session and implementation work |
| verify | Maps to verification evidence evaluated by the Control Plane |
| archive | Post-integration specification retirement, distinct from final delivery completion |

### 7. Phase transitions require Control Plane authorization

A GitHub label, pull-request state, or framework command does not automatically authorize an SDD phase transition. The Control Plane enforces the relevant authorization and lifecycle rules. Framework-specific phases are recorded as specification references and evidence, not as implicit platform authority.

When phase transitions are coordinated asynchronously, they use the platform messaging contract owned by `add-control-plane-orchestration`. Asynchronous phase-transition events are processed idempotently and are validated by the Control Plane before the transition is recorded, so a duplicated, delayed, or replayed event cannot advance a specification phase by itself. This change references the messaging contract rather than redefining it, and the message broker is never the authority for specification lifecycle, phase transitions, or archival.

### 8. Archival is distinct from final delivery completion

Specification archival is the retirement of an accepted specification or change from active use. Final delivery completion is a Control Plane decision that the execution, verification, integration, and evidence satisfy the project's policy. Where archival is required after integration, it occurs only after the appropriate merge and verification conditions are satisfied. Archival does not by itself complete delivery, and completion does not automatically archive.

### 9. Traceability spans the whole delivery chain

The platform preserves traceability between execution requests, specifications and changes, implementation commits, pull requests, verification results, integration outcomes, and archival evidence. Each link is an explicit reference, not an inferred equivalence.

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
- An archival request that lacks merge or verification evidence is rejected and recorded.

## Risks / Trade-offs

- [Misidentifying the change from a merged commit] → Require an explicit change-scoped merge convention and fail when ambiguous.
- [Two changes in one merge] → Process each contained change deterministically or refuse if ambiguous.
- [Automation becomes an unreviewed authority] → Validate and report; keep archive as a separate explicit decision.
- [Tool version drift] → Pin the OpenSpec version used by the workflow.
- [Framework lock-in] → Keep the lifecycle mapping framework-neutral and the framework configurable.
- [Archival mistaken for completion] → Keep archival and delivery completion as distinct, separately authorized decisions.

## Migration Plan

1. Add the workflow trigger restricted to `main`.
2. Implement change resolution, target computation, and validation.
3. Enable deterministic write and reporting.
4. Define the SDD phase mapping and phase-authorization rules.
5. Define archival prerequisites distinct from delivery completion.
6. Test pre-merge refusal, idempotency, failure recovery, and archival gating.
