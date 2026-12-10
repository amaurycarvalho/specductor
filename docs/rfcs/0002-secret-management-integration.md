# RFC-0002: Initial Secret-Management Integration

- Status: Proposed
- Date: 2026-12-10
- Source: `openspec/changes/archive/2026-12-10-establish-specductor-foundation/design.md` (Decisions 4 and 5; Open Questions)
- Related: `docs/adrs/0001-control-plane-execution-plane.md`, `docs/rfcs/0001-restricted-execution-provisioning.md`

## Problem

Executions need project-scoped credentials (for example a GitHub token) while the platform must not store secrets in repository-managed configuration, logs, or artifacts. A credential injected into an execution is accessible to that environment's agent and code, so its scope and lifetime must be minimal. The platform needs a secret-management integration that supports rotation, recovery, and redaction.

## Root Cause

The foundation separates platform credentials from execution credentials but does not yet choose a secret source. Without a defined integration, secrets risk being embedded in Compose bundles, images, or client configuration, where they are hard to rotate and easy to leak. The root cause is the absence of a scoped, external secret source with explicit injection and redaction semantics.

## Options

1. **Secrets in Compose/environment files committed with deployment bundles**
   - Simple, but violates external-configuration and leak-prevention rules. Rejected.
2. **Secrets baked into images**
   - Immutable and leak-prone, impossible to rotate without rebuilding. Rejected.
3. **Host-provided secret source with scoped injection**
   - The platform reads from an external secret source and injects only project-scoped, short-lived credentials into the authorized environment.
4. **Full secret-management platform bundled with SpecDuctor**
   - Strong features, but increases local setup and operational burden beyond the foundation's local-first scope.

## Better Solution

Adopt option 3: an **external secret source with scoped injection**. The Control Plane resolves non-secret references; the provisioner injects the resolved value only into the authorized execution environment; logs and artifacts record references, never values. The integration must support:

- rotation and recovery of project-scoped credentials;
- least-privilege scope and short lifetime per execution;
- redaction in logs, evidence, and error messages;
- separation between platform credentials and execution credentials;
- removal from workspace and cleanup after the execution ends.

The specific product is selected in a follow-up decision after evaluating the local options against these requirements.

## Evaluations

- **Security**: Keeps secret values out of repository-managed configuration and limits exposure to the authorized environment.
- **Rotatability/Recovery**: External source supports rotation and restore without rebuilding images or bundles.
- **Operability**: Fits the local-first Docker Compose profile if the source can run as a documented external dependency.
- **Compatibility**: Preserves external-configuration rules across local and remote deployment profiles.
- **Residual risks**: Injected secrets remain readable by the receiving agent and code; mitigate with minimal scope, short lifetime, and post-run cleanup.
- **Acceptance**: An evaluation demonstrates rotation, recovery, scoped injection, and log redaction, with no secret value present in repository-managed configuration.
