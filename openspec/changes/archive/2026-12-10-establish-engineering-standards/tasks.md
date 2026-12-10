# Tasks

## 1. Engineering standards capability

- [x] 1.1 Create the `engineering-standards` delta covering documentation locations, PRD 1-Pager, ADR C4 levels 1-3, RFC PROBE, and the required practices; verify `openspec validate establish-engineering-standards --strict` succeeds.
- [x] 1.2 Review `docs/` ownership so PRD, ADRs, RFCs, and other documents have non-overlapping responsibilities; verify no document is duplicated across `docs/PRD.md`, `docs/adrs/`, `docs/rfcs/`, and `docs/misc/`.

## 2. Initial documents from the foundation

- [x] 2.1 Write `docs/PRD.md` as a Lenny's Template 1-Pager covering problem, target users, value proposition, scope, and success measures; verify it stays within one page and links to specifications for detail.
- [x] 2.2 Write `docs/adrs/0001-control-plane-execution-plane.md` from `establish-specductor-foundation` using context, decision, status, consequences, and C4 levels 1-3 with level 3 referenced; verify no level 4 diagram is included.
- [x] 2.3 Write PROBE RFCs under `docs/rfcs/` for the foundation's unresolved decisions that require evaluation (for example restricted provisioning/runtime containment and secret management); verify each RFC contains Problem, Root Cause, Options, Better Solution, and Evaluations.

## 3. Discovery links

- [x] 3.1 Add README links to `docs/PRD.md` and `openspec/specs/`; verify both relative links resolve and the existing User/Developer structure is preserved.

## 4. Integration checks

- [x] 4.1 Run `openspec validate establish-engineering-standards --strict` and verify the change validates.
- [x] 4.2 Verify the new documents follow their own templates and that the README, PRD, ADR, and RFCs are mutually consistent with the foundation.

## Workflow follow-up

- Review this planning change before implementation and confirm the initial ADR and RFC selection.
- After merge, synchronize the accepted delta into `openspec/specs/` through the deterministic post-merge flow.
- Apply the engineering standards to every subsequent change.
