# Design

## Context

The foundation keeps GitHub Issues and pull requests as collaboration integrations and states that neither a GitHub label nor an agent report alone proves a governed transition. `docs/misc/github-integration-permissions.md` defines minimum scopes and evidence. This change defines the first integration.

This change is the primary owner of GitHub governance, issue and pull request lifecycle, authorization boundaries, status synchronization, and untrusted external input handling.

## Goals / Non-Goals

**Goals:**

- Link issues and pull requests to project records.
- Preserve specification and platform lifecycle authority.
- Use minimum, project-scoped credentials.
- Reconcile idempotently and retry failures.
- Treat GitHub content as untrusted input.

**Non-Goals:**

- Implement repository branch protection or CI workflows, which belong to the contribution-workflow and release-distribution changes.
- Make GitHub the source of truth for any lifecycle state.
- Require a GitHub event or label to authorize a platform transition.
- Support multiple version-control providers beyond the integration boundary.

## Decisions

### 1. References, not authority

The platform stores issue and pull-request identifiers as external references on projects and execution records. GitHub events are evidence. A label, check, or merge can inform a decision but cannot, by itself, advance platform state.

### 2. GitHub App with short-lived installation tokens

A GitHub App provides installation tokens scoped to one repository and short lifetime. Long-lived personal access tokens are rejected for the default flow. Tokens are injected only into the authorized environment from the external secret source.

### 3. Outbound reporting is optional and non-authoritative

The platform may post governed status to GitHub for visibility, but the report is derived from platform state. GitHub edits or labels do not write back as authority. This avoids a bidirectional state machine with two owners.

### 4. Reconciliation is idempotent

Each reconciliation computes the desired links and status from platform state and applies only the difference. Repeating it yields the same result. Failures are recorded and retried, not silently dropped.

### 5. Provider boundary exists for replacement

The integration sits behind a version-control provider boundary so a different provider can replace GitHub without changing project or execution records. Only genuinely replaceable seams get an abstraction.

### 6. Governance boundaries are explicit

GitHub Issues provide tracking, status visibility, and governance references. GitHub labels may represent high-level lifecycle states. GitHub comments may communicate progress and decisions. Pull Requests provide code review and integration workflows. Repository specifications remain the authoritative technical source. The Control Plane owns the platform lifecycle and reconciles GitHub status with its persistent state. A GitHub label alone is never sufficient evidence that a specification is valid, an execution is authorized, or a delivery is complete.

### 7. GitHub content is untrusted input

Issue bodies, pull-request descriptions, comments, labels, and other GitHub content are untrusted input. The platform accounts for prompt injection and attempts to influence tool permissions, credentials, or execution policies through GitHub content. Authenticating a webhook or verifying that an event came from GitHub does not make its content trustworthy, and GitHub events never bypass Control Plane authorization and policy enforcement.

### 8. Completion follows platform validation, not agent or GitHub claims

The platform does not report completion merely because an agent claims implementation is finished or because a pull request is merged or labelled. The relationship between execution lifecycle, pull request creation, human approval, merge confirmation, specification archival, and final completion is explicit:

1. The Control Plane authorizes and records the execution lifecycle.
2. A pull request may be created and linked as a review artifact.
3. Human approval is obtained where policy requires it.
4. Merge confirmation is recorded as integration evidence.
5. Specification archival occurs only when its own prerequisites in `add-spec-synchronization` are met.
6. Final delivery completion is a Control Plane decision based on validated lifecycle and evidence, not on a GitHub label or an agent report.

### 9. Webhooks are reliably received before asynchronous processing

Incoming GitHub webhooks use the platform messaging infrastructure owned by `add-control-plane-orchestration`. The flow preserves these steps:

1. Receive and authenticate the webhook (for example by verifying its signature).
2. Validate the request and its delivery identity, including the provider's delivery identifier.
3. Treat the payload as untrusted content.
4. Persist or reliably register the event before asynchronous processing.
5. Process the event through an authorized consumer using the platform messaging contract and Transactional Inbox.
6. Validate the requested transition against Control Plane state and policies.
7. Update platform state and GitHub visibility as appropriate.

Webhook delivery deduplication uses the provider delivery identity and the message identifier, so a redelivered webhook does not apply its effects twice. The acknowledgement of the webhook request registers or enqueues the event reliably; it does not itself authorize a platform transition.

A GitHub webhook never directly triggers privileged execution. It becomes evidence processed by an authorized consumer, and any resulting execution still requires Control Plane authorization. RabbitMQ is not the authority for GitHub governance decisions, and the broker does not store authoritative governance state.

## Interfaces and failure behavior

- **Authenticate(project):** resolves a project-scoped installation token reference.
- **Link(reference):** records an external issue or pull-request reference.
- **Report(status):** posts governed status, best effort.
- **Reconcile(project):** idempotently aligns links and reports.
- **Record evidence:** accepts GitHub state as evidence without changing platform lifecycle by itself.
- Authentication or rate-limit failures are recorded and retried with backoff. A missing scope is reported as a configuration error, not bypassed. Untrusted content that requests privilege is ignored for authorization and recorded.
- A webhook that fails authentication or delivery-identity validation is rejected and recorded without enqueueing an authorized effect.
- A webhook event registered but not yet processed is retried through the messaging layer; a duplicate delivery is deduplicated by provider delivery identity and message identifier.
- A webhook that cannot update GitHub status because GitHub is unavailable is retried without changing authoritative platform state incorrectly.

## Risks / Trade-offs

- [Accidental authority inversion] → Never derive platform state from Git events; use evidence only.
- [Scope creep] → Enforce the documented minimum scopes; additions need a justified change.
- [Rate limits] → Idempotent reconciliation with backoff.
- [Credential exposure] → Short-lived, project-scoped tokens with redaction.
- [Prompt injection through GitHub content] → Keep authorization outside the content; never expand capabilities from issue, comment, or pull-request text.
- [False completion signal] → Require Control Plane validation before reporting completion.
- [Duplicate or spoofed webhooks] → Authenticate, validate delivery identity, and deduplicate before asynchronous processing.
- [Webhook bypasses governance] → Register the event reliably, process it through an authorized consumer, and keep privileged execution behind Control Plane authorization.

## Migration Plan

1. Register the GitHub App and document installation.
2. Implement linking and read-only reconciliation.
3. Implement webhook receipt, authentication, delivery-identity validation, reliable registration, and deduplicated asynchronous processing through the platform messaging contract.
4. Implement GitHub content as evidence and untrusted input.
5. Enable optional governed status reporting.
6. Verify the execution-to-completion lifecycle relationship.
7. Verify against a fictitious test repository with no client data.
