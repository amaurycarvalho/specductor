# Proposal

## Why

The Hermes adapter currently returns a fabricated accepted dispatch and `hermes://` reference even though every runtime capability is recorded as unverified. That simulates successful execution of an unsupported operation and is **BLOCK-03**. The platform must fail closed until runtime capabilities are homologated.

## What Changes

- Make the pre-homologation adapter translation-only or explicitly fail closed for unsupported dispatch, cancellation, approval, event, and recovery capabilities.
- Remove fabricated runtime acceptance and references.
- Add a runtime capability gate tied to recorded homologation evidence.
- Define explicit unsupported-capability errors and safe behavior.
- Move the recording adapter double out of the production package.
- Preserve the existing homologation record and evidence requirements.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-lifecycle`: Adds fail-closed runtime capability gating and explicit unsupported-runtime behavior for the orchestration adapter.

## Impact

Affected code: Hermes adapter and integration tests. Depends on `add-control-plane-orchestration` baseline and the existing `docs/misc/hermes-homologation.md` record. Does not require an actual Hermes runtime. Blocks archiving `add-control-plane-orchestration`: yes.
