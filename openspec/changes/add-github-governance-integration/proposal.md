# Proposal

## Why

SpecDuctor needs a first GitHub integration so issues and pull requests link to platform work, but the foundation forbids letting Git state substitute for specification or platform lifecycle state. Without an explicit integration, labels, comments, pull requests, or webhook events could be mistaken for governed status, completion, or authorization, and the integration could request excessive permissions or trust untrusted content.

## What Changes

- Introduce the `github-integration` capability.
- Link Git issues and pull requests to specification and execution records as external references.
- Define GitHub governance boundaries: issues and comments as tracking and communication, labels as high-level indicators, pull requests as review and integration artifacts, and repository specifications as authoritative.
- Keep specification and platform lifecycle authoritative over Git state and treat GitHub content as untrusted input.
- Ensure GitHub events cannot bypass Control Plane authorization and policy enforcement.
- Receive, authenticate, validate, deduplicate, and reliably register GitHub webhooks before processing them asynchronously through the platform messaging contract.
- Require Control Plane validation for completion rather than a label, merge, or agent claim alone.
- Request only the minimum scopes documented in `docs/misc/github-integration-permissions.md`.
- Report governed status back to GitHub without making GitHub authoritative.

## Capabilities

### New Capabilities

- `github-integration`: Links GitHub issues and pull requests to project records, receives webhooks reliably through the messaging infrastructure, treats GitHub content as untrusted evidence, and reports governed status while preserving specification and platform authority.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the initial GitHub integration. It depends on `add-project-registration` and `add-control-plane-orchestration`, consumes the platform messaging contract for webhook processing, references `add-spec-synchronization` for archival and delivery completion, and uses the permission and evidence policy in `docs/misc/github-integration-permissions.md`. It attributes webhook and governance actions through `add-actor-identity-contract`, records them through `add-audit-trail`, and resolves the pinned VCS integration profile through `add-configuration-profile-registry`.
