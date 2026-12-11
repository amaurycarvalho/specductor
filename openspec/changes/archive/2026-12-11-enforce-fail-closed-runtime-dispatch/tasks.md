# Tasks

## 1. Capability gate

- [x] 1.1 Define an adapter capability gate sourced from the homologation record and verify unverified capabilities are disabled.
- [x] 1.2 Define an explicit unsupported-runtime-capability error and verify it carries non-secret diagnostic context.

## 2. Adapter behavior

- [x] 2.1 Remove simulated accepted dispatch and fabricated runtime references; verify dispatch fails closed when unverified.
- [x] 2.2 Make cancellation, approval, event delivery, and recovery fail explicitly when the corresponding capability is unverified.
- [x] 2.3 Add a translation-only adapter path that does not claim runtime acceptance.

## 3. Test isolation and evidence

- [x] 3.1 Move the recording adapter double out of the production package and verify production imports cannot access it.
- [x] 3.2 Update adapter tests to verify fail-closed dispatch and unsupported capabilities; verify no test asserts fabricated acceptance.
- [x] 3.3 Verify the homologation record still marks unverified capabilities and that enabling one requires recorded evidence.
- [x] 3.4 Run strict OpenSpec validation for this change.
