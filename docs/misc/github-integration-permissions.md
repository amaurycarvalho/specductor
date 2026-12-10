# GitHub Integration Permissions and Release Evidence

- Status: Proposed
- Scope: Initial GitHub integration and release-evidence policy
- Related: `openspec/specs/platform-security-governance/spec.md`, `openspec/specs/release-distribution/spec.md`, `openspec/specs/repository-governance/spec.md`

## Purpose

This document identifies the minimum GitHub permissions needed by the initial SpecDuctor integration and the release evidence a published release must provide. Every requested permission scope and every evidence type has an explicit purpose. Unknown or convenience scopes are not requested.

## Access model

- Prefer a **GitHub App** with short-lived installation access tokens over long-lived personal access tokens.
- Installation tokens are scoped to the registered project's repository, requested only when an authorized execution needs them, and injected only into that execution environment.
- Tokens are never stored in repository-managed configuration, images, or deployment bundles; secrets are injected from the external secret source and redacted from logs and artifacts (see `docs/rfcs/0002-secret-management-integration.md`).
- The integration references issues, pull requests, checks, and releases; it does not make GitHub state authoritative over specification or platform lifecycle state.

## Minimum GitHub App permissions

| Permission | Level | Purpose | Why it is needed |
| --- | --- | --- | --- |
| Repository metadata | Read | Resolve the repository identity and default branch | Required by GitHub for any repository access; no content is read |
| Contents | Read | Read repository files, branches, and worktree inputs for an authorized execution | Execution needs repository content; no write is required for the initial governance integration |
| Issues | Read and write | Link execution records to issues and record governed issue references | Issues are collaboration references, not substitutes for specification state |
| Pull requests | Read and write | Read pull-request state and post governed status or review references | Links pull requests to execution and specification records without making them authoritative |
| Checks | Read | Read CI check results for a pull request | Required to reflect validation state in the Control Plane |
| Commit statuses | Read | Read commit status for the referenced revision | Complements checks for validation evidence |
| Actions | Read | Read workflow run status | Confirms CI validation executed; does not trigger or edit workflows |
| Packages | Read | Resolve published image references | Confirms release assets exist; publication is a release-workflow responsibility |

## Explicitly excluded permissions

| Permission | Why excluded |
| --- | --- |
| Administration (write) | No need to change repository settings; branch protection is configured by maintainers, not by executions |
| Organization members or teams | No identity governance is delegated to the integration |
| Secrets (read or write) | Secret values are managed by the external secret source, never by the platform integration |
| Environments or deployments (write) | Deployment is an operator action, not an execution side effect |
| Workflows (write) | Executions must not modify or dispatch CI workflows |
| Packages (write) | Publication is performed by the release workflow under its own identity, not the initial governance integration |

Any additional scope must be justified in the change that introduces it and reviewed against least privilege.

## Release-evidence policy

Each released version records the following evidence. The first four are required for the initial release; the remaining supply-chain evidence is required as release policy matures, in the order listed.

| Evidence | Requirement | Purpose |
| --- | --- | --- |
| Source revision | Required | Ties the release to an exact Git commit on `main` |
| Platform image digest | Required | Identifies the immutable platform image for `linux/amd64` and `linux/arm64` |
| Deployment-bundle version | Required | Pairs the release with the runnable Compose and configuration assets |
| Release version | Required | Connects the artifacts to the Semantic Versioning release and changelog entry |
| Provenance attestation | Maturity-gated | Shows how and from which source the artifacts were built |
| SBOM | Maturity-gated | Lists the components in the released images and bundle |
| Vulnerability scan | Maturity-gated | Records known vulnerabilities at release time |
| Signature | Maturity-gated | Allows consumers to verify artifact integrity and origin |

- Pull-request CI validates but does not publish stable release assets; release evidence is produced only by the release workflow.
- `latest`, `stable`, and development tags are convenience pointers; the release record's version tag and digest are the reproducible references.
- The release record must link every evidence item to the release version and source revision.

## Verification

- Each permission above lists a concrete purpose and is the minimum level needed for that purpose.
- Every evidence type lists its purpose and whether it is required initially or maturity-gated.
- No requested permission exposes secret values, member identity, deployment control, or workflow mutation.
