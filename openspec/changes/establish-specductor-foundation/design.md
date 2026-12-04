# Design

## Context

The repository contains the initial SpecDuctor foundation change and no implemented platform. This refinement preserves the approved product direction while making deployment, operations, domain ownership, execution containment, and release assets explicit. See `proposal.md` and the capability deltas for normative requirements.

The first deployment profile is a developer workstation running Docker Compose. It is one profile of a deployment-independent product, not a separate local product.

## Goals / Non-Goals

**Goals:**

- Define a portable Control Plane / Execution Plane architecture and its ownership boundaries.
- Define project, repository, execution, workspace, and specification relationships without prescribing a database schema.
- Define deployment operations, data lifecycle, compatibility, and release-asset requirements.
- Define least-privilege execution boundaries without choosing a security product.

**Non-Goals:**

- Implement services, APIs, Docker Compose files, CI/CD workflows, images, onboarding, secret management, or a complete delivery pipeline.
- Create client-project configuration, credentials, business rules, source code, or machine-specific paths.
- Commit to distributed scheduling, Kubernetes, native Windows/macOS images, or persistent runners.

## Decisions

### 1. Control Plane and Execution Plane have distinct authority

The Control Plane owns persistent platform state, project registration and governance, authorization, execution records, lifecycle coordination, integration references, and audit indexes. The Execution Plane owns project-scoped workspaces, branches and worktrees, coding-agent runs, specification tools, builds, tests, temporary runtime dependencies, logs, artifacts, cleanup, and status reporting.

Hermes Agent is an initial orchestration integration, not the authoritative owner of platform state. It receives an authorized execution contract and reports results to the Control Plane. A single all-powerful agent service was rejected because it conflates governance, persistence, and privileged execution. A distributed control system was rejected as premature.

### 2. The execution contract is conceptual and governed

Each delegated execution is identified and bound to project and repository context, authorized capabilities, input/output references, timeout, cancellation semantics, status reporting, evidence/audit references, and failure/recovery semantics. The contract defines accountability without specifying a transport protocol or complete API.

Specification lifecycle, governance, agent execution, Git integration, and delivery state remain distinct but linked. OpenSpec and SpecKit are initial specification-framework candidates; GitHub Issues and pull requests are collaboration integrations. Neither a GitHub label nor an agent report alone proves a governed transition.

### 3. Project owns repositories and execution resources

A Project is the durable ownership and governance boundary. It may contain multiple Repositories; the initial profile may support one primary repository while preserving the relationship. An Execution Request requests work, an Execution Session records a bounded run, a Workspace contains session work material, and a Specification provides SDD inputs. Git Issues and Pull Requests are external Git references, not substitutes for these concepts.

Every persistent record and temporary resource carries a project identity. Shared workspaces or global credentials were rejected because they permit cross-project leakage.

### 4. Execution environments are contained and inputs are untrusted

Execution workloads run non-root without privileged containers, unrestricted capabilities, or unrestricted Docker socket access. A restricted provisioner or execution service validates an authorized request's project, execution, image, mounts, network egress, resource and time limits, and cleanup policy. It is the only boundary that can receive narrowly scoped container-provisioning authority.

Repository content, external instructions, generated artifacts, and agent output are untrusted input. Platform credentials and execution credentials are separate. A credential injected into an execution is accessible to its agent and code; its scope must therefore be minimal and project-specific. Direct Docker-socket mounting for orchestrators was rejected.

### 5. Local-first operations use portable contracts

The initial profile uses Docker Compose, a Control Plane service, Execution Plane/provisioner service, PostgreSQL, persistent volumes, health checks, and documented networks. Persistent platform state includes project metadata, policy references, lifecycle transitions, authorizations, approvals, execution records, and audit indexes. Temporary data includes workspaces, worktrees, transient containers, caches, and non-retained logs.

PostgreSQL is the initial relational store to avoid a planned SQLite migration. Backup/restore, retention, observability, and recovery apply to persistent state and retained evidence; temporary data has explicit cleanup semantics. Remote environments reuse the same component contracts while supplying external storage, networking, authentication, secrets, backups, administration, and capacity configuration. Kubernetes was rejected as unnecessary at this stage.

### 6. Integration profiles exist only at replacement seams

Provider boundaries are justified for specification frameworks, orchestrators, coding agents, LLM providers, version control, CI/CD, execution environments, secret sources, and registries. Initial profiles may use Hermes Agent, OpenCode, DeepSeek, OpenSpec, SpecKit, GitHub, GitHub Actions, and GHCR. Provider configuration remains project- or deployment-scoped; internal utilities do not gain abstractions merely for symmetry.

### 7. Releases distribute runnable, traceable assets

GHCR publishes versioned, digest-addressable `ghcr.io/<owner>/specductor` platform images for `linux/amd64` and `linux/arm64`. Releases separately identify platform images, execution-environment images, and downloadable deployment bundles with Compose files and configuration templates. This allows an operator to run a published release without cloning source.

Pull-request CI validates but does not publish stable assets. Release workflows connect images and bundles to source revisions, version compatibility, and, as policy matures, provenance, SBOMs, vulnerability scans, and signatures. `latest`, stable, and development tags are convenience pointers; version tag and digest are reproducible deployment references.

### 8. Documentation is governed product surface

All project-maintained documentation, specifications, configuration descriptions, and examples are English. Examples use fictitious independent projects and non-sensitive portable values. This change creates the project README and CONTRIBUTING guide, each with dedicated user and developer sections. Future changes may add conduct, security, license, changelog, architecture, deployment, configuration, development, and release documents with distinct ownership.

### 9. Specification changes stay in deltas until merge

An in-progress change keeps its normative behavior in `openspec/changes/<change>/specs/` deltas. `openspec/specs/` contains only behavior already merged into the main branch. A deterministic post-merge workflow synchronizes accepted deltas into `openspec/specs/` after the change's pull request is squash-merged into main; it does not run before merge and does not derive main specs from unmerged branches. This prevents main specifications from claiming capabilities that do not yet exist on main and keeps the synchronization repeatable.

## Risks / Trade-offs

- [The provisioner remains privileged] → Minimize and authenticate its contract; allowlist images, mounts, networks, and operations; audit every request.
- [Containment controls differ by container runtime] → Define portable policy outcomes first and validate each supported deployment profile.
- [PostgreSQL increases local setup cost] → Supply a Compose profile and backup/restore guidance rather than an incompatible local data model.
- [Release bundles can drift from images] → Version bundles and publish compatibility metadata tied to source revision and image digest.
- [Provider interfaces can become premature abstraction] → Limit them to stated replacement seams.
- [Persistent runners retain state] → Use ephemeral task environments as the baseline and require an explicit future decision for persistent runners.

## Migration Plan

1. Approve this foundation; no platform state exists to migrate.
2. Create separate follow-up changes for documentation, project domain/lifecycle, restricted provisioning, local deployment, secret integration, GitHub integration, and CI/release distribution.
3. Before enabling each capability, validate its relevant authorization, isolation, recovery, and compatibility evidence.
4. Introduce remote deployment adapters only after local component contracts are verified; use versioned images, compatibility metadata, database backups, and cleanup procedures for upgrade or rollback.

## Open Questions

- Which local secret-management integration provides the required rotation and recovery behavior?
- What minimal provisioner API and runtime controls demonstrably prevent host or cross-project escalation?
- What retention, backup, and recovery objectives apply to audit records and retained artifacts?
- Which GitHub App or token scopes are sufficient for the initial integration?
- What release-policy threshold governs SBOMs, scanning, provenance, and signing?
- Which application, database schema, deployment-bundle, and configuration compatibility policy will support the first upgrade and rollback path?
- Which execution types, if any, justify persistent project-level runners after ephemeral environments are established?
- Which automation executes the post-merge specification synchronization, and how does it report or recover from a failed synchronization without leaving `openspec/specs/` inconsistent with main?
