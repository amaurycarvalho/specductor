# ADR-0001: Control Plane and Execution Plane

- Status: Accepted
- Date: 2026-12-10
- Source: `openspec/changes/archive/2026-12-10-establish-specductor-foundation/design.md`
- Related: `docs/PRD.md`, `docs/rfcs/0001-restricted-execution-provisioning.md`

## Context

SpecDuctor must run independent projects on shared infrastructure while keeping governance, persistent state, and privileged execution separate. Early integrations and deployment choices must not bind the product to a single client repository, agent, or local-machine assumption. This ADR records the architecture derived from the foundation change using the C4 Model, mapping only C4 levels 1-3.

## Decision

SpecDuctor separates a **Control Plane** that owns governance and persistent state from an **Execution Plane** that runs project work in isolated, least-privilege environments. Agent orchestrators (for example Hermes Agent) are integrations that receive an authorized execution contract and report results; they never become the authoritative owner of platform state.

### C4 Level 1 — System Context

```mermaid
flowchart TB
    operator([Operator / Maintainer])
    developer([Developer])
    auditor([Auditor])
    specductor[SpecDuctor Platform]
    github[GitHub]
    registry[Container Registry]
    llm[LLM Providers]

    operator --> specductor
    developer --> specductor
    auditor --> specductor
    specductor --> github
    specductor --> registry
    specductor --> llm
```

External systems are replaceable integrations: version control (GitHub), container registry (GHCR), and LLM providers.

### C4 Level 2 — Containers

```mermaid
flowchart TB
    subgraph ControlPlane[Control Plane]
        api[Control Plane Service]
        db[(PostgreSQL)]
    end
    subgraph ExecutionPlane[Execution Plane]
        provisioner[Execution Provisioner]
        runner[Project Workspace / Agent Runner]
    end
    operator([Operator]) --> api
    developer([Developer]) --> api
    api --> db
    api -->|authorized execution contract| provisioner
    provisioner -->|isolated container| runner
    runner -->|status / evidence| api
```

- **Control Plane Service**: owns project registration, governance, authorization, lifecycle coordination, integration references, and audit indexes.
- **PostgreSQL**: persistent platform state (projects, policy references, lifecycle transitions, authorizations, approvals, execution records, audit indexes).
- **Execution Provisioner**: the only boundary allowed to receive narrowly scoped container-provisioning authority.
- **Project Workspace / Agent Runner**: runs non-root, project-scoped execution with constrained mounts, egress, resources, and time.

### C4 Level 3 — Components

Level 3 component responsibilities are recorded per container and referenced rather than expanded into code-level detail (C4 level 4 is out of scope for ADRs):

- **Control Plane Service** components: Project Registry, Governance & Policy, Authorization, Execution Lifecycle Coordinator, Integration Adapters (specification frameworks, VCS, CI/CD, registries), Audit Index, and Execution Contract Issuer.
- **Execution Provisioner** components: Request Validator, Runtime Policy Enforcer (mounts, egress, capabilities, limits), Workspace Allocator, and Cleanup Controller.
- **Project Workspace / Agent Runner** components: Agent Integration, Specification Tooling, Build/Test Runtime, and Status/Evidence Reporter.

The level 3 view is referenced for downstream design; level 4 code structure is expressed in source and its own design documents, not in this ADR.

## Consequences

### Positive

- Persistent governance state cannot be silently owned by an agent integration.
- Project isolation is enforceable at a single provisioner boundary.
- Integrations (agents, frameworks, providers) remain replaceable.

### Negative / Trade-offs

- The provisioner remains privileged and must be minimized, authenticated, and audited.
- Two planes increase operational surface compared with a single all-powerful service.
- Provider abstractions must stay limited to genuine replacement seams to avoid premature abstraction.

### Follow-ups

- Define the minimal provisioner API and runtime controls: see `docs/rfcs/0001-restricted-execution-provisioning.md`.
- Select the initial secret-management integration: see `docs/rfcs/0002-secret-management-integration.md`.
