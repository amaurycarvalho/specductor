# RabbitMQ Messaging Validation

- Status: Verified against the pinned real broker on a conventional Docker Engine daemon on 2026-12-11; Docker Rootless verification pending
- Scope: Local RabbitMQ transport for the Control Plane messaging contract
- Related: `openspec/changes/add-local-rabbitmq-messaging-infrastructure/`

## Purpose

Records the pinned broker, durable topology, retry/dead-letter behavior, test
commands, and evidence for the real RabbitMQ adapter. RabbitMQ is transport
only; PostgreSQL remains authoritative for business state, authorization,
approvals, and execution outcomes.

## Pinned broker

- Image: `rabbitmq:4.4.1-management`
- Digest: `sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7`
- Host exposure: `127.0.0.1:5672` and `127.0.0.1:15672`
- Storage: named volume `specductor-rabbitmq`
- Network: internal `specductor-messaging` network with explicit resource limits

## Topology

Exchanges:

- `specductor.commands` (durable topic)
- `specductor.events` (durable topic)
- `specductor.retry` (durable topic)
- `specductor.dlx` (durable topic)

Queues:

- `specductor.execution.commands`
- `specductor.execution.events`
- `specductor.audit.events`
- `specductor.execution.commands.retry`
- `specductor.execution.events.retry`
- `specductor.audit.events.retry`
- `specductor.dead-letter`

The single topology source is `RabbitMqTopology` in
`src/specductor/infrastructure/broker.py`. The real adapter declares it
idempotently.

## Delivery and retry

- Publications are durable and publisher-confirmed.
- Consumers use manual acknowledgement.
- Failed deliveries are republished to the retry exchange while attempts remain.
- Retry queues use a TTL before returning messages to the primary exchange.
- Exhausted or poison messages are negatively acknowledged and routed to
  `specductor.dead-letter`.
- Delivery is at-least-once; consumers remain idempotent. Exactly-once delivery
  is not claimed.

## Persistent-volume initialization

### Root cause

The image itself is correct. The pinned image has no `USER` override and uses
`docker-entrypoint.sh`, which recursively chowns `/var/lib/rabbitmq` to
`rabbitmq:rabbitmq` before dropping privileges with `gosu rabbitmq`.

The failure came from custom tooling that ran RabbitMQ CLI commands as the
container's root account:

- The Compose health check ran `rabbitmq-diagnostics -q ping` without a user
  override, so Docker executed it as the container root user.
- `make messaging-up` used `docker-compose exec` without `--user`, so the health
  wait ran as the container root user.
- `make rabbitmq-init` also used `docker-compose exec` without `--user`, so
  `rabbitmqctl` ran as the container root user.

On a fresh volume, these commands can race the server before
`/var/lib/rabbitmq/.erlang.cookie` exists. The Erlang CLI creates the cookie as
the invoking user. A container-root invocation therefore creates a cookie owned
by container UID 0 after the image entrypoint has already completed its chown.
The RabbitMQ server then starts as `rabbitmq` and cannot read that cookie,
producing `Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces`.

Host root is not required. Under Docker Rootless, container UID 0 maps to an
unprivileged subordinate UID on the host; the same in-container identity rule
still applies.

### Fix

All custom health and initialization commands now run as the image's
`rabbitmq` account:

- Compose health check: `gosu rabbitmq rabbitmq-diagnostics -q ping`
- Health wait: `docker-compose exec --user rabbitmq ... rabbitmq-diagnostics`
- Init: `docker-compose exec --user rabbitmq ... rabbitmqctl`

The server still starts through the unmodified official entrypoint as the
container root user, performs its documented chown, and drops to `rabbitmq`
with `gosu`. No volume contents are chowned or repaired by our tooling, and no
broad permissions are granted.

`make messaging-up` also removes only the existing RabbitMQ container before
recreating it. This avoids a Docker Compose v1.29 compatibility failure where
recreating a container against a newer Docker daemon raises
`KeyError: 'ContainerConfig'`. Named volumes, including
`specductor-rabbitmq`, are preserved.

The RabbitMQ service uses a dedicated bridge network with loopback-only
published ports. An earlier `internal: true` network was not recreated after
the driver change, so host access to the published ports remained suppressed.
The network key is now distinct to force a clean bridge network. Loopback
bindings still restrict the broker interfaces to the local host.

### Verification

Run the disposable-volume test once Docker is available:

```sh
make rabbitmq-volume-test
```

It creates a unique named volume and container, verifies fresh-volume startup,
checks `.erlang.cookie` is `999:999` with mode `400`, checks `rabbitmq` health
and PID 1 user, restarts the same container, and verifies the cookie identity
and persisted marker survive. It removes only its own disposable volume and
container.

Observed result:

```text
cookie owner/mode: 999:999 400
pid 1 uid: 999
cookie identity before restart: 8442159:999:999:400
cookie identity after restart: 8442159:999:999:400
RabbitMQ disposable volume test passed.
```

This demonstrates a fresh named volume, healthy startup, non-root runtime,
restrictive cookie ownership, and restart persistence with the same cookie
inode.

## Commands

```sh
cp .env.example .env
# Set non-default credentials in .env.
make messaging-up
make messaging-ps
make rabbitmq-test
make rabbitmq-volume-test
make messaging-down
```

`make rabbitmq-test` loads `.env`, sets `RABBITMQ_REQUIRE=1`, and fails clearly
when `TEST_RABBITMQ_URL` is absent. `make rabbitmq-test-skip` also loads `.env`
and allows the group to skip when no broker is available.

## Evidence

- Unit topology coverage: `tests/unit/test_broker_topology.py`
- Real-broker coverage: `tests/integration/test_rabbitmq_integration.py`
- Standard test suite does not require RabbitMQ.
- In-memory broker tests are not RabbitMQ evidence.

### Verified evidence

Environment: Linux `6.8.0-155-generic` x86_64, Python `3.12.3`, uv `0.13.14`,
Docker client `29.1.3`, Docker Compose `1.29.2`.

Observed results:

```text
specductor_rabbitmq_1 ... Up (healthy)
127.0.0.1:15672->15672/tcp
127.0.0.1:5672->5672/tcp
Ping succeeded
10 passed, 232 deselected
```

Broker restart verification:

```text
docker-compose restart rabbitmq
Restarting specductor_rabbitmq_1 ... done
docker-compose ps
... Up (healthy)
docker-compose exec -T --user rabbitmq rabbitmq rabbitmq-diagnostics -q ping
Ping succeeded
make rabbitmq-test
10 passed, 232 deselected
```

The commands are shown without privilege escalation because the project does not
require host root. They use whichever Docker daemon the current user can reach.
The historical evidence above was collected on a conventional Docker Engine
daemon; rootless runtime verification is still pending.

Existing-volume observation:

```text
/var/lib/rabbitmq/.erlang.cookie
999:0 400
```

The existing volume remains usable and the broker is healthy. The official
entrypoint repairs the cookie owner when needed but does not change the group;
fresh volumes produce `999:999 400`, as verified by
`make rabbitmq-volume-test`.

### Docker runtime compatibility

The broker service uses an unmodified official image, a named volume, loopback
host ports, and in-container identities. It does not require privileged
containers, Docker socket access, host UID/GID injection, or privileged ports.
The disposable-volume test checks identities inside the container, so its
assertions remain valid when container UID 999 maps to a subordinate host UID.

Docker Rootless must provide cgroup v2 with systemd user delegation for the
declared PID and resource limits. Rootless runtime verification of this service
has not been recorded yet; the prerequisites and validation steps are in
`docs/misc/local-container-services.md`.

### Remaining limitation

Pika `1.5.1` emits a deprecation warning for `BlockingConnection`; the adapter's
synchronous contract currently depends on it. This does not affect the verified
behavior but should be revisited before a future Pika 2 upgrade.

## Separation from Hermes homologation

RabbitMQ validation is transport evidence for the Control Plane messaging
contract. It is independent of Hermes runtime homologation in
`docs/misc/hermes-homologation.md`.

- RabbitMQ success does not prove Hermes communication, dispatch, sessions,
  events, cancellation, approvals, or recovery.
- Hermes success does not replace RabbitMQ topology, retry, dead-letter, or
  restart evidence.
- The real-broker and Hermes groups use separate markers, commands, credentials,
  and result records.
