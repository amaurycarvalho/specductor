# Spec Delta

## ADDED Requirements

### Requirement: Durable authorized cancellation

An authorized cancellation SHALL create a durable cancellation command and produce a recorded Control Plane outcome that does not depend on the runtime acknowledging the request.

#### Scenario: Cancellation requested

- **WHEN** an authorized actor cancels an active execution
- **THEN** the Control Plane records the request and enqueues a runtime cancellation command

#### Scenario: Runtime acknowledges cancellation

- **WHEN** the runtime reports cancellation or termination
- **THEN** the Control Plane records the observed outcome and preserves evidence

#### Scenario: Runtime does not cooperate

- **WHEN** the runtime does not terminate promptly
- **THEN** the Control Plane still records its own terminal or recoverable outcome without waiting indefinitely

### Requirement: Timeout enforcement

The Control Plane SHALL evaluate execution time limits and SHALL produce a recorded timeout outcome under Control Plane authority.

#### Scenario: Execution exceeds its limit

- **WHEN** an active execution exceeds its authorized time limit
- **THEN** the Control Plane records the timeout and initiates the defined termination or recoverable outcome

#### Scenario: Runtime timeout report

- **WHEN** a runtime reports a timeout
- **THEN** the Control Plane validates the report and records the governed outcome rather than trusting the runtime claim alone

### Requirement: Missing-response detection

Reconciliation SHALL detect executions that have not produced an expected runtime response or progress indication within their defined window.

#### Scenario: Missing response

- **WHEN** an execution has no expected response or progress within its window
- **THEN** reconciliation records the gap and drives retry, re-dispatch, or manual intervention

#### Scenario: Existing session is insufficient

- **WHEN** an execution has a persisted session but no expected runtime progress
- **THEN** reconciliation still identifies the missing response rather than treating the session as proof of progress

### Requirement: Uncertain outcome reconciliation

Reconciliation SHALL identify executions with uncertain outcomes after communication failure, runtime restart, or lost acknowledgement and SHALL derive the next action from persisted state.

#### Scenario: Uncertain external outcome

- **WHEN** a runtime call fails with an unknown result
- **THEN** the Control Plane does not assume no effect and reconciles using persisted operation identifiers and current state

#### Scenario: Recovery decision

- **WHEN** reconciliation finds an interrupted or uncertain execution
- **THEN** it exposes an authorized retry, cleanup, abandonment, or manual-intervention outcome

#### Scenario: Control Plane restart

- **WHEN** the Control Plane restarts during an active execution
- **THEN** it reconstructs execution and session state from PostgreSQL and resumes reconciliation without relying on a live runtime session
