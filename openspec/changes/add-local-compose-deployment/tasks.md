# Tasks

## 1. Deployment assets

- [ ] 1.1 Author the Docker Compose profile with control-plane, orchestrator, restricted provisioner, ephemeral execution containers, PostgreSQL, named volumes, and documented networks; verify a clean start from the bundle without cloning source.
- [ ] 1.2 Verify the orchestrator has no Docker daemon or `/var/run/docker.sock` access and that provisioning runs only through the provisioner.
- [ ] 1.3 Verify PostgreSQL is the only persistence backend and that ordered migrations run from an empty database.
- [ ] 1.4 Author the deployment-bundle configuration template and compatibility metadata (platform version, bundle version, schema versions, configuration schema version); verify the metadata matches the release record.
- [ ] 1.5 Implement external configuration and secret-reference loading; verify no secret value or environment-specific path is required in image or bundle.
- [ ] 1.6 Add RabbitMQ as a separate service using a pinned image reference and digest recorded in compatibility metadata, dedicated broker data volume, health check, ordered startup, and restart policy; verify durable queues survive a broker restart and the platform image does not embed the broker.
- [ ] 1.7 Connect RabbitMQ to the internal network for service-to-service communication, publish AMQP and management host access only on loopback, and externalize scoped least-privilege credentials per component; verify no RabbitMQ interface is exposed on a non-loopback or public host address.
- [ ] 1.8 Record the required RabbitMQ version in compatibility metadata and verify it matches the release record and does not create a second image digest.

## 2. Operations

- [ ] 2.1 Implement health signals for platform and dependencies; verify a dependency outage surfaces a degraded state without secret values.
- [ ] 2.2 Implement observability for execution status and failures; verify logs and metrics expose references, not secret values.
- [ ] 2.3 Implement declared service dependencies, ordered startup, health-gated readiness, and graceful shutdown; verify execution containers remain ephemeral.
- [ ] 2.4 Document and test backup, restore, upgrade, and rollback following `docs/misc/versioning-policy.md`; verify authoritative state is recovered.
- [ ] 2.5 Verify the platform degrades gracefully when the broker is unavailable: authoritative state and Outbox records persist, consumers reconnect, and pending Outbox records publish after the broker returns.
- [ ] 2.6 Expose broker availability, queue depth, dead-letter volume, and consumer connectivity without secrets, and document broker data backup, restore, and recreation consistent with authoritative PostgreSQL state.

## 3. Validation

- [ ] 3.1 Validate the same release in two configurations without rebuilding the image; verify each uses its own external configuration.
- [ ] 3.2 Verify the component contracts, including the broker dependency and messaging contract, remain stable for a future VPS or cloud profile without introducing Kubernetes.
- [ ] 3.3 Verify RabbitMQ clustering, quorum queues, federation, and multi-region messaging are not required for the MVP.
- [ ] 3.4 Run `openspec validate add-local-compose-deployment --strict` and verify the change validates.
