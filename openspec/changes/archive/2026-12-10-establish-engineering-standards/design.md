# Design

## Context

SpecDuctor has an approved foundation (`establish-specductor-foundation`) but no engineering-standards capability and no populated `docs/` artifacts. The `docs/` tree already reserves `docs/PRD.md`, `docs/adrs/`, `docs/rfcs/`, and `docs/misc/` as empty locations. This design explains how the standards are recorded and how the initial documents are derived. See `proposal.md` for motivation and `specs/engineering-standards/spec.md` for normative behavior.

## Goals / Non-Goals

**Goals:**

- Adopt one capability that owns documentation formats, documentation locations, and mandatory engineering practices.
- Provide copy-friendly templates so each document type has a stable, reviewable shape.
- Produce an initial, coherent set of documents derived from `establish-specductor-foundation` rather than inventing new product scope.

**Non-Goals:**

- Define platform runtime behavior, APIs, schemas, or deployment assets.
- Choose specific tooling products for evals, quality gates, or security scanning.
- Populate every future ADR or RFC; only the documents needed to anchor the current foundation are created.

## Decisions

### 1. One `engineering-standards` capability instead of two

A single capability owns documentation formats, locations, and engineering practices. Split capabilities (`engineering-standards` plus `architecture-governance`) were rejected because both would govern the same documents and practices, producing overlapping requirements that must be kept in sync. A single cohesive boundary is easier to evolve and validate.

### 2. Documentation locations are fixed and non-duplicated

The PRD lives at `docs/PRD.md`; ADRs under `docs/adrs/`; RFCs under `docs/rfcs/`; other relevant documents under `docs/misc/`. Fixed locations let links and reviews stay stable. Documents are not copied across directories; a document lives in exactly one place and is referenced by link.

### 3. PRD uses the Lenny's Template 1-Pager

The PRD follows Lenny's Template 1-Pager: problem, target users, value proposition, scope, and success measures on one page. A long-form PRD was rejected because the foundation already captures architecture and behavior in OpenSpec; the PRD should stay a concise product anchor that points to specifications for detail.

### 4. ADRs use the C4 Model, levels 1-3 only

Each ADR records context, decision, status, and consequences, and includes or links C4 views for levels 1 (context), 2 (containers), and 3 (components). Level 4 (code) is referenced through the level-3 view rather than expanded, so ADRs stay decision-focused and do not duplicate source code. Alternative notations (free-form ADRs, full UML) were rejected for inconsistent structure or unnecessary detail.

### 5. RFCs use PROBE

RFCs use the PROBE structure: Problem, Root Cause, Options, Better Solution, Evaluations. This forces an explicit problem statement and root-cause analysis before options, which keeps proposals from jumping to a preferred solution. The initial RFCs are derived from the open questions and trade-offs in `establish-specductor-foundation` instead of new scope.

### 6. Engineering practices are normative, tooling-neutral

DDD, System Design, TDD, Security by Design (Shift Left and Shift Right), Spec-Driven Development, Quality Gates, Evals, Human-in-the-Loop, and Skills are recorded as behavior requirements, not tool mandates. Quality Gates, Evals, and Human-in-the-Loop are described by their blocking outcome so specific products can be selected in later changes. Skills reuse existing project Skills (for example the OpenSpec skills under `.agents/skills/` and `.opencode/skills/`) and capture recurring workflows as new Skills.

### 7. Initial documents derive from the foundation

- `docs/PRD.md` summarizes the product intent already stated in `establish-specductor-foundation` in 1-Pager form.
- `docs/adrs/0001-control-plane-execution-plane.md` records the Control Plane / Execution Plane decision from the foundation design, using C4 levels 1-3.
- `docs/rfcs/` receives PROBE RFCs only for the foundation's unresolved decisions that need evaluation before implementation, such as restricted provisioning/runtime containment and the initial secret-management integration.

### 8. README links are added without restructuring

The README gains links to the PRD and to `openspec/specs/` near the existing product description and SDD badge, preserving the current User/Developer structure.

## Risks / Trade-offs

- [Templates can become rigid] → Keep each template minimal and allow `docs/misc/` for documents that do not fit.
- [PRD and OpenSpec specs can drift] → Keep the PRD a 1-Pager that links to specifications for normative detail.
- [C4 level boundaries are subjective] → Fix the cut at level 3 and require referencing, not expanding, level 4.
- [PROBE recasts existing decisions] → Derive RFCs only from unresolved foundation questions; do not reopen settled decisions.
- [Tooling-neutral practices are hard to verify] → Quality Gates make verification observable through merge-blocking outcomes.

## Migration Plan

1. Add the `engineering-standards` capability delta.
2. Create `docs/PRD.md`, the first ADR, and the initial RFCs from the foundation.
3. Add README links to the PRD and `openspec/specs/`.
4. Apply the standards to every subsequent change after this change is merged and its deltas are synchronized into `openspec/specs/`.

## Open Questions

- Which specific tools implement quality gates, evals, and security scanning in later changes?
- Which Secret-management integration is adopted; this is tracked as an RFC rather than decided here.
