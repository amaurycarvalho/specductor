# Design

## Context

The existing Hermes candidate adapter returns `DispatchResult(accepted=True)` and a fabricated `hermes://` reference for an unverified runtime. The homologation record marks every relevant capability unverified.

## Decisions

### 1. Capability gate before behavior

The adapter reads a capability set derived from the homologation record. Unverified capabilities are disabled. The pre-homologation implementation provides translation-only behavior or raises an explicit unsupported-capability error for dispatch and controls.

### 2. No fabricated acceptance

No adapter method returns accepted, completed, or a runtime reference without a real runtime response. The return contract distinguishes translation from runtime acceptance.

### 3. Explicit error model

Unsupported dispatch, cancellation, approval, event delivery, and recovery produce a dedicated unsupported-runtime-capability error with a non-secret diagnostic context.

### 4. Homologation enablement

A later homologation change records verified capabilities and enables them. Enabling a capability requires an evidence entry for the pinned version and digest.

### 5. Test double placement

The recording adapter double moves to a test-only module. Production integration code cannot import it.

## Migration Plan

1. Introduce the capability gate and unsupported error.
2. Remove simulated acceptance from the production adapter.
3. Move the recording double to tests.
4. Update adapter tests to expect fail-closed behavior.
5. Leave actual runtime enablement to the Hermes homologation change.
