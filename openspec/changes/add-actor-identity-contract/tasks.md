# Tasks

## 1. Actor context contract

- [ ] 1.1 Define the actor context value object with `actor_id`, `actor_type`, `actor_source`, and `authorization_context`; verify incomplete contexts are rejected.
- [ ] 1.2 Implement the `human`, `system`, and `service` actor types; verify an unknown type is rejected as invalid.
- [ ] 1.3 Document that actor identification is not authorization and that the Control Plane evaluates policy separately; verify the documentation states this boundary.

## 2. Attribution and propagation

- [ ] 2.1 Require an identifiable actor for attributable operations, including system-initiated work; verify a missing actor is rejected or quarantined and recorded.
- [ ] 2.2 Propagate the originating actor context across asynchronous operations through the platform messaging envelope; verify a consumer receives the originating actor.
- [ ] 2.3 Expose the actor context to `add-audit-trail` and lifecycle recording without adding a second identity store; verify consumers persist the same `actor_id`.

## 3. Validation

- [ ] 3.1 Add automated tests for actor types, missing/invalid context, identity-versus-authorization separation, and asynchronous propagation; verify the suite passes.
- [ ] 3.2 Run `openspec validate add-actor-identity-contract --strict` and verify the change validates.
