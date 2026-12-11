# Tasks

## 1. Consumer boundaries

- [x] 1.1 Define a command-consumer contract that accepts a platform command envelope, revalidates authorization, and invokes the orchestration adapter; verify it rejects malformed or unauthorized commands.
- [x] 1.2 Define an event-consumer contract that records the Inbox identity and applies the execution transition in one unit of work; verify the handler cannot commit independently.
- [x] 1.3 Add a single-transaction handler/unit-of-work API and verify acknowledgement occurs only after commit.

## 2. Outbound path

- [x] 2.1 Implement the execution command consumer using the existing Outbox/messaging abstraction; verify a dispatched execution invokes the adapter and persists the returned runtime reference.
- [x] 2.2 Handle dispatch rejection, adapter failure, and duplicate command delivery without recording false acceptance.
- [x] 2.3 Add an integration test proving an execution command reaches the adapter through the broker abstraction and survives a new service instance.

## 3. Inbound path

- [x] 3.1 Implement the runtime event consumer through the Inbox and existing event reporting path; verify the execution state and audit update commit atomically.
- [x] 3.2 Reject events for unknown executions, mismatched attempts, or missing runtime references without applying a transition.
- [x] 3.3 Verify duplicate delivery and delayed delivery do not repeat business effects or apply incorrect transitions.
- [x] 3.4 Refactor the event-reporting path so it can participate in the consumer transaction instead of committing independently.

## 4. Evidence and scope

- [x] 4.1 Add end-to-end dispatch/event tests using the real RabbitMQ infrastructure when available; otherwise verify the tests are explicitly skipped and no real-broker claim is recorded.
- [x] 4.2 Document the application/transport/runtime responsibility split and the RabbitMQ deferral in the change and project documentation.
- [x] 4.3 Verify the prior `add-control-plane-orchestration` design/task contradiction is recorded and the RabbitMQ infrastructure work is reclassified.
- [x] 4.4 Run strict OpenSpec validation for this change.
