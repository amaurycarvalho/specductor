# Proposal

## Why

The foundation establishes that a Project is the durable ownership and governance boundary and that a project may own multiple repositories, but it does not yet define how registration, the project-to-repository relationship, or governed execution records are modeled and persisted. Without this change, implementation could collapse project and repository into one entity or store execution history without project scope.

## What Changes

- Introduce the `project-registration` capability and its domain model.
- Define independent project registration with project-scoped configuration and governance references.
- Define a project-to-repository relationship that supports multiple repositories while allowing the initial single-primary-repository profile.
- Define distinct Project, Repository, Execution Request, Execution Session, Workspace, Specification, GitHub Issue, and Pull Request concepts with explicit relationships.
- Define governed execution records that bind an execution request and session to a project, repository, workspace, and specification reference, while treating an orchestration runtime session as a correlated attribute rather than platform state.
- Keep Git issues and pull requests as external references rather than replacements for these records.
- Preserve a multi-repository model and enforce project isolation across all project-owned records and resources.

## Capabilities

### New Capabilities

- `project-registration`: Registers independent projects, associates repositories, and records project-scoped governed execution records.

### Modified Capabilities

None.

## Impact

This change adds a new capability specification, design, and implementation tasks for the project domain and persistence. It does not define the Control Plane execution contract, provisioning, deployment, GitHub integration, or release distribution, which are separate changes. See `openspec/changes/establish-specductor-foundation/` and `docs/PRD.md`.
