# platform-security-governance Specification

## Purpose

Defines mandatory trust boundaries, authorization, workload containment, audit, and recovery behavior for SpecDuctor executions.

## Requirements

### Requirement: Least-privilege execution authorization

The platform SHALL authorize control-plane actions, project executions, agent capabilities, runner access, GitHub tokens, and credential use according to least privilege and project scope.

#### Scenario: Authorizing an execution

- **WHEN** an actor or service requests a project execution
- **THEN** the platform permits only the project-scoped capabilities and credentials authorized for that execution

### Requirement: Contained execution environments

The platform SHALL execute project workloads as non-root, without privileged containers, unrestricted Linux capabilities, or unrestricted Docker socket access. It SHALL enforce an explicit filesystem-mount policy, network-egress policy, resource limits, and execution-time limits.

#### Scenario: Provisioning a workload

- **WHEN** the platform provisions an execution environment
- **THEN** the environment receives only policy-approved mounts, capabilities, network access, resources, and runtime duration

### Requirement: Credential separation and exposure awareness

The platform SHALL separate platform credentials from project execution credentials and SHALL inject a credential only into the authorized execution environment that requires it. The platform SHALL treat an injected credential as accessible to the agent and code in that environment and SHALL constrain its scope accordingly.

#### Scenario: Supplying a repository credential

- **WHEN** an execution requires an authorized repository credential
- **THEN** the platform injects the project-scoped credential only into that environment, records a non-secret reference, and does not expose the value in logs or artifacts

### Requirement: Untrusted execution input

The platform SHALL treat repository content, generated artifacts, external instructions, and agent-provided output as untrusted input until evaluated under the project's authorization and policy controls.

#### Scenario: Processing repository instructions

- **WHEN** an execution reads instructions from a project repository
- **THEN** the platform does not expand the execution's authorized capabilities solely because those instructions request it

### Requirement: Project boundary protection

The platform SHALL prevent an execution from accessing another project's workspace, credential reference, network resource, log, artifact, or audit record unless an explicit policy-authorized relationship permits that access.

#### Scenario: Cross-project access attempt

- **WHEN** an execution attempts to access a resource owned by a different project
- **THEN** the platform denies the access and records the relevant security evidence

### Requirement: Human approval gates and auditability

The platform SHALL record authorization decisions, lifecycle transitions, approval-gate outcomes, execution identity, and relevant evidence references in project-scoped audit records.

#### Scenario: Requiring human approval

- **WHEN** a project policy requires approval before a governed transition
- **THEN** the platform blocks the transition until an authorized human decision is recorded in the audit trail

### Requirement: Interrupted execution recovery

The platform SHALL preserve sufficient project-scoped execution state, logs, and artifact references to identify interrupted executions and support authorized recovery, cleanup, or retry decisions.

#### Scenario: Execution interruption

- **WHEN** an execution stops before its terminal lifecycle state
- **THEN** the platform records the interruption and exposes a recoverable state for authorized review

### Requirement: Privileged project lookup requires trusted authorization

The platform SHALL authorize privileged administrative and audit lookup of project records through the Control Plane authentication and authorization boundary, and SHALL treat privileged lookup as an operation distinct from ordinary lookup.

#### Scenario: Trusted authorization decision

- **WHEN** an administrative or audit caller requests privileged project lookup
- **THEN** the Control Plane authorization boundary produces a decision that identifies the authenticated actor and the privileged scope and operation

#### Scenario: Distinct privileged operation

- **WHEN** a privileged lookup is performed
- **THEN** it is invoked through a distinct application operation rather than an ordinary lookup with an added flag or parameter

### Requirement: Privilege cannot be self-asserted

The authorization decision for privileged lookup SHALL originate from a trusted authentication and authorization mechanism, and SHALL NOT be derived from a caller-supplied parameter, flag, scope string, or an unverified or fabricated `ActorContext`.

#### Scenario: Arbitrary parameter or scope string

- **WHEN** a caller supplies a parameter, flag, or scope string to request privileged access
- **THEN** the platform does not treat it as authorization

#### Scenario: Fabricated actor context

- **WHEN** a caller supplies an `ActorContext` that is not backed by a trusted authorization decision
- **THEN** the platform does not treat the actor context as authentication or authorization and denies privileged access

### Requirement: Privileged access and denial are audited

The platform SHALL record authorized privileged project lookups and denied privileged lookup attempts through the `audit-trail` contract, with the actor context and correlation identifiers, without redefining the audit record contract.

#### Scenario: Authorized privileged access audited

- **WHEN** a privileged project lookup is authorized and performed
- **THEN** the access is recorded through the audit-trail contract

#### Scenario: Denied privileged access audited

- **WHEN** a privileged project lookup is denied
- **THEN** the denial is recorded through the audit-trail contract

### Requirement: Project registration consumes, not evaluates, authorization

Project registration SHALL consume the trusted authorization decision and SHALL NOT authenticate actors or evaluate authorization policy, and this security-governance capability SHALL remain the normative owner of the privileged lookup authorization contract.

#### Scenario: Consuming the decision

- **WHEN** project registration performs a privileged lookup
- **THEN** it enforces the Control Plane authorization decision rather than implementing authentication or policy evaluation itself

### Requirement: Trusted execution authorization decision

The Control Plane security-governance boundary SHALL produce a trusted authorization decision for an execution operation that identifies the authenticated actor, project scope, operation, authorized capabilities, and decision outcome.

#### Scenario: Authorized execution operation

- **WHEN** an actor requests an execution operation covered by policy
- **THEN** the security-governance boundary produces a decision covering that actor, project, operation, and capability set

#### Scenario: Denied execution operation

- **WHEN** an actor lacks permission, project scope, or an authorized capability
- **THEN** the security-governance boundary denies the operation and the denial is auditable

### Requirement: Trusted execution authorization policy source

The Control Plane SHALL evaluate execution authorization against authoritative project-scoped actor permissions and capability policy data owned under the `platform-security-governance` contract, and SHALL NOT derive them from the request being authorized.

#### Scenario: Project-scoped permission

- **WHEN** an actor requests an execution operation for a project
- **THEN** the decision is based on the actor's persisted permission for that project and operation

#### Scenario: Policy data unavailable

- **WHEN** authoritative authorization policy data cannot be read
- **THEN** the decision fails closed

### Requirement: Policy administration and bootstrap are authorized

Authorization policy administration and bootstrap SHALL require an explicitly authorized administrative operation and SHALL NOT be possible through an ordinary execution or messaging caller.

#### Scenario: Ordinary caller updates policy

- **WHEN** an execution or messaging caller attempts to create or change trusted policy
- **THEN** the platform rejects the operation and records the denial

#### Scenario: Authorized bootstrap

- **WHEN** an authorized administrative bootstrap installs project-scoped permissions and capability policy
- **THEN** the policy becomes available to the trusted authorization boundary

### Requirement: Identity and decision separation

Human or agent actor identity, authenticated internal service identity, authorization decisions, and runtime-reported identity or event metadata SHALL remain distinct, and no one SHALL be treated as proof of another.

#### Scenario: Actor context is not authentication

- **WHEN** a structurally valid `ActorContext` is presented without a trusted identity or authorization decision
- **THEN** the platform does not treat it as authenticated identity or project authorization

#### Scenario: Service identity is not an actor decision

- **WHEN** a trusted internal service publishes a message
- **THEN** its service identity authorizes the transport operation but does not grant project actor permissions

#### Scenario: Runtime report is untrusted

- **WHEN** the Control Plane receives a runtime-reported identity or event through an authenticated service connection
- **THEN** it validates correlation, authorization context, execution binding, and permitted state transition before acting

### Requirement: Execution authorization decisions cannot be self-asserted

Execution authorization SHALL NOT be derived from a caller-supplied capability set, policy claim, scope string, flag, or an unverified `ActorContext`.

#### Scenario: Caller supplies policy capabilities

- **WHEN** a caller includes policy or capability claims in a request
- **THEN** the Control Plane does not treat them as the authorization source

#### Scenario: Structurally valid actor context

- **WHEN** a request carries a structurally valid `ActorContext` without a trusted decision
- **THEN** the Control Plane does not treat the actor context as proof of authorization

### Requirement: Messaging authorization is fail-closed

The platform SHALL require a trusted producer decision before publishing a message and a trusted consumer decision before processing one, and SHALL deny publication or consumption when no decision is available.

#### Scenario: Missing messaging policy

- **WHEN** a messaging operation has no configured trusted authorization policy
- **THEN** the operation fails closed rather than allowing the publish or consume

#### Scenario: Message cannot grant authority

- **WHEN** a message asserts an actor, capability, approval, or scope not established by a trusted decision
- **THEN** the Control Plane does not treat the message as granting authority and records the denied attempt
