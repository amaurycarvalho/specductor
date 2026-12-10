# SpecDuctor — Product Requirements (1-Pager)

## Problem

Teams want to delegate real software delivery to AI agents, but ad-hoc prompting produces unreviewable changes, leaking credentials, and delivery state that cannot be audited. Multiple independent projects run against shared tooling with no isolation, governance, or traceability between specification, execution, and merge.

## Target Users

- Operators who run independent software projects (ASF) on a shared platform.
- Developers who turn specifications into reviewed, tested, merged changes.
- Maintainers and auditors who need governance, approvals, and evidence.

## Value Proposition

SpecDuctor orchestrates software execution from structured specifications through AI agents and engineering workflows, producing verifiable delivery. A Control Plane owns governance and persistent state; isolated Execution Plane workloads run project work without cross-project leakage.

## Scope

**In scope**

- Independent, multi-project registration with project-scoped isolation.
- Specification-driven lifecycle in which specifications remain authoritative over issue and pull-request state.
- Governed, least-privilege execution with human approval gates and audit records.
- Local-first Docker Compose deployment that evolves to remote environments on the same contracts.
- Traceable, versioned container and deployment-bundle releases.

**Out of scope**

- Kubernetes, distributed scheduling, or persistent runners as a baseline.
- Client-project source code, credentials, or business rules inside this repository.
- A single hard-coded specification framework, agent, or LLM provider.

## Success Measures

- A new independent project can be registered and executed without cross-project access.
- Every governed transition is backed by a specification state and an audit record.
- A published release runs from versioned assets without cloning source, on `linux/amd64` and `linux/arm64`.
- Human approval gates and quality gates block ineligible transitions by default.

## Where the details live

- Normative behavior: [`openspec/specs/`](../openspec/specs/).
- Architecture decisions: [`docs/adrs/`](adrs/).
- Change proposals: [`docs/rfcs/`](rfcs/).
- Engineering standards: `engineering-standards` capability (see `openspec/specs/`).
