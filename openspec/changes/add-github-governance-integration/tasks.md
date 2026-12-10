# Tasks

## 1. Access and linking

- [ ] 1.1 Implement GitHub App authentication with project-scoped, short-lived installation tokens; verify no token value is stored in repository-managed configuration.
- [ ] 1.2 Implement issue and pull-request reference linking on project and execution records; verify a reference does not create a lifecycle transition.
- [ ] 1.3 Enforce the documented minimum scopes; verify an extra or missing scope is reported as a configuration error.

## 2. Governed status

- [ ] 2.1 Implement optional governed status reporting derived from platform state; verify a GitHub-side change does not alter platform state.
- [ ] 2.2 Reject treating labels, checks, or merge state as proof of governed status; verify this with a test case.

## 3. Reconciliation

- [ ] 3.1 Implement idempotent reconciliation with retry and backoff; verify repeated reconciliation does not duplicate records.
- [ ] 3.2 Redact credential values from logs and artifacts; verify a token never appears in output.

## 4. Validation

- [ ] 4.1 Test the integration against a fictitious repository with no client data; verify scope, linking, and reconciliation behaviors.
- [ ] 4.2 Run `openspec validate add-github-governance-integration --strict` and verify the change validates.
