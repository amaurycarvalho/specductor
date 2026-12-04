# Tasks

## 1. Foundation documentation and specification activities

- [ ] 1.1 Review Foundation artifacts for aligned Control Plane, Execution Plane, project-domain, security, deployment, release, and repository-governance terminology; verify `openspec validate establish-specductor-foundation --strict` succeeds.
- [ ] 1.2 Define the scope and ownership of future English-language conduct, security, license, changelog, architecture, deployment, configuration, development, and release documentation; verify each planned document has a non-overlapping responsibility.
- [ ] 1.3 Define the versioning policy for platform images, execution-environment images, deployment bundles, database schema, and configuration compatibility; verify the policy includes an upgrade and rollback decision record.
- [ ] 1.4 Create `README.md` with the project description and dedicated User and Developer sections that link to the corresponding `CONTRIBUTING.md` sections; verify both relative links resolve.
- [ ] 1.5 Rewrite `CONTRIBUTING.md` for SpecDuctor with User and Developer contribution guidance covering issues, worktrees, branches, commits, changelog, versioning, branch protection, and post-merge specification synchronization; verify it matches the `repository-governance` and `spec-driven-execution` deltas.

## 2. Open questions requiring investigation

- [ ] 2.1 Investigate a local secret-management integration, including rotation, recovery, scoped injection, and log redaction; verify the chosen approach never requires a secret value in repository-managed configuration.
- [ ] 2.2 Threat-model the restricted provisioner contract, runtime controls, mount policy, network egress policy, and resource/time limits; verify the analysis addresses host escalation, untrusted repository instructions, and cross-project access.
- [ ] 2.3 Define retention classes and backup/recovery objectives for platform state, audit records, logs, artifacts, and temporary execution data; verify a proposed recovery exercise identifies authoritative and disposable data.
- [ ] 2.4 Identify the minimum GitHub App or token permissions and release-evidence policy for the initial integration; verify each requested scope and evidence type has a documented purpose.
- [ ] 2.5 Evaluate whether any execution type justifies a persistent project-level runner after ephemeral environments are available; verify the recommendation addresses isolation, cleanup, and recovery.

## 3. Subsequent OpenSpec implementation changes

- [ ] 3.1 Create a follow-up change for project registration, the project-to-repository relationship, and governed execution records; verify it preserves a multi-repository model while supporting the initial single-primary-repository profile.
- [ ] 3.2 Create a follow-up change for the Control Plane lifecycle and orchestration contract; verify it records execution identity, capability authorization, timeout, cancellation, status, evidence, and recovery semantics without making Hermes authoritative.
- [ ] 3.3 Create a follow-up change for restricted Execution Plane provisioning and project-scoped workspaces; verify it enforces non-root execution, no privileged containers, no unrestricted Docker socket, mount/egress policies, and project isolation.
- [ ] 3.4 Create a follow-up change for local Docker Compose deployment and operational behavior; verify a published release can start from versioned deployment assets with health signals, external configuration, backup/restore guidance, and compatibility metadata.
- [ ] 3.5 Create a follow-up change for GitHub governance integration; verify Git issues and pull requests remain linked to, rather than substitutes for, specification and platform lifecycle states.
- [ ] 3.6 Create a follow-up change for CI and release distribution; verify pull-request validation does not publish stable assets and released `linux/amd64` and `linux/arm64` platform images, digests, and deployment bundles are traceable to source.
- [ ] 3.7 Create a follow-up change for repository governance and the contribution workflow; verify it enforces Keep a Changelog, Semantic Versioning, Conventional Commits, one worktree per issue, protected main with linear history, required pull request and CI, squash-only merge, squash messages from Conventional Commits pull-request titles, human-only `Co-authored-by:` trailers, and `Assisted-by:` trailers for tools or agents.
- [ ] 3.8 Create a follow-up change for post-merge specification synchronization; verify `openspec/specs/` reflects exclusively behavior already merged into main and that synchronization runs deterministically after merge, never before.

## Workflow follow-up

- Resolve or explicitly accept the open questions in `design.md` before approving a dependent implementation change.
- Review this planning-only Foundation change before creating and prioritizing the subsequent changes above; do not apply or archive it as part of this refinement.
- Apply the repository-governance rules and the post-merge synchronization flow to every subsequent change after this foundation is approved.
