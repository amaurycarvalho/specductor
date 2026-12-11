from __future__ import annotations

import httpx
from sqlalchemy.orm import Session, sessionmaker
from tests.orchestration_support import (
    COMMAND_CONSUMER,
    PUBLISHER,
    actor,
    build_harness,
    messaging_policy,
    register_project,
    request_execution,
)

from specductor.application.execution import CancelExecutionCommand
from specductor.application.messaging import InboxProcessor, OutboxPublisher
from specductor.application.orchestration import (
    ConsumerUnitOfWork,
    ExecutionCommandConsumer,
    ExecutionTerminationConsumer,
)
from specductor.domain.execution import ExecutionState
from specductor.infrastructure.broker import InMemoryBroker
from specductor.integration.orchestration import (
    CANCELLATION_CAPABILITY,
    DISPATCH_CAPABILITY,
    PINNED_HERMES_VERSION,
    HermesApiAdapter,
    HomologationCapability,
    HomologationEvidence,
)


def evidence() -> HomologationEvidence:
    return HomologationEvidence(
        runtime="hermes-agent",
        version=PINNED_HERMES_VERSION,
        capabilities=(
            HomologationCapability(
                DISPATCH_CAPABILITY, True, "exercised by messaging boundary test"
            ),
            HomologationCapability(
                CANCELLATION_CAPABILITY, True, "exercised by messaging boundary test"
            ),
        ),
    )


def hermes_adapter(paths: list[str]) -> HermesApiAdapter:
    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/v1/runs":
            return httpx.Response(202, json={"run_id": "run_homologation_1"})
        if request.url.path == "/v1/runs/run_homologation_1/stop":
            return httpx.Response(200, json={"run_id": "run_homologation_1", "status": "stopping"})
        raise AssertionError(f"unexpected path: {request.url.path}")

    return HermesApiAdapter(
        "http://hermes.test",
        "test-api-key",
        homologation=evidence(),
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="http://hermes.test",
        ),
    )


def publish_pending(harness, broker: InMemoryBroker) -> None:
    report = OutboxPublisher(
        harness.outbox,
        broker,
        security=messaging_policy(),
        publisher=PUBLISHER,
    ).publish_pending()
    assert report.published


def consume_commands(
    harness,
    broker: InMemoryBroker,
    consumer,
    *,
    max_attempts: int = 5,
) -> None:
    InboxProcessor(
        harness.inbox,
        broker,
        max_attempts=max_attempts,
        security=messaging_policy(),
        consumer=COMMAND_CONSUMER,
    ).consume(
        "specductor.execution.commands",
        "execution-commands",
        consumer.handle,
    )


def test_hermes_runtime_reference_persists_and_survives_restart(
    session: Session,
    engine,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    paths: list[str] = []

    publish_pending(harness, broker)
    consume_commands(
        harness,
        broker,
        ExecutionCommandConsumer(
            ConsumerUnitOfWork(harness.executions, harness.audit),
            harness.authorizer,
            hermes_adapter(paths),
        ),
    )

    sessions = harness.executions.sessions_for_execution(execution.id)
    assert sessions[0].runtime_reference == "run_homologation_1"
    assert paths == ["/v1/runs"]

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as restarted:
        restarted_harness = build_harness(restarted)
        restarted_harness.service.cancel(
            CancelExecutionCommand(
                actor=actor(),
                execution_id=execution.id,
                reason="operator after restart",
            )
        )
        publish_pending(restarted_harness, broker)
        consume_commands(
            restarted_harness,
            broker,
            ExecutionTerminationConsumer(
                ConsumerUnitOfWork(restarted_harness.executions, restarted_harness.audit),
                restarted_harness.authorizer,
                hermes_adapter(paths),
            ),
        )

        assert paths == ["/v1/runs", "/v1/runs/run_homologation_1/stop"]
        current = restarted_harness.executions.get_execution(execution.id)
        assert current is not None
        assert current.state is ExecutionState.CANCELLED
        assert current.cancellation_observed_at is not None


def test_control_plane_remains_operational_when_hermes_is_unavailable(
    session: Session,
) -> None:
    harness = build_harness(session)
    project = register_project(harness)
    execution = request_execution(harness, project)
    broker = InMemoryBroker()
    publish_pending(harness, broker)
    unavailable = HermesApiAdapter(
        "http://127.0.0.1:9",
        "test-api-key",
        homologation=evidence(),
        timeout_seconds=0.2,
    )
    try:
        consume_commands(
            harness,
            broker,
            ExecutionCommandConsumer(
                ConsumerUnitOfWork(harness.executions, harness.audit),
                harness.authorizer,
                unavailable,
            ),
            max_attempts=1,
        )
    finally:
        unavailable.close()

    current = harness.executions.get_execution(execution.id)
    assert current is not None
    assert current.state is ExecutionState.AUTHORIZED
    sessions = harness.executions.sessions_for_execution(execution.id)
    assert sessions[0].runtime_reference is None
    assert broker.dead_letter_count() == 1
