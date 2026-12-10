# Design

## Context

See `proposal.md` - Why. The foundation's `platform-security-governance` requires authorization decisions and audit records but does not define who initiates an operation. `add-project-registration`, `add-control-plane-orchestration`, and `add-audit-trail` all need a shared, transport-neutral actor context. This design refines, and does not replace, the Foundation's security principles.

## Goals / Non-Goals

**Goals:**

- Provide one shared actor context consumed by registration, orchestration, and audit.
- Make every attributable operation traceable to a stable actor identity.
- Keep the contract transport- and storage-neutral.

**Non-Goals:**

- Authentication providers, sessions, passwords, tokens, or multi-factor flows.
- Role management, user directories, or organizational identity governance.
- Authorization policy evaluation; that remains with the Control Plane.

## Decisions

### 1. A four-field actor context is the contract

The contract is a value object with four fields:

| Field | Purpose |
| --- | --- |
| `actor_id` | Stable identifier of the initiator within its source |
| `actor_type` | One of `human`, `system`, `service` |
| `actor_source` | The identity source or component that asserts the actor |
| `authorization_context` | Opaque, non-secret reference to the authorization decision context |

The context is a reference-bearing value object, not an authentication artifact. It never carries credentials.

### 2. Identification and authorization stay separate

Actor context answers "who initiated this" and never "what is allowed". The Control Plane evaluates authorization against current project policy after it has the actor context. This prevents an actor field from becoming an implicit capability grant.

### 3. Propagation is explicit across asynchronous boundaries

When an operation crosses the platform messaging contract, the originating actor context travels with it as part of the operation envelope. Consumers reuse that context for authorization and attribution rather than recomputing an origin from transport metadata.

### 4. System and service operations need named actors

Automatic and service-initiated work still has an origin. A scheduled reconciliation, for example, records a specific `system` actor; an internal service records a `service` actor. Anonymous origins are not permitted for attributable operations.

### 5. Accountability failures are explicit

An attributable operation with missing, incomplete, or invalid actor context is rejected or quarantined and recorded. The platform does not silently substitute an anonymous actor.

### 6. Storage remains with the consuming capabilities

This capability owns the contract, not persistence. `add-audit-trail` persists actor context on audit records and `add-project-registration` records it on lifecycle transitions. Keeping storage with consumers avoids a second identity store.

### 7. The contract authenticates nothing

The contract validates structure and represents origin; it does not authenticate. Deserialization reconstructs a value object and is never proof of identity, trust, or authorization. Authentication and origin verification belong to a trusted boundary outside this capability and are not implemented here.

### 8. Trusted establishment and no unauthenticated external input

Establishing a `system` or `service` actor is the responsibility of trusted Control Plane code paths. This capability exposes no unauthenticated external endpoint or message contract that lets arbitrary callers assert a trusted actor. The domain contract can represent an actor of any type, but trust is established by the boundary that supplies it, not by the type field.

### 9. Descriptive fields grant no privilege

No privilege, capability, or authorization decision is derived solely from `actor_type`, `actor_source`, or other descriptive fields. The Control Plane evaluates authorization separately and may deny an operation even when the actor looks privileged.

## Risks / Trade-offs

- [Actor context mistaken for authentication] -> State explicitly in the spec and design that it is not authentication or authorization, and require the Control Plane to evaluate policy separately.
- [Spoofed actor source] -> Do not treat `actor_source` or `actor_type` as verified; require trusted Control Plane boundaries to establish system and service actors and never expose this contract as unauthenticated external input (Decisions 7-9).
- [Over-engineering identity] -> Keep the contract to four fields and exclude IAM concerns from scope.
