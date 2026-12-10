# Tasks

## 1. Archived read-only enforcement

- [ ] 1.1 Reject slug or display-name changes for `archived` projects at the application and domain boundary; verify the project is left unchanged.
- [ ] 1.2 Reject profile selection changes for `archived` projects; verify selections are unchanged.
- [ ] 1.3 Reject new repository associations and standalone repository de-associations for `archived` projects; verify a guarded removal transition may still close associations as part of removal.
- [ ] 1.4 Verify the only lifecycle transitions permitted from `archived` are those allowed by the lifecycle model and that each keeps its existing guards.

## 2. Suspended semantics

- [ ] 2.1 Verify `suspended` blocks new executions while continuing to allow running executions to finish or be cancelled as already specified.
- [ ] 2.2 Verify authorized rename, profile selection changes, and repository association for a `suspended` project are not rejected solely because of the lifecycle state.

## 3. Lookup visibility and authorization boundary

- [ ] 3.1 Implement ordinary lookup by canonical identifier and slug that excludes `archived` and `removed` projects.
- [ ] 3.2 Implement a distinct privileged administrative and audit lookup operation, separate from ordinary lookup, that returns `archived` and `removed` records and their history.
- [ ] 3.3 Enforce a trusted Control Plane authorization decision from the `platform-security-governance` boundary before invoking any privileged repository operation; verify an arbitrary parameter, flag, or scope string does not grant privilege.
- [ ] 3.4 Verify a structurally valid but unverified or fabricated `ActorContext` does not grant privileged access and that project registration does not authenticate actors or evaluate policy.
- [ ] 3.5 Record authorized privileged access and denied privileged lookups through the `audit-trail` contract with the actor context and correlation identifiers.
- [ ] 3.6 Verify the required privileged-lookup authorization contract is documented as owned by `platform-security-governance` and that no reverse dependency on orchestration, provisioning, or messaging is introduced.

## 4. Validation

- [ ] 4.1 Add tests for prohibited archived mutations, allowed archived transitions, suspended versus archived semantics, ordinary lookup exclusion by identifier and slug, privileged lookup, trusted and untrusted authorization inputs, and privileged-access auditing.
- [ ] 4.2 Run `openspec validate enforce-project-lifecycle-boundaries --strict` and verify the change validates.
