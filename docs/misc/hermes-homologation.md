# Hermes Runtime Homologation

- Status: Recorded, unverified
- Scope: Control Plane–orchestration integration candidate
- Related: `openspec/changes/add-control-plane-orchestration/`, `src/specductor/integration/orchestration.py`

## Purpose

Records the protocol-homologation evidence required before the Control Plane
depends on a specific Hermes Agent capability. Documentation claims are not
treated as verified behavior.

## Pinned runtime

- Runtime: `hermes-agent`
- Pinned version: `unverified-candidate`

## Capability evidence

| Capability | Verified | Evidence |
| --- | --- | --- |
| Dispatch | No | Runtime dispatch has not been verified against a running runtime. |
| Protocol compatibility | No | No pinned Hermes runtime is available in this environment. |
| Authentication | No | Authentication behavior has not been verified against a running runtime. |
| Session behavior | No | Session creation and resumption have not been verified. |
| Cancellation | No | Cancellation behavior has not been verified. |
| Approvals | No | Approval exchange has not been verified. |
| Event delivery | No | Event delivery semantics have not been verified. |
| Recovery | No | Runtime recovery has not been verified. |

## Consequence

The adapter performs platform-owned translation only. No unverified Hermes
capability is assumed, enabled, or required by the domain model. A future change
may record verified capabilities and remove the corresponding exclusions.
