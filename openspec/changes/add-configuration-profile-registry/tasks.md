# Tasks

## 1. Profile definitions

- [ ] 1.1 Define profile identity, type, version, definition, compatibility, and availability status; verify an unknown type is rejected.
- [ ] 1.2 Implement the initial profile categories (specification framework, agent/orchestrator runtime, execution environment, authorization policy) with a category schema per type; verify an invalid definition is rejected with its invalid fields.
- [ ] 1.3 Enforce immutability and explicit versioning of published definitions; verify editing a published version is rejected and a change requires a new version.
- [ ] 1.4 Reject secret values and restrict profiles to typed, schema-validated content; verify untrusted or secret-bearing definitions are rejected.

## 2. Selection and resolution

- [ ] 2.1 Define the pinned `ConfigurationProfileSelection { profile_type, profile_id, version }` value object shared by consumers; verify a selection without an explicit version is rejected.
- [ ] 2.2 Implement resolution to a known, valid, published version with declared compatibility; verify missing, unknown, invalid, and incompatible references fail closed.
- [ ] 2.3 Expose the selection reference to `add-project-registration` and `add-control-plane-orchestration` without duplicating the registry; verify both resolve against the same definitions.

## 3. Deprecation and preservation

- [ ] 3.1 Implement availability and deprecation metadata; verify a deprecated pinned version still resolves while new selections may be blocked.
- [ ] 3.2 Verify publishing a new version or deprecating one does not change the meaning of existing pinned selections or historical executions.
- [ ] 3.3 Ship published initial versions for the four required categories before registration is enabled; verify a new project can resolve each required category.

## 4. Validation

- [ ] 4.1 Add automated tests for identity/type validation, immutability, pinned selection, fail-closed resolution, compatibility, deprecation, and provider neutrality; verify the suite passes.
- [ ] 4.2 Run `openspec validate add-configuration-profile-registry --strict` and verify the change validates.
