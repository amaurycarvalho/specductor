# Tasks

## 1. Access and linking

- [ ] 1.1 Implement GitHub App authentication with project-scoped, short-lived installation tokens; verify no token value is stored in repository-managed configuration.
- [ ] 1.2 Implement issue and pull-request reference linking on project and execution records; verify a reference does not create a lifecycle transition.
- [ ] 1.3 Enforce the documented minimum scopes; verify an extra or missing scope is reported as a configuration error.

## 2. Governance and untrusted input

- [ ] 2.1 Implement GitHub Issues, labels, comments, and pull requests as evidence and references without granting them authority over specifications or platform lifecycle.
- [ ] 2.2 Verify GitHub events and content cannot bypass Control Plane authorization or policy, including after an authenticated webhook delivery.
- [ ] 2.3 Verify untrusted issue, pull-request, and comment content cannot expand capabilities, credentials, or execution policy through prompt injection.

## 3. Governed status and completion

- [ ] 3.1 Implement optional governed status reporting derived from platform state; verify a GitHub-side change does not alter platform state.
- [ ] 3.2 Reject treating labels, checks, merge state, or an agent completion claim as proof of governed completion; verify completion requires Control Plane validation.
- [ ] 3.3 Verify execution lifecycle, pull-request creation, human approval, merge confirmation, specification archival, and final completion remain distinct linked states.

## 4. Reconciliation

- [ ] 4.1 Implement idempotent reconciliation with retry and backoff; verify repeated reconciliation does not duplicate records.
- [ ] 4.2 Redact credential values from logs and artifacts; verify a token never appears in output.

## 5. Webhook ingestion

- [ ] 5.1 Implement webhook receipt and authentication with delivery-identity validation, and reliably register the event before asynchronous processing; verify an unauthenticated or invalid webhook is rejected and recorded.
- [ ] 5.2 Process registered webhook events through an authorized consumer using the platform messaging contract and Transactional Inbox; verify each requested transition is validated against Control Plane state and policy.
- [ ] 5.3 Deduplicate webhook deliveries by provider delivery identity and message identifier; verify a redelivered webhook does not repeat its effect.
- [ ] 5.4 Verify a GitHub webhook cannot directly trigger privileged execution and that the broker is not treated as the authority for GitHub governance decisions.

## 6. Validation

- [ ] 6.1 Test the integration against a fictitious repository with no client data; verify scope, linking, webhook ingestion, deduplication, untrusted-content, and reconciliation behaviors.
- [ ] 6.2 Run `openspec validate add-github-governance-integration --strict` and verify the change validates.
