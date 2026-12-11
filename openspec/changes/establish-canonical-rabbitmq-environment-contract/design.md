# Design

## Context

`local-messaging-environment` owns RabbitMQ topology, durability, adapter behavior, broker evidence, and the requirement for loopback-only host exposure. It does not own a concrete environment contract containing the image reference, image digest, host ports, bind address, network identity, volume identity, cookie identity, healthcheck identity, or integration-test connection settings.

Those values exist in several places: Compose, validation documentation, scripts, environment examples, tests, an untracked static test, and an archived design. The values mostly agree, but no file is declared authoritative. `docs/misc/rabbitmq-validation.md` also contains a stale network description. The downstream deployment and runtime-policy changes therefore cannot reliably derive the required RabbitMQ configuration without searching implementation and evidence files.

This change establishes the missing normative contract, the single authoritative concrete configuration source, the shared loading and validation model, and the downstream integration gate. It is planning-only; implementation files are not modified here.

## Goals / Non-Goals

**Goals:**

- Make `local-messaging-environment` the normative owner of the RabbitMQ environment contract.
- Establish one version-controlled, non-secret authoritative source for concrete RabbitMQ environment values.
- Establish one shared parser, validator, and consumer-loading model.
- Define operation-specific secret presence and a strict Compose wrapper argument and path policy.
- Enforce configuration precedence and prevent silent overrides of infrastructure invariants.
- Define image/digest integrity and image-update governance.
- Define internal network connectivity, loopback-only host exposure, and canonical network/volume identity.
- Define persistence, a separate confirmed destructive reset, fresh and existing cookie object/content behavior, process identity, PID 1 identity, entrypoint, healthcheck, and operational command semantics.
- Define integration-test URL construction, component encoding, missing-secret behavior, mismatch detection, and redaction.
- Reconcile all known consumers and the stale network description.
- Document the manual downstream integration gate without inventing OpenSpec dependency metadata.

**Non-Goals:**

- Modify Compose, scripts, tests, documentation, environment files, or implementation.
- Pull images, inspect registries, or verify the digest against an external source.
- Redefine RabbitMQ topology, messaging reliability, or adapter behavior.
- Define a generic configuration framework or a custom daemon.
- Absorb unrelated platform security or deployment policy.
- Modify the current uncommitted implementation or its evidence.

## Current evidence inventory

This table records current values as evidence. It does not make them normative or establish a source of truth.

| Configuration item | Current value(s) | Occurrences and type | Tracking | Current authority |
| --- | --- | --- | --- | --- |
| Image version | `rabbitmq:4.4.1-management` | `docker-compose.yml` (implementation); `docs/misc/rabbitmq-validation.md` (evidence); `scripts/verify-rabbitmq-volume.sh` (test helper); untracked `tests/unit/test_docker_runtime_compatibility.py` (test); archived design (historical) | Compose/docs/script/archive tracked; static test untracked | None explicitly declared |
| Image digest | `sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7` | Same as image version; Compose combines image and digest, documentation separates them | Same as image version | None explicitly declared |
| AMQP host/container ports | Host `5672`; container `5672` | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md`; `docs/misc/local-container-services.md`; `.env.example` test URL; untracked static test | Tracked except static test | None explicitly declared |
| Management host/container ports | Host `15672`; container `15672` | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md`; `docs/misc/local-container-services.md`; untracked static test | Tracked except static test | None explicitly declared |
| Host binding address | `127.0.0.1` | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md`; `docs/misc/local-container-services.md` | Tracked | Canonical specification requires loopback, not a concrete format |
| Compose project identity | Currently derived from repository directory name `specductor` | Compose project naming; no explicit contract | Implicit | Not declared |
| Internal network identity | `specductor-messaging-bridge` in Compose; `specductor-messaging` in validation summary | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md`; `tests/unit/test_hermes_environment.py` validates separation | Tracked | **Inconsistent**; validation summary is stale |
| Network behavior | Compose bridge network with internal service connectivity and loopback host publication | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md` later sections | Tracked | Canonical specification requires isolation and loopback host exposure |
| Volume identity and mount | `specductor-rabbitmq:/var/lib/rabbitmq` | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md`; disposable script uses test-scoped volume names | Tracked | None explicitly declared for the name; persistence behavior is canonical |
| Persistence behavior | Durable broker data survives container restart | `docs/misc/rabbitmq-validation.md`; `local-messaging-environment` canonical spec | Tracked | Canonical requirement exists |
| Erlang cookie ownership and permissions | Fresh volume `999:999`, mode `400`; existing observation `999:0 400`; PID 1 UID `999` | `docs/misc/rabbitmq-validation.md`; `scripts/verify-rabbitmq-volume.sh` | Tracked | **Not fully defined in canonical specification** |
| Process identity | RabbitMQ server/PID 1 UID `999`; container root only during official entrypoint bootstrap | `docs/misc/rabbitmq-validation.md`; `scripts/verify-rabbitmq-volume.sh`; Compose healthcheck; Makefile | Tracked | **Not fully defined in canonical specification** |
| Official entrypoint and initialization | Unmodified `docker-entrypoint.sh`; chown then `gosu rabbitmq`; custom init script executed with `--user rabbitmq` | `docs/misc/rabbitmq-validation.md`; `docker/rabbitmq/init-users.sh`; Makefile | Tracked | **Not fully defined in canonical specification** |
| Healthcheck command and identity | `gosu rabbitmq rabbitmq-diagnostics -q ping`; health wait executes with `--user rabbitmq` | `docker-compose.yml`; `docs/misc/rabbitmq-validation.md`; `scripts/verify-rabbitmq-volume.sh`; Makefile | Tracked | Canonical specification requires a supported healthcheck but not this command or identity |
| Operational command identity | `rabbitmqctl` and diagnostics run as `rabbitmq` | Makefile `messaging-up`/`rabbitmq-init`; `docs/misc/rabbitmq-validation.md`; `docker/rabbitmq/init-users.sh` | Tracked | **Not explicitly defined in canonical specification** |
| Integration-test connection | `TEST_RABBITMQ_URL` with application user and `127.0.0.1:5672`; tests read the variable | `.env.example`; `docs/misc/local-container-services.md`; `docs/misc/orchestration-messaging.md`; `tests/integration/test_rabbitmq_integration.py`; `tests/integration/test_messaging_backed_orchestration_rabbitmq.py` | Tests/docs tracked; `.env` untracked | No configuration source; tests consume an external variable |

Observed conflicts: the validation summary says `specductor-messaging`, while Compose defines `specductor-messaging-bridge`. The image, digest, and ports currently agree across sources. The untracked static compatibility test is not canonical. `docker/rabbitmq/init-users.sh` is a consumer of vhost, application username, and password. `tests/unit/test_hermes_environment.py` is a validation artifact for network separation.

## Decisions

### 1. `local-messaging-environment` owns the normative contract

The canonical capability owns the RabbitMQ environment requirements. `deployment-and-operations` and downstream deployment changes may consume those requirements but must not redefine them. RabbitMQ topology, reliability, and broker evidence remain under the existing messaging contract and are not duplicated here.

### 2. One shared loader and one supported Compose entry point

The design selects a shared Python loader/validator and a thin Compose wrapper. It does not rely on shell `source`, Compose dotenv parsing, or independent Python parsing.

Future implementation artifacts:

- `docker/rabbitmq/contract.env` — authoritative non-secret concrete configuration.
- `src/specductor/infrastructure/rabbitmq_contract.py` — shared parser, validator, and URL builder.
- `scripts/rabbitmq_compose.py` — supported Compose wrapper.

The Makefile invokes the wrapper for canonical Compose operations. The wrapper is not a generic Compose passthrough and exposes no arbitrary command passthrough. It accepts a typed argument allowlist and performs these steps in order:

1. Resolve the repository root and canonical paths as defined in decision 15.
2. Parse and validate `contract.env` with the shared restricted grammar and schema.
3. Parse `.env`, when present, with the same grammar; validate managed secret keys, reject contract and unlisted `RABBITMQ_*` keys, and retain unrelated application keys.
4. Inspect the inherited process environment. If any contract-managed key or managed RabbitMQ secret key is present, fail before constructing a child environment or invoking Compose. A conflicting inherited managed key is never silently removed.
5. Validate wrapper arguments against the operation-specific allowlist.
6. Validate operation-specific secret presence as defined in decision 3.
7. Construct the controlled child environment using only: the documented Docker/process allowlist, unrelated application keys from `.env`, contract values, authorized managed secrets, `COMPOSE_PROJECT_NAME` from the contract, and the sentinel.
8. Set `RABBITMQ_CONTRACT_LOADED=1` only after all preceding validation succeeds.
9. Invoke Compose with the canonical file, repository-root child working directory, and an empty environment file so Compose does not parse `.env` independently.

Wrapper argument policy:

| Wrapper operation | Accepted options | Positional arguments |
| --- | --- | --- |
| `up` | `-d`/`--detach`, `--wait`, `--profile hermes` | Service names from the canonical allowlist |
| `down` | None | None |
| `stop`, `ps` | `--profile hermes` | Service names from the canonical allowlist |
| `start`, `restart`, `pull`, `build` | None | Service names from the canonical allowlist |
| `logs` | `-f`/`--follow`, `--tail <non-negative integer>` or `--tail=<non-negative integer>`, `--profile hermes` | Service names from the canonical allowlist |
| `rm` | `-f`/`--force`, `-s`/`--stop`, combined forms of those short flags, `--profile hermes` | Service names from the canonical allowlist |
| `rabbitmq-init` | None; wrapper-native fixed operation | None |
| `rabbitmq-health` | None; wrapper-native fixed operation | None |
| `reset-volumes` | None; wrapper-native interactive destructive operation | None |

The canonical service allowlist is exactly `postgres`, `rabbitmq`, and `hermes`. A drift test must compare that list with the canonical Compose service keys and fail until both are changed and reviewed together. No other service name or positional token is accepted. The wrapper does not expose generic `exec` or `run` operations and does not accept an arbitrary command or arbitrary positional argument. If a future fixed operation is needed, it must be added explicitly to the wrapper and reviewed; it cannot be expressed as arbitrary Compose arguments.

`config` is not an accepted wrapper operation. Resolved Compose configuration can contain interpolated secrets, so it may be inspected only by an internal drift check that redacts secret values before reporting. The wrapper must not expose a general config-printing command.

`--profile` is accepted only as `--profile hermes`, because the existing Hermes homologation profile requires it. A static drift test must prove that profile activation does not change the Compose project or configuration sources and that the canonical RabbitMQ service has no profile activation, no profile-specific override, no alternate network attachment, and no environment, port, volume, healthcheck, or dependency value that changes under profile activation. If Hermes is removed or no profile is needed, the profile option must be removed rather than retained generically.

`-f` is context-specific: it means follow for `logs` and force for `rm`; it is never accepted as a Compose file option. The wrapper rejects `-f`/`--file`, `--env-file`, `-p`/`--project-name`, `--project-directory`, `--compatibility`, `--ansi`, `--log-level`, `--scale`, `--no-deps`, `--force-recreate`, `--build`, `--volumes`, and every other option not listed for the operation. Combined short options are accepted only when every letter is allowlisted for that operation.

Ordinary `down` and `rm` must not delete named volumes. `down -v`, `down --volumes`, and any equivalent volume-deletion option are rejected on every non-reset operation. Volume destruction is reachable only through the separate `reset-volumes` operation defined in decision 16; validation and automated verification must never call it.

Compose control policy:

- All inherited `COMPOSE_*` variables are removed from the child environment. This includes `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, `COMPOSE_PROFILES`, `COMPOSE_PATH_SEPARATOR`, `COMPOSE_ENV_FILES`, `COMPOSE_CONVERT_WINDOWS_PATHS`, `COMPOSE_IGNORE_ORPHANS`, `COMPOSE_REMOVE_ORPHANS`, and any future or unknown `COMPOSE_*` variable. Their removal is not treated as a managed RabbitMQ override.
- A conflicting inherited `COMPOSE_PROJECT_NAME` is removed and replaced by the contract-derived value. It must be tested explicitly so no inherited value can select another project.
- Wrapper-controlled: `COMPOSE_PROJECT_NAME` from `RABBITMQ_COMPOSE_PROJECT`.
- Wrapper-controlled: `RABBITMQ_CONTRACT_LOADED` is never inherited or trusted; it is removed from the inherited set and set to `1` only in the child environment after validation.
- Intentionally preserved Docker runtime-selection and authentication variables: `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH`, and `XDG_RUNTIME_DIR`. These select or authenticate the Docker daemon; they do not supply canonical RabbitMQ values.
- Intentionally preserved process-execution variables: `HOME`, `PATH`, and `TMPDIR`. `TMPDIR` determines where the wrapper creates the temporary empty env file; the file name is generated and the file is removed after Compose exits.
- Not preserved: inherited arbitrary application variables, `COMPOSE_*` variables, `DOCKER_DEFAULT_PLATFORM` or other image/config selection variables, and Python interpreter variables such as `PYTHONPATH`. The wrapper resolves its own import path from the repository root; the child Compose process does not need the wrapper interpreter's environment.
- If Compose v1.29.2 is found to require another documented execution variable, it may be added only with a specific justification, a test proving it cannot override canonical configuration, and review. No variable is added speculatively.
- Inherited unrelated application values are not passed through; unrelated application values come only from `.env`.

Direct Compose invocation is unsupported. The Compose file requires the sentinel so ordinary direct invocation fails unless the sentinel is manually supplied. The sentinel is an accidental-misuse guard only; it does not prove validation or prevent a deliberate local operator bypass.

This is preferable to a generated secret env file because it avoids Compose env-file parsing and quoting differences while keeping secrets in process memory. It is preferable to shell sourcing because it prevents command substitution and keeps one parser.

### 3. Contract schema and parsing

`docker/rabbitmq/contract.env` is a restricted UTF-8, LF-only key-value file.

- Blank lines are allowed.
- Comments are whole lines beginning with `#` at column 0. Inline comments are not supported.
- Entries use `KEY=value` with no whitespace around `=`.
- Keys match `[A-Z][A-Z0-9_]*`.
- Values may be unquoted or double-quoted.
- Unquoted values may contain printable ASCII except whitespace, `#`, `"`, `\`, `$`, backtick, `;`, `&`, `|`, `<`, `>`, `(`, `)`, `{`, `}`, `[`, `]`.
- Double-quoted values support `\\`, `\"`, `\n`, `\r`, and `\t`; no other escapes, variable expansion, or command substitution.
- Duplicate keys, unknown keys, missing required keys, empty values, and malformed values fail closed.
- There are no optional keys or defaults in the contract file.

Required contract keys:

- `RABBITMQ_IMAGE`
- `RABBITMQ_AMQP_HOST_PORT`
- `RABBITMQ_AMQP_CONTAINER_PORT`
- `RABBITMQ_MANAGEMENT_HOST_PORT`
- `RABBITMQ_MANAGEMENT_CONTAINER_PORT`
- `RABBITMQ_BIND_ADDRESS`
- `RABBITMQ_NETWORK_KEY`
- `RABBITMQ_NETWORK_DRIVER`
- `RABBITMQ_NETWORK_INTERNAL`
- `RABBITMQ_VOLUME_KEY`
- `RABBITMQ_VOLUME_MOUNT`
- `RABBITMQ_COMPOSE_PROJECT`
- `RABBITMQ_VHOST`
- `RABBITMQ_APP_USER`

Validation rules:

- `RABBITMQ_IMAGE` must match `^rabbitmq:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}@sha256:[0-9a-f]{64}$`. The tag `latest`, tag-only references, missing digests, registries, and spaces fail.
- Host ports must be decimal integers in `1024..65535`; container ports in `1..65535`. The two host ports must differ, the two container ports must differ, and host and container ports may differ.
- `RABBITMQ_BIND_ADDRESS` must be exactly `127.0.0.1` initially. IPv6 or broader loopback support requires an explicit contract change.
- `RABBITMQ_NETWORK_DRIVER` must be `bridge`; `RABBITMQ_NETWORK_INTERNAL` must be `false` initially.
- Project, network, and volume identifiers must match `[a-z0-9][a-z0-9_-]{0,62}`.
- `RABBITMQ_VHOST` must match `[A-Za-z0-9._%~/-]{1,255}`. The accepted characters are ASCII letters, digits, `.`, `_`, `%`, `~`, `/`, and `-`; the maximum is 255 characters. A literal `%` is valid input and is never decoded. A literal `%2F` is three literal characters and is not treated as an escape or as `/`. Whitespace, control characters, `?`, `#`, `@`, `:`, `+`, and all other characters are invalid. `RABBITMQ_APP_USER` must match `[A-Za-z0-9._-]{1,64}`.
- Mount path must be exactly `/var/lib/rabbitmq`.
- Leading or trailing whitespace outside quotes is invalid. Unquoted values contain no whitespace. Quoted values preserve spaces; decoded control characters are rejected for every managed key. Empty decoded values are invalid.
- Secret-like detection is exact key matching, not heuristic string inspection. Any contract key is forbidden in secret configuration; any other `RABBITMQ_*` key not listed below is rejected.

Parser semantics are identical for `contract.env` and `.env`:

- The file is UTF-8 and LF-only. CRLF, malformed UTF-8, physical multiline values, unterminated quotes, trailing characters after a closing quote, unsupported escapes, and duplicate keys fail closed.
- Values are decoded exactly once. The parser does not trim, normalize Unicode, expand variables, evaluate commands, or otherwise alter the decoded value.
- Only `\\`, `\"`, `\n`, `\r`, and `\t` escapes are supported inside double quotes.
- Physical Unicode control characters are rejected everywhere except the LF line separators that terminate entries. Decoded control characters are rejected for every contract key and every managed RabbitMQ secret key; a managed key therefore cannot contain a multiline value even through `\n` or `\r`. Unrelated application keys may contain only the decoded `\n`, `\r`, and `\t` produced by those supported escapes; NUL and all other control characters remain invalid.
- Unknown keys fail for the contract. In `.env`, unrelated non-`RABBITMQ_*` keys are allowed; contract keys and unlisted `RABBITMQ_*` keys fail.

Secret configuration remains in the untracked `.env`. It uses the same restricted grammar and parser as the contract. The loader manages only these RabbitMQ secret/local-admin keys:

- `RABBITMQ_DEFAULT_USER`
- `RABBITMQ_DEFAULT_PASS`
- `RABBITMQ_APP_PASSWORD`

All managed secret values are UTF-8, non-empty, and free of decoded control characters. They are not normalized. A managed secret key that is present with an empty value is invalid whenever `.env` is loaded for the operation; `external-test` does not load `.env` and therefore does not inspect local present-empty values. The administrator username is local administrative identity, not an infrastructure invariant, so it remains in secret configuration alongside its password.

Secret presence is operation-specific. The exact operation identifiers and required-key sets are:

| Operation | Required managed secret keys | Optional managed secret keys | Consumer and rationale |
| --- | --- | --- | --- |
| `broker-up` | `RABBITMQ_DEFAULT_USER`, `RABBITMQ_DEFAULT_PASS`, `RABBITMQ_APP_PASSWORD` | None | Compose interpolation and the RabbitMQ service environment. The official image entrypoint consumes the default user/password on fresh-volume initialization; the mounted init script consumes the application password from the container environment. All three are required so startup cannot produce a broker without the canonical local administrative and application identities. |
| `broker-init` | `RABBITMQ_APP_PASSWORD` | `RABBITMQ_DEFAULT_USER`, `RABBITMQ_DEFAULT_PASS` | The fixed wrapper-native operation executes the mounted init script as the container-local `rabbitmq` user. The script consumes `RABBITMQ_APP_PASSWORD`; container-local `rabbitmqctl` does not require the local administrative password. The default credentials are already part of the existing container environment from `broker-up`, so they are not required again here. |
| `local-test` | `RABBITMQ_APP_PASSWORD` | `RABBITMQ_DEFAULT_USER`, `RABBITMQ_DEFAULT_PASS` | The shared loader constructs the AMQP URL from the contract application username and the application password. The local administrative credentials are not used for local application authentication. |
| `external-test` | None | None | The external test uses its explicit external broker URL and does not load the local contract or `.env`; local secrets are not required or consulted. |
| `lifecycle` | None | All managed secret keys | Compose lifecycle commands use the contract for project and service identity but do not start or initialize RabbitMQ. Required secrets are not demanded; any present managed value in a loaded `.env` must still be valid. |
| `reset-volumes` | None | All managed secret keys | The destructive reset uses the contract and a loaded `.env` when present, but no managed secret is required. Any present managed value must still be valid. |

Loading and consumer trace:

| Operation | Files loaded | Missing required key | Present-empty optional key | Component consuming secrets |
| --- | --- | --- | --- | --- |
| `broker-up` | Contract and `.env` | Fail before Compose | Fail | Compose/RabbitMQ entrypoint/init script |
| `broker-init` | Contract and `.env` | Fail before Compose exec | Fail | Mounted init script |
| `local-test` | Contract and `.env` | Fail before URL construction | Fail | Shared loader and AMQP client |
| `external-test` | Explicit external URL only | Not applicable | Not inspected | External test fixture |
| `lifecycle` | Contract and `.env` when present | Not applicable | Fail | Compose lifecycle only |
| `reset-volumes` | Contract and `.env` when present | Not applicable | Fail | Fixed Compose reset implementation |

Wrapper commands map to secret-presence operations as follows: `up`, `start`, or `restart` that includes RabbitMQ uses `broker-up`; `up`, `start`, or `restart` that does not include RabbitMQ uses `lifecycle`; the wrapper-native `rabbitmq-init` uses `broker-init`; the wrapper-native `rabbitmq-health`, `ps`, `logs`, `down`, `stop`, `rm`, `pull`, and `build` use `lifecycle`; `reset-volumes` uses the lifecycle secret policy but remains a distinct destructive operation; canonical local integration tests use `local-test`; explicit external tests use `external-test`. No other mapping is allowed. Canonical Compose must not make `lifecycle`, `broker-init`, or `reset-volumes` fail merely because optional managed secrets are absent.

Missing, present-empty, and present-valid are distinct:

- Missing: absent from `.env`; accepted only when the operation does not require the key.
- Present-empty: fails when `.env` is loaded for the operation; `external-test` does not load it.
- Present-valid: accepted when the value is non-empty, UTF-8, control-free, and the key is allowed in secret configuration.

Normal Compose startup cannot bypass validation: any accepted `up`, `start`, or `restart` that can affect RabbitMQ maps to `broker-up` and is validated before Compose is invoked. No accepted operation can start RabbitMQ without passing through the wrapper's operation-specific validation. No managed secret is silently defaulted, generated, or copied from ambient environment.

### 4. Precedence and override prevention

The enforceable precedence model is:

| Source | Allowed values | Override behavior |
| --- | --- | --- |
| `contract.env` | All infrastructure invariants | Sole authority; never overridden |
| `.env` | RabbitMQ secrets, local administrator username, and unrelated application keys | Contract keys rejected; managed keys cannot override infrastructure |
| Ambient process environment | Not a supported value source; only the documented Docker/process allowlist is inherited | Presence of contract keys or managed RabbitMQ secret keys fails closed before Compose starts; all other inherited values are not passed |
| Compose interpolation and CLI overrides | None for managed keys | Wrapper rejects override arguments and supplies a controlled environment |
| Direct Compose invocation | Unsupported | Requires wrapper-set sentinel; direct invocation is not validated |
| Explicit command-line parameters | Only the documented wrapper operations, options, and services | No infrastructure override or arbitrary command parameters are exposed |

The wrapper parses the entire `.env` with the same restricted grammar as the contract, validates managed keys, retains unrelated application keys for the controlled child environment, and validates the inherited environment before constructing that child environment. Contract keys and managed RabbitMQ secret keys inherited from the parent environment cause an immediate fail-closed error; they are not removed and ignored. Inherited `COMPOSE_*` control variables are removed from the child environment and never select a file, project, profile, or environment file. Contract-derived managed values and the sentinel are then populated only from their authorized sources.

The wrapper passes an empty environment file to Compose to suppress automatic `.env` interpolation parsing. All interpolation values are supplied through the controlled process environment. Compose therefore does not become a second parser of `.env`. Compose v1 implementation tests must verify this behavior; Compose v2 is pending.

The sentinel is an accidental-misuse guard, not a security boundary, authorization token, or proof that validation occurred. A local operator who controls the process environment can manually supply the sentinel and deliberately bypass the supported wrapper. That limitation is documented and not claimed as prevented.

Tests must attempt to override every contract-sensitive value through `.env`, ambient environment, and supported wrapper arguments and must fail closed. Tests must also distinguish direct invocation without the sentinel, direct invocation with a manually supplied sentinel, wrapper invocation with valid data, wrapper invocation with invalid data, conflicting inherited values, and alternate Compose files or project parameters.

### 5. Image identity governance

The contract stores exactly one full image reference, including tag and `sha256` digest. It does not store independent mutable tag and digest fields.

The current repository evidence is:

`rabbitmq:4.4.1-management@sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7`

This is treated as an existing repository value, not as externally verified registry evidence. No image pull or registry verification is claimed.

Changing the image tag or digest requires an explicit contract change, review of the new image identity, reconciliation of cookie/process assumptions, updated validation evidence, and approval before implementation or deployment. Image updates cannot be made through `.env` or ambient environment.

### 6. Consumer loading

| Consumer | Loading mechanism | Override prevention | Verification |
| --- | --- | --- | --- |
| Docker Compose v1.29.2 | Wrapper parses `.env` and contract, sets validated environment, selects the repository-relative canonical Compose file, passes an empty `--env-file`, and invokes `docker-compose` from the repository root | Wrapper enforces the typed argument allowlist and rejects managed-key overrides and alternate file/project/env arguments | Implementation test must verify empty-env-file behavior, precedence, allowlisted argument handling, path resolution, rejection, and project/volume/network resolution |
| Docker Compose v2 | Same wrapper invokes `docker compose` with the same controlled environment, canonical paths, and empty env file | Same | Intended design; exact verification required before compatibility is claimed |
| Makefile | Canonical Compose targets invoke the wrapper; generic developer shell/exec/config targets are not canonical | Makefile does not source or override managed keys, and no generic wrapper command or config passthrough is exposed | Static and integration tests inspect target behavior |
| Shell scripts | Call the shared loader CLI with `--get KEY`; no file sourcing | Loader validates; scripts cannot parse independently | Unit tests cover loader and each consumer |
| Python integration tests | Import the shared loader module and derive the URL | Tests do not parse files independently; external mode is explicit | Tests cover derivation, encoding, missing secrets, and redaction |
| Documentation | Reference the contract and wrapper | Documentation does not own values | Link/consistency checks |
| `docker/rabbitmq/init-users.sh` | Consumes Compose-provided environment inside the container | Cannot override host-side contract | Runtime verification uses `--user rabbitmq` |
| `tests/unit/test_hermes_environment.py` | Validation artifact for network separation | Not an authority | Updated to verify the canonical network identity |

Compose v1 `--env-file` help exists. The wrapper uses it with an empty temporary file so Compose does not parse `.env` independently; all interpolation values arrive through the controlled process environment. This avoids multi-file precedence and quoting ambiguity while keeping one parser. Compose v1 behavior must be verified by implementation tests; Compose v2 remains pending until verified.

### 7. Network isolation and volume identity

The selected network model is a dedicated private Compose bridge network with `internal: false`, normal container egress, and loopback-only host publication of AMQP and management. It is not a Docker `internal: true` network. RabbitMQ attaches only to this network unless an explicit contract change adds another attachment. Static validation checks the driver and internal property; runtime validation checks network attachments.

Current Compose evidence shows that the `hermes` profile activates only the `hermes` service, that RabbitMQ is not profile-gated, that RabbitMQ and Hermes have separate bridge networks, and that RabbitMQ has no dependency on Hermes. This is repository evidence, not runtime proof. The implementation must re-run static drift verification after Compose is changed to consume wrapper-provided values and must prove that profile activation leaves the Compose project and configuration sources unchanged and leaves RabbitMQ environment, ports, volumes, healthcheck, dependencies, and network attachments unchanged. No profile-safety claim is made until that evidence exists.

The canonical identity is:

- Compose project: `specductor`.
- Logical network key: `specductor-messaging-bridge`.
- Network driver: `bridge`.
- Network internal property: `false`.
- Actual network name: project-scoped by Compose.
- Logical volume key: `specductor-rabbitmq`.
- Actual volume name: project-scoped by Compose.
- Volume mount: `/var/lib/rabbitmq`.

The stale `specductor-messaging` documentation reference is not canonical and must be corrected during implementation. Changing the project, network key, driver, internal property, or volume key is an explicit contract change because it changes connectivity or persistence identity.

Initial concrete contract values:

| Contract key | Observed evidence | Selected initial value | Status |
| --- | --- | --- | --- |
| `RABBITMQ_IMAGE` | Compose and validation docs | `rabbitmq:4.4.1-management@sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7` | Selected; digest not externally verified |
| `RABBITMQ_AMQP_HOST_PORT` | Compose, docs, guides, tests | `5672` | Selected |
| `RABBITMQ_AMQP_CONTAINER_PORT` | Compose | `5672` | Selected |
| `RABBITMQ_MANAGEMENT_HOST_PORT` | Compose, docs, guides, tests | `15672` | Selected |
| `RABBITMQ_MANAGEMENT_CONTAINER_PORT` | Compose | `15672` | Selected |
| `RABBITMQ_BIND_ADDRESS` | Compose, docs, guides | `127.0.0.1` | Selected |
| `RABBITMQ_COMPOSE_PROJECT` | Existing container names such as `specductor_rabbitmq_1`; repository directory | `specductor` | Selected; implementation must verify actual project-scoped names |
| `RABBITMQ_NETWORK_KEY` | Compose | `specductor-messaging-bridge` | Selected |
| `RABBITMQ_NETWORK_DRIVER` | Compose | `bridge` | Selected |
| `RABBITMQ_NETWORK_INTERNAL` | Compose has no `internal: true`; prior internal network suppressed host access | `false` | Selected; implementation must verify attachment/egress behavior |
| `RABBITMQ_VOLUME_KEY` | Compose and docs | `specductor-rabbitmq` | Selected |
| `RABBITMQ_VOLUME_MOUNT` | Compose and docs | `/var/lib/rabbitmq` | Selected |
| `RABBITMQ_VHOST` | `.env.example`, docs | `specductor` | Selected initial value; implementation must verify against broker initialization |
| `RABBITMQ_APP_USER` | `.env.example`, docs | `specductor-messaging` | Selected initial value; implementation must verify against broker initialization |

The local administrator username is not a contract key; it remains in secret configuration with the passwords.

### 8. Persistence and existing persistent state

The named volume is authoritative for broker state. Existing data must be preserved. Validation must not delete or recreate an existing volume.

Fresh volume: the official image entrypoint creates/initializes the volume and cookie. Existing volume: the platform may rely only on the official entrypoint's documented ownership initialization. It must not run arbitrary `chmod`, `chown`, or post-start repair. If post-start validation detects inconsistent persistent state, the service fails closed, stops without deleting data, and requires explicit operator intervention.

Inconsistent state includes incorrect cookie owner or mode, missing cookie after startup, unreadable or empty cookie, a cookie the broker cannot use, or inability to read the volume as the RabbitMQ identity. The contract must define accepted and rejected states and the operator escalation path.

### 9. Cookie, process identity, and PID 1

Fresh volume behavior:

- Official entrypoint starts as the image-defined container root identity and prepares volume ownership.
- RabbitMQ server and post-initialization PID 1 run as `rabbitmq` UID 999.
- The Erlang cookie is owned by `999:999` with mode `0400`.
- Healthcheck, initialization, and administrative CLI commands run as `rabbitmq`.

Existing volume accepted states:

- Regular, non-symlink file with link count 1.
- Owner UID 999 and mode `0400`, with group 999 (canonical) or group 0 (legacy accepted state for existing volumes only; group has no permission under mode `0400`).
- Readable by the RabbitMQ identity with non-empty content.

Rejected states:

- Symbolic link, directory, device, socket, or any other non-regular object.
- Link count other than 1.
- Owner UID other than 999.
- Mode other than `0400`.
- Missing cookie after startup.
- Unreadable or empty cookie.
- A cookie that the selected RabbitMQ/Erlang runtime cannot use.
- Any other state that prevents the RabbitMQ identity from using the cookie.

Cookie validation has three distinct layers:

1. **Filesystem-object validation:** regular non-symlink file, link count 1, owner/group/mode policy, readability, and non-empty size.
2. **Opaque-content handling:** the cookie is an opaque secret. The platform does not impose a character set, character length, line structure, or Unicode normalization rule beyond non-empty bytes; it does not decode, rewrite, or log the content.
3. **Semantic validation:** the Erlang cookie format accepted by the selected RabbitMQ/Erlang runtime is authoritative. The platform determines semantic usability only by observing RabbitMQ/Erlang startup, health, or an authenticated operational command that must consume the cookie. If the runtime rejects or cannot use the cookie, the service fails closed.

The platform cannot independently prove semantic cookie validity without relying on RabbitMQ/Erlang or reading the secret. It must not invent an incompatible content grammar. Tests may use a broker-generated cookie as the positive fixture and empty, unreadable, or broker-rejected states as negative fixtures; they must never print, log, store in assertions, or otherwise expose cookie content.

Error reporting must distinguish filesystem-object rejection from RabbitMQ/Erlang semantic rejection. Object failures are detected before runtime use and reported as object, ownership, mode, link-count, readability, or empty-content failures. A non-empty file that passes object validation is not declared semantically valid; runtime or authenticated operational failure is reported as a broker/runtime cookie-use failure. Both classes fail closed, preserve the volume and cookie, and contain no cookie content.

The platform must not assume that the official entrypoint repairs every existing state. It must not use root CLI execution, arbitrary ownership changes, volume deletion, or forced-user workarounds. Ambiguous or rejected state fails closed and requires explicit operator intervention.

### 10. Healthcheck and operational command semantics

The canonical healthcheck is `gosu rabbitmq rabbitmq-diagnostics -q ping` inside the container. The health wait and initialization commands execute with `--user rabbitmq`. Administrative `rabbitmqctl` and diagnostics commands execute as `rabbitmq`.

The wrapper-native `rabbitmq-health` operation executes the canonical Compose exec form of `rabbitmq-diagnostics -q ping` with `--user rabbitmq`, without terminal allocation and without user-supplied command arguments. The wrapper-native `rabbitmq-init` operation executes the mounted `/etc/specductor/init-users.sh` with `--user rabbitmq` and without user-supplied command arguments. No generic exec/run operation is exposed.

The contract distinguishes:

1. Initial entrypoint identity: image-defined container root.
2. Ownership-preparation identity: entrypoint root.
3. Final server identity: `rabbitmq` UID 999.
4. PID 1 after initialization: `rabbitmq` UID 999.
5. Healthcheck identity: `rabbitmq`.
6. Administrative CLI identity: `rabbitmq`.

RabbitMQ CLI commands must not create or modify the Erlang cookie under an unintended root identity.

### 11. Integration-test URL construction

The local integration-test URL is derived by the shared loader:

`amqp://<encoded-user>:<encoded-password>@<bind-address>:<amqp-host-port>/<encoded-vhost>`

Encoding algorithm:

- Encode each component independently as UTF-8, then percent-encode using RFC 3986 unreserved characters `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, and `~` left unescaped. All other bytes are `%XX` uppercase hex.
- Username, password, and vhost are encoded separately; the full URL is never encoded as one string.
- `/` in the vhost is encoded as `%2F`. A literal `%` is encoded as `%25`. Already percent-encoded input is treated as literal text and is not decoded first; the valid vhost input `%2F` therefore encodes as `%252F`, not as `/`.
- Invalid UTF-8 input, malformed contract values, and missing or empty passwords fail closed.
- The resulting URL is passed only to the AMQP client and is not logged, printed, stored, or included in assertion messages.

Tests must parse the constructed URL with a standard URI parser and verify the decoded username, password, host, port, and vhost components without printing secret values.

Local tests use the derived URL. `TEST_RABBITMQ_URL` is not a canonical local source. An explicit external broker URL may be used only in an explicit external-test mode, is labeled external evidence, and cannot validate the canonical local contract. A local-mode test that finds an external URL set must fail rather than silently choose it.

### 12. Duplicate reconciliation and complete consumer inventory

| Location | Current role | Future disposition |
| --- | --- | --- |
| `docker-compose.yml` | Implementation values | Consume wrapper-provided environment; no managed literals or defaults |
| `docs/misc/rabbitmq-validation.md` | Evidence and explanation | Reference the contract; remove duplicate concrete values; correct stale network description |
| `scripts/verify-rabbitmq-volume.sh` | Disposable-volume verification | Use loader `--get` for image; keep test-scoped volume/container names |
| `docs/misc/local-container-services.md` | Human setup guide | Reference contract and wrapper; remove duplicate concrete configuration |
| `.env.example` | Secrets and environment examples | Retain RabbitMQ secrets and local admin identity; remove managed infrastructure values |
| `Makefile` | Operational entry points | Invoke wrapper; no independent managed values |
| Integration tests | Real-broker verification | Derive URL through shared loader |
| `docker/rabbitmq/init-users.sh` | Container-side initialization consumer | Consume Compose-provided vhost/app user/password; no host-side parsing |
| `docs/misc/orchestration-messaging.md` | Documentation reference to test URL | Reference derived local test access; do not duplicate values |
| `tests/unit/test_hermes_environment.py` | Validation artifact for network separation | Verify canonical network identity; not an authority |
| Untracked static test | Evidence only | Update or track as drift verification if retained; never canonical |
| Archived RabbitMQ design | Historical evidence | Do not modify or use as authority |

### 13. Downstream integration gate

This change is upstream of `establish-unprivileged-container-runtime-compatibility` and `add-local-compose-deployment`.

- **Responsible role:** repository maintainer or designated architecture reviewer.
- **Checkpoint:** before authorizing implementation or integration of either downstream change.
- **Condition:** this contract is reviewed, approved, and integrated into the canonical `local-messaging-environment` specification; the authoritative configuration source and shared loader design are established; downstream planning artifacts are reconciled with it.
- **Completion rule:** downstream changes must not be archived or merged as complete while this contract is unapproved or unintegrated.
- **Enforcement:** manual review and task sequencing. OpenSpec currently has no supported cross-change dependency metadata.
- **Follow-up:** after this contract is integrated, a later authorized planning step must add an explicit reference to this gate in both downstream changes. No downstream implementation is authorized before that reconciliation.

### 14. Proposed versus canonical status

The `local-messaging-environment` delta in this change remains proposed until approval and integration. It must not be copied into `openspec/specs/` by this planning step.

### 15. Repository-relative path resolution

The wrapper resolves all canonical paths deterministically from its own installed location, not from the caller's working directory and not from user-configurable environment variables:

- Wrapper path: `scripts/rabbitmq_compose.py`.
- Repository root: the parent of the wrapper's resolved `scripts` directory.
- Contract: `<repository-root>/docker/rabbitmq/contract.env`.
- Secret configuration: `<repository-root>/.env`.
- Canonical Compose file: `<repository-root>/docker-compose.yml`.
- Empty env file: a wrapper-created temporary file outside the repository, passed by absolute path and removed after Compose exits.

The wrapper does not change its own process working directory. It invokes Compose with the repository root as the child process working directory, the canonical Compose file selected by the wrapper, and absolute paths for the contract-derived environment file and empty env file. Relative paths inside the canonical Compose file therefore resolve against the repository root, not the caller's directory. The wrapper accepts no alternate contract, secret-file, Compose-file, project-directory, or environment-file path.

An unrelated `.env` or `docker-compose.yml` in the caller's directory is never selected. Invocation from a nested directory, an unrelated directory, or a symlinked wrapper path must produce the same canonical paths. Missing or unreadable canonical files fail closed before Compose starts and report only the logical path category and a non-secret reason. Tests must invoke the wrapper from at least one different working directory and with an unrelated `.env` and `docker-compose.yml` present there.

### 16. Destructive volume reset

Volume destruction is a separate wrapper-native operation named `reset-volumes`. It accepts no options, no service names, and no positional arguments. Ordinary `down`, `rm`, `stop`, `start`, `restart`, `pull`, `build`, `logs`, `ps`, `rabbitmq-init`, and `rabbitmq-health` cannot activate volume deletion. `down -v`, `down --volumes`, `rm -v`, and equivalents are rejected everywhere except inside the wrapper's fixed reset implementation.

Scope: `reset-volumes` deletes all named volumes in the canonical Compose project, including the PostgreSQL, RabbitMQ, and Hermes volumes. It is not a RabbitMQ-only reset. The prompt must name the canonical project and state that all local service volumes, including RabbitMQ data, will be deleted. This destructive scope is documented rather than hidden.

Confirmation is interactive and independent of Compose arguments:

1. The wrapper requires an interactive terminal on standard input.
2. It prints the canonical project, the volume scope, and the exact phrase `DELETE ALL VOLUMES`.
3. It reads one line from standard input and requires that line to be exactly `DELETE ALL VOLUMES` after removing only the line terminator. Case, internal spaces, and all other characters must match.
4. Blank input, EOF, non-terminal input, a wrong phrase, or any extra text fails without invoking Compose.
5. Only `reset-volumes` passes the wrapper-owned `-v`/`--volumes` option to Compose, and it invokes Compose exactly once.

The confirmation cannot be supplied by a contract key, `.env`, ambient environment variable, inherited Compose argument, or a wrapper command-line option. A Make target may invoke `reset-volumes`, but it must not embed or pipe the confirmation phrase; the user must type it after the wrapper prompt. A deliberate shell pipe or operator automation that supplies the phrase is an explicit local operator action outside the accidental-misuse guard; it is not claimed to be prevented.

The reset operation uses the canonical project and Compose file, loads the contract, loads `.env` when present under the normal validation rules, and requires no managed secret. Any present managed secret must still be valid. Automated validation and verification workflows must never invoke `reset-volumes`. Destructive verification must use a disposable test-scoped project or a mocked Compose runner and must never delete canonical RabbitMQ, PostgreSQL, or Hermes volumes.

## Failure behavior

- Invalid contract or secret syntax fails before Compose starts.
- Missing, duplicate, unknown, or malformed contract keys fail closed.
- A contract-sensitive key or managed RabbitMQ secret key in the inherited environment fails closed before child-environment construction or Compose invocation; it is not silently removed.
- A contract-managed key in `.env` fails closed.
- A managed RabbitMQ secret required by the operation is missing or empty and fails closed; a present-empty managed secret fails whenever `.env` is loaded, while `external-test` does not load local configuration or secrets.
- An argument outside the operation-specific allowlist, an alternate file/project/env path, an unapproved profile, an arbitrary command, or an arbitrary positional argument fails closed.
- `config` is not an accepted wrapper operation; internal resolved-configuration inspection must redact secrets before reporting.
- `down -v`, `down --volumes`, `rm -v`, and equivalent volume-deletion options fail on every non-reset operation.
- `reset-volumes` without valid interactive confirmation fails before Compose; validation and automated verification never invoke it.
- Direct Compose invocation without the sentinel fails.
- Direct Compose invocation with a manually supplied sentinel is unsupported and not validated; a deliberate local operator bypass is not claimed to be prevented.
- Compose does not parse `.env`; malformed or duplicate managed secret entries fail in the shared loader before Compose starts.
- Invalid image, bind address, ports, network/volume identifiers, network isolation property, vhost, or username fail closed.
- Malformed UTF-8, physical multiline values, unsupported escapes, duplicate keys, or malformed quoting fail closed for both contract and secret files.
- Invalid fresh or existing cookie object/ownership state fails closed before runtime use and is reported as a filesystem-object failure. A non-empty cookie that passes object validation is not declared semantically valid; RabbitMQ/Erlang rejection is reported separately as a runtime cookie-use failure. Both fail closed without deleting data, and cookie content is never logged.
- Missing or empty integration-test secrets fail closed; secret-bearing URLs are redacted.
- Canonical path-resolution failure fails closed before Compose starts without exposing secret content.
- Unavailable runtime environments leave verification tasks unchecked; static validation is not runtime proof.

## Risks / Trade-offs

- [Shared loader adds implementation code] → Keep it small, single-purpose, and testable; avoid a framework.
- [Compose v1 and v2 may differ] → Specify intended behavior and require implementation verification for each version; do not claim v2 compatibility early.
- [Direct Compose invocation may bypass the wrapper] → Sentinel detection and documentation; unsupported invocation is explicit.
- [Existing `.env` contains old RabbitMQ infrastructure values] → Loader rejects contract keys in `.env`; migration guidance moves secrets only.
- [Legacy cookie group 0] → Accept only owner 999 with mode `0400` for existing volumes; fresh volumes remain `999:999`.
- [Downstream gate is manual] → Name the responsible role and checkpoint; require downstream follow-up planning.
- [Current digest may be stale] → Treat as repository evidence; no registry verification claimed.
- [Documentation may remain a competing authority] → Require references and drift checks.
- [Operation-specific secrets may conflict with unconditional Compose interpolation] → Canonical Compose must not require optional secrets for lifecycle or broker-init operations; implementation tests cover each operation.
- [The strict argument allowlist may block future Compose workflow features] → Require an explicit wrapper change and review when a new operation or option is needed.
- [Semantic cookie validity depends on the runtime] → Use RabbitMQ/Erlang as the oracle and never invent a content grammar or expose the secret.
- [An inherited `COMPOSE_*` variable could silently select another project] → Remove all inherited `COMPOSE_*` values and test a conflicting `COMPOSE_PROJECT_NAME` explicitly.
- [Resolved Compose config can expose interpolated secrets] → Do not expose `config` through the wrapper; redact secrets in internal drift inspection.
- [A broad volume reset can destroy more than RabbitMQ data] → Require a separate interactive operation, exact phrase, all-volume warning, and no Make-target or environment confirmation.

## Migration Plan

1. Reconcile the evidence inventory and resolve the network/volume identity.
2. Add the canonical requirements to `local-messaging-environment`.
3. Create and validate `docker/rabbitmq/contract.env`.
4. Implement the shared loader and Compose wrapper, including operation-specific secret validation, the strict argument allowlist, inherited-environment ordering, repository-relative path resolution, and the separate interactive reset operation.
5. Update Compose, Makefile, scripts, and tests to use the shared loader/wrapper, map commands to the documented secret-presence operations, remove general config printing, and make any reset target prompt without embedding confirmation.
6. Move secrets to the secret configuration and reject contract keys and unlisted RabbitMQ keys in `.env`.
7. Update documentation, including the stale network description, vhost literal-percent behavior, opaque cookie-content policy, ordinary shutdown versus destructive reset, and secret-redacted resolved-config inspection.
8. Add precedence, schema, parser, vhost, operation-secret, argument, path, reset, config-exposure, drift, cookie-state, and URL-encoding tests.
9. Run Compose v1 verification; classify Compose v2 verification as pending until a suitable environment is available.
10. Reconcile and authorize downstream policy and deployment changes only after this contract is integrated.
