# RFC-0003: Persistent Project-Level Runner Evaluation

- Status: Proposed
- Date: 2026-12-10
- Source: `openspec/changes/archive/2026-12-10-establish-specductor-foundation/design.md` (Decision 4 and 5; Open Questions)
- Related: `docs/rfcs/0001-restricted-execution-provisioning.md`, `docs/misc/threat-model.md`, `docs/misc/data-retention-and-recovery.md`

## Problem

SpecDuctor's baseline is an ephemeral execution environment per session. Ephemeral environments are strongly isolated and easy to reason about, but they can waste time on repeated dependency installation and build setup. Some execution types might benefit from a persistent project-level runner that keeps caches or tooling between sessions. The question is whether any execution type justifies that persistence now, and if so, how to keep it isolated, cleanable, and recoverable.

## Root Cause

The foundation treats ephemeral task environments as the baseline and requires an explicit future decision before introducing persistent runners. Without an evaluation, teams could add long-lived runners for convenience, reintroduce cross-project state, and make cleanup and recovery ambiguous. The root cause is the absence of a decision method that weighs build efficiency against isolation, cleanup, and recovery cost.

## Options

1. **Ephemeral environment per session (baseline)**
   - Maximum isolation and simplicity; every session starts clean and is destroyed after use. Cost is repeated setup.
2. **Persistent project-level runner per project**
   - Keeps caches and tooling between sessions, but retains state, widens the blast radius, and complicates cleanup and recovery.
3. **Ephemeral environment with project-scoped ephemeral cache volume**
   - Keeps a cache scoped to one project while the runner itself is ephemeral; cache is disposable and never authoritative.
4. **Shared global runner or cache across projects**
   - Maximizes reuse, but directly violates project isolation and is rejected by the foundation.

## Better Solution

Adopt option 3 as the preferred direction and defer option 2: prefer ephemeral environments with an optional **project-scoped, disposable cache volume**, and introduce a persistent runner only if a measured execution type cannot meet its targets with ephemeral compute plus scoped caching.

Recommendation by execution type:

- **Specification, review, and short-lived agent sessions:** ephemeral only. Setup cost is low and isolation is worth more than reuse.
- **Builds and test suites with expensive dependency resolution:** ephemeral runner plus a project-scoped disposable cache. This captures most of the reuse benefit without retaining a runnable runner.
- **Long-running or stateful workloads:** not justified initially. Evaluate a persistent runner only with a recorded decision that meets the conditions below.

Conditions for any future persistent project-level runner:

1. **Isolation:** the runner belongs to exactly one project, uses a dedicated project-scoped workspace and network, never shares credentials or caches with another project, and still runs non-root without the Docker socket.
2. **Cleanup:** the runner has an explicit, audited reset or teardown policy, and its cache and workspace are classified as temporary, non-authoritative data.
3. **Recovery:** an interrupted runner can be reset to a known clean state; authoritative state lives only in the Control Plane, so recovery never depends on runner state.
4. **Justification:** a measured baseline shows the ephemeral-plus-cache approach cannot meet the execution type's time or resource targets.

## Evaluations

- **Isolation:** Options 1 and 3 preserve project isolation; option 2 requires strict scoping; option 4 is rejected.
- **Efficiency:** Option 3 recovers most dependency-reuse benefit while keeping the runner ephemeral. Option 2 adds further reuse at the cost of retained state.
- **Cleanup:** Option 3 caches are disposable and can be dropped at any time. Option 2 needs a reset policy and audit to avoid drift.
- **Recovery:** Options 1 and 3 recover by recreating the environment. Option 2 recovery depends on resetting runner state, so runner state must never be authoritative.
- **Operability:** Options 1 and 3 fit the local Docker Compose profile; option 2 adds long-lived capacity and patching duties.
- **Cost/Complexity:** Option 3 is a small addition to the ephemeral baseline. Option 2 is significantly more complex and is deferred.
- **Acceptance:** A future persistent-runner proposal is accepted only if it demonstrates isolation, audited cleanup, recovery without authoritative runner state, and a measured need that ephemeral compute plus project-scoped caching cannot satisfy. The initial recommendation is to keep the ephemeral baseline and add project-scoped disposable caching when measurements justify it.
