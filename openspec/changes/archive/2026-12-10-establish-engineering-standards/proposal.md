# Proposal

## Why

SpecDuctor now defines its product and architectural foundation, but nothing records how engineering work itself must be documented and practiced. Without explicit engineering standards, product requirements, architecture decisions, and change proposals can drift into inconsistent formats, undocumented rationale, and incompatible quality practices.

## What Changes

- Introduce a single `engineering-standards` capability that governs how SpecDuctor documents and practices engineering.
- Define product-requirements documentation as a one-page PRD in `docs/PRD.md` following the Lenny's Template 1-Pager structure.
- Define architecture decision records in `docs/adrs/` using the C4 Model, mapping only C4 levels 1-3 and referencing level 3 rather than expanding level 4.
- Define request-for-comments documents in `docs/rfcs/` using the PROBE format (Problem, Root Cause, Options, Better Solution, Evaluations).
- Define the documentation layout: PRD in `docs/`, ADRs in `docs/adrs/`, RFCs in `docs/rfcs/`, and other relevant documents in `docs/misc/`.
- Establish the engineering practices every change must follow: Domain-Driven Design, System Design, Test-Driven Development, Security by Design (Shift Left and Shift Right), Spec-Driven Development, Quality Gates, Evals, Human-in-the-Loop, and creation/use of Skills.
- Produce the initial `docs/PRD.md` 1-Pager, the first ADR derived from `establish-specductor-foundation`, and any RFCs that the foundation decisions require.
- Add README links to the PRD and to `openspec/specs/`.

## Capabilities

### New Capabilities

- `engineering-standards`: Defines documentation formats and locations (PRD, ADR, RFC, misc) and the mandatory engineering practices (DDD, System Design, TDD, Security by Design, Spec-Driven, Quality Gates, Evals, Human-in-the-Loop, Skills) for SpecDuctor work.

### Modified Capabilities

None.

## Impact

This change creates a new capability specification and adds documentation artifacts (`docs/PRD.md`, `docs/adrs/`, `docs/rfcs/`) plus README links. It does not add platform services, APIs, containers, CI workflows, or runtime behavior. A single capability is used instead of separate `engineering-standards` and `architecture-governance` capabilities because both would govern the same engineering documentation surface and would create overlapping, near-duplicate requirements.
