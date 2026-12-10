# Actor Identity Contract

- Status: Active
- Scope: Identity and attribution of the initiator of a Control Plane operation
- Related: `openspec/specs/actor-identity/spec.md`, `openspec/changes/archive/2026-12-10-add-actor-identity-contract/`, `openspec/specs/platform-security-governance/spec.md`

## Purpose

This document explains the shared actor context used to identify and attribute the initiator of a Control Plane operation. Normative behavior lives in the `actor-identity` specification; this page explains the boundary between identification and authorization so the contract is not misread.

## Fields

The actor context is a value object with four fields:

| Field | Meaning |
| --- | --- |
| `actor_id` | Stable identifier of the initiator within its source |
| `actor_type` | One of `human`, `system`, or `service` |
| `actor_source` | The identity source or component that asserts the actor |
| `authorization_context` | Opaque, non-secret reference to the authorization decision context |

The context never carries credentials or secret values.

## Identification is not authorization

Actor identification answers "who initiated this operation"; it never answers "what is allowed". A valid actor context grants no capability, permission, or approval. The Control Plane evaluates authorization policy separately against current project policy after it has the actor context, and it may deny an operation even when the actor looks privileged or when the actor type is `system` or `service`.

No privilege or authorization decision is derived solely from `actor_type`, `actor_source`, or any other descriptive actor field.

## Not authentication

The contract validates structure and represents origin; it does not authenticate the actor. Deserializing an actor context is never proof of identity, trust, or authorization. Establishing `system` or `service` actors is the responsibility of trusted Control Plane boundaries, and this contract is not exposed as unauthenticated external input for asserting trusted actors.

## Asynchronous propagation

When an attributable operation is carried across an asynchronous platform message, the originating actor context travels in the message envelope. Consumers reuse that context for authorization and attribution instead of recomputing an origin from transport metadata. Missing, incomplete, or invalid actor context for an attributable operation is rejected or quarantined and recorded rather than recorded as an anonymous origin.
