# Spec Delta

## Purpose

Adds the canonical RabbitMQ environment contract, authoritative configuration source, concrete runtime requirements, reconciliation rules, and downstream integration gate to the local-messaging-environment capability.

## ADDED Requirements

### Requirement: Canonical RabbitMQ environment contract

The `local-messaging-environment` capability SHALL own the normative RabbitMQ environment contract. It SHALL designate exactly one version-controlled authoritative source for concrete RabbitMQ configuration. Implementation, scripts, tests, and documentation SHALL consume, derive from, or verify that source rather than maintain independent configuration.

#### Scenario: Inspecting the contract

- **WHEN** a reviewer inspects the RabbitMQ environment requirements
- **THEN** the authoritative configuration source is identified explicitly and no competing configuration authority is presented

#### Scenario: Detecting configuration drift

- **WHEN** a concrete RabbitMQ value changes in only one of the contract, implementation, scripts, tests, or documentation
- **THEN** consistency validation fails

#### Scenario: Non-authoritative documentation and tests

- **WHEN** documentation or tests describe concrete RabbitMQ values
- **THEN** they reference, derive, or verify the authoritative source rather than owning those values

### Requirement: Authoritative RabbitMQ configuration content

The authoritative source SHALL be a non-secret, version-controlled configuration file providing the pinned image reference and digest, AMQP and management host and container ports, host binding address, Compose project identity, network and volume identifiers, network driver and internal property, volume mount path, vhost, and application username. Secret passwords and the local administrator username SHALL remain in untracked secret configuration.

#### Scenario: Complete configuration

- **WHEN** implementation begins
- **THEN** every required non-secret RabbitMQ environment value is available from the authoritative source

#### Scenario: Initial contract values

- **WHEN** the initial authoritative contract is reviewed
- **THEN** it contains the full image `rabbitmq:4.4.1-management@sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7`, AMQP host/container ports `5672`, management host/container ports `15672`, bind `127.0.0.1`, project `specductor`, network key `specductor-messaging-bridge`, driver `bridge`, internal `false`, volume key `specductor-rabbitmq`, mount `/var/lib/rabbitmq`, vhost `specductor`, and application username `specductor-messaging`

#### Scenario: Secret separation

- **WHEN** the authoritative configuration is reviewed
- **THEN** it contains no administrator or application password and no other secret value

#### Scenario: Invalid configuration

- **WHEN** a required key is missing, empty, invalid, or secret-like
- **THEN** configuration validation fails before deployment proceeds

### Requirement: Contract schema and parsing

The authoritative source SHALL use one restricted UTF-8 `KEY=value` grammar with exact required keys, no optional keys or defaults, and no shell evaluation. Duplicate keys, unknown keys, missing keys, empty values, malformed quoting, command substitution, and unsupported escaping SHALL fail closed. Validation SHALL enforce the documented image, address, port, identifier, and mount rules.

#### Scenario: Valid contract schema

- **WHEN** the authoritative contract is parsed
- **THEN** every required key is present exactly once and every value satisfies its documented type and range

#### Scenario: Duplicate or unknown key

- **WHEN** the contract contains a duplicate key or a key outside the documented schema
- **THEN** validation fails before any consumer uses the contract

#### Scenario: Unsafe value

- **WHEN** a value contains command substitution, unsupported quoting, an invalid image reference, a non-loopback address, an invalid port, or an unsafe identifier
- **THEN** validation fails closed

#### Scenario: Exact image grammar

- **WHEN** `RABBITMQ_IMAGE` is validated
- **THEN** it matches `^rabbitmq:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}@sha256:[0-9a-f]{64}$`, with no `latest` tag, registry prefix, spaces, missing digest, or independent digest field

#### Scenario: Exact identifiers

- **WHEN** project, network, or volume identifiers are validated
- **THEN** each matches `[a-z0-9][a-z0-9_-]{0,62}`; `RABBITMQ_VHOST` matches `[A-Za-z0-9._%~/-]{1,255}`; and `RABBITMQ_APP_USER` matches `[A-Za-z0-9._-]{1,64}`

#### Scenario: Vhost accepted character set

- **WHEN** `RABBITMQ_VHOST` contains only ASCII letters, digits, `.`, `_`, `%`, `~`, `/`, or `-` and is 1 to 255 characters
- **THEN** contract validation accepts it, including a literal `%` and the literal three-character sequence `%2F`

#### Scenario: Vhost rejected characters and length

- **WHEN** `RABBITMQ_VHOST` is empty, exceeds 255 characters, or contains whitespace, a control character, `?`, `#`, `@`, `:`, `+`, or any other character outside the accepted set
- **THEN** contract validation fails closed

#### Scenario: Exact ports and network properties

- **WHEN** ports and network properties are validated
- **THEN** host ports are in `1024..65535`, container ports in `1..65535`, host ports differ, container ports differ, bind address is `127.0.0.1`, driver is `bridge`, and internal property is `false`

#### Scenario: Whitespace and control characters

- **WHEN** a managed value contains leading or trailing whitespace outside quotes, a decoded control character, or an empty decoded value
- **THEN** validation fails without trimming or silently changing the value

#### Scenario: Managed secret control characters

- **WHEN** any managed contract key or any managed RabbitMQ secret key decodes to a control character
- **THEN** validation fails closed

#### Scenario: Managed multiline values

- **WHEN** a managed key uses `\n` or `\r` to produce a multiline value
- **THEN** validation fails closed

#### Scenario: Unrelated application values

- **WHEN** an unrelated application key in `.env` uses the supported `\n`, `\r`, or `\t` escape
- **THEN** the decoded value is preserved exactly, while physical multiline values, NUL, unsupported escapes, and all other control characters fail closed

#### Scenario: Parser determinism

- **WHEN** either the contract or `.env` contains malformed UTF-8, CRLF, a physical multiline value, an unterminated quote, trailing characters after a closing quote, an unsupported escape, or a duplicate key
- **THEN** the shared parser fails closed without trimming, normalizing, expanding, or evaluating the input

#### Scenario: Secret-like detection

- **WHEN** a contract key appears in secret configuration or an unlisted `RABBITMQ_*` key appears
- **THEN** validation fails by exact key matching, not heuristic string inspection

### Requirement: Operation-specific managed secret presence

The loader SHALL validate managed RabbitMQ secret presence by operation when local configuration is loaded. Missing, present-empty, and present-valid SHALL be distinct. `broker-up` SHALL require all three managed secrets. `broker-init` and `local-test` SHALL require only `RABBITMQ_APP_PASSWORD`. `external-test` SHALL load no local contract or `.env` and require no local secret. `lifecycle` and `reset-volumes` SHALL require none, while any present managed value SHALL still be valid.

#### Scenario: Operation mapping

- **WHEN** a wrapper command is mapped to a secret-presence operation
- **THEN** `up`, `start`, or `restart` that includes RabbitMQ maps to `broker-up`; the same operations without RabbitMQ map to `lifecycle`; wrapper-native `rabbitmq-init` maps to `broker-init`; wrapper-native `rabbitmq-health`, lifecycle commands, and `reset-volumes` map to the lifecycle secret policy; local tests map to `local-test`; and external tests map to `external-test`

#### Scenario: Missing required secret

- **WHEN** an operation is missing a key required by its operation identifier
- **THEN** validation fails closed before Compose, broker initialization, URL construction, or test startup

#### Scenario: Present but empty secret

- **WHEN** `.env` is loaded for an operation and a managed RabbitMQ secret key is present with an empty decoded value
- **THEN** validation fails closed, while `external-test` does not inspect local present-empty values

#### Scenario: Present and valid secret

- **WHEN** a managed RabbitMQ secret is present, non-empty, UTF-8, and free of decoded control characters
- **THEN** it is accepted subject to the operation-specific required set

#### Scenario: Broker startup presence

- **WHEN** the `broker-up` operation validates secrets
- **THEN** all three managed secrets are required so local administrative and application access are both established

#### Scenario: Broker initialization presence

- **WHEN** the `broker-init` operation validates secrets
- **THEN** only `RABBITMQ_APP_PASSWORD` is required; the local administrative username and password are optional

#### Scenario: Local integration-test presence

- **WHEN** the `local-test` operation validates secrets
- **THEN** only `RABBITMQ_APP_PASSWORD` is required and the canonical URL uses the application identity

#### Scenario: External test presence

- **WHEN** the explicit `external-test` operation runs
- **THEN** the local contract and `.env` are not loaded, no local managed RabbitMQ secret is required or consulted, and the external broker URL is labeled external evidence

#### Scenario: Lifecycle operation presence

- **WHEN** a `lifecycle` operation runs without managed secrets
- **THEN** it is not rejected merely for their absence, while any managed secret that is present but invalid still fails closed

#### Scenario: Reset operation presence

- **WHEN** `reset-volumes` runs without managed secrets
- **THEN** it is not rejected merely for their absence, while any managed secret present in a loaded `.env` and invalid still fails closed

### Requirement: Configuration precedence and override prevention

The authoritative contract SHALL be the sole source of infrastructure values. The untracked secret configuration MAY supply RabbitMQ secrets, the local administrator username, and unrelated application values. Contract keys SHALL NOT be accepted from `.env`, ambient environment variables, Compose interpolation, or command-line overrides. Managed RabbitMQ secret keys SHALL be accepted only from `.env`. The loader SHALL fail closed when a lower-authority source attempts to define a managed key.

#### Scenario: Secret file attempts infrastructure override

- **WHEN** `.env` contains an image, digest, bind address, port, network, volume, project, vhost, or application-username key
- **THEN** loading fails before Compose starts

#### Scenario: Ambient environment attempts override

- **WHEN** any contract-managed key or managed RabbitMQ secret key is already present in the process environment
- **THEN** the supported wrapper fails closed before constructing a child environment or invoking Compose, and does not silently remove the conflicting managed key

#### Scenario: Compose override attempt

- **WHEN** a supported wrapper invocation includes a managed-key override, alternate Compose file, alternate env file, project name, project directory, unapproved profile, or unapproved argument
- **THEN** the wrapper rejects the invocation

#### Scenario: Direct Compose invocation without sentinel

- **WHEN** Compose is invoked directly without the supported wrapper sentinel
- **THEN** the configuration fails closed and the invocation is documented as unsupported

#### Scenario: Direct Compose invocation with manual sentinel

- **WHEN** Compose is invoked directly with a manually supplied sentinel and required values
- **THEN** the invocation is unsupported, validation is not proven, and deliberate local operator bypass is not claimed to be prevented

### Requirement: Inherited environment conflict sequence

The wrapper SHALL inspect the inherited environment before constructing the child environment. Any contract key or managed RabbitMQ secret key SHALL fail before Compose invocation. Inherited `COMPOSE_*` variables SHALL be removed and SHALL NOT be treated as managed RabbitMQ values. Wrapper-controlled values SHALL be populated from authorized sources only after validation, and the sentinel SHALL be set only after successful validation.

#### Scenario: Forbidden inherited managed key

- **WHEN** any contract key or managed RabbitMQ secret key is present in the parent environment
- **THEN** the wrapper fails before constructing the child environment or invoking Compose

#### Scenario: Conflicting inherited Compose project

- **WHEN** the parent environment contains a `COMPOSE_PROJECT_NAME` different from the contract
- **THEN** the wrapper removes it from the child environment and sets `COMPOSE_PROJECT_NAME` from the contract

#### Scenario: Unapproved Compose controls

- **WHEN** the parent environment contains any other `COMPOSE_*` variable
- **THEN** the wrapper removes it and does not let it select a Compose file, project, profile, or environment file

#### Scenario: Preserved Docker runtime selection

- **WHEN** `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH`, `XDG_RUNTIME_DIR`, `HOME`, `PATH`, or `TMPDIR` is set
- **THEN** it remains available to the child Compose process without altering canonical RabbitMQ values

#### Scenario: Inherited sentinel

- **WHEN** `RABBITMQ_CONTRACT_LOADED` is present in the inherited environment
- **THEN** the wrapper does not trust or pass it and sets the sentinel only in the child environment after validation

#### Scenario: Clean environment success

- **WHEN** the inherited environment contains no forbidden managed key and the wrapper invocation is valid
- **THEN** the wrapper constructs the controlled child environment, sets the sentinel, and invokes Compose

### Requirement: Sentinel purpose and wrapper validation

The wrapper SHALL validate the contract, secret file, secret values, inherited environment, and invocation arguments before setting `RABBITMQ_CONTRACT_LOADED`. The sentinel SHALL be an accidental-misuse guard only, not a security boundary, authorization token, or proof of validation. A deliberate local operator bypass SHALL be documented and SHALL NOT be claimed as prevented.

#### Scenario: Wrapper with valid data

- **WHEN** the wrapper validates valid contract, secrets, environment, and arguments
- **THEN** it sets the sentinel only in the controlled child environment and invokes Compose

#### Scenario: Wrapper with invalid data or conflicts

- **WHEN** contract validation, secret validation, inherited-environment validation, or argument validation fails
- **THEN** the wrapper fails before setting the sentinel or invoking Compose

#### Scenario: Alternate configuration arguments

- **WHEN** the wrapper receives an alternate Compose file, env file, project name, project directory, or managed-key override
- **THEN** the wrapper rejects the invocation

#### Scenario: Manual sentinel bypass

- **WHEN** a local operator manually supplies the sentinel and required values outside the wrapper
- **THEN** validation is not proven and the unsupported bypass limitation is documented

### Requirement: Compose environment control and secret-file isolation

The wrapper SHALL parse `.env` with the shared grammar and reject duplicate keys, managed collisions, malformed values, and empty managed secrets. It SHALL pass unrelated application keys through a controlled environment, remove every inherited `COMPOSE_*` variable, preserve only the documented Docker/process allowlist, set the Compose project from the contract, and supply an empty env file so Compose does not parse `.env` independently.

#### Scenario: Secret-file parsing

- **WHEN** `.env` is loaded
- **THEN** the shared loader parses it, validates managed RabbitMQ keys, and fails closed on duplicate, malformed, or colliding entries

#### Scenario: Compose control variables

- **WHEN** inherited `COMPOSE_*` variables could change the Compose file, project, profiles, or environment files
- **THEN** the wrapper removes them rather than passing them to Compose, and a conflicting inherited `COMPOSE_PROJECT_NAME` is replaced by the contract-derived value

#### Scenario: Docker runtime selection

- **WHEN** `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH`, `XDG_RUNTIME_DIR`, `HOME`, `PATH`, or `TMPDIR` is set
- **THEN** it remains available as supported runtime/process selection and does not alter canonical RabbitMQ values

#### Scenario: No arbitrary inherited passthrough

- **WHEN** the parent environment contains an unrelated application variable that is not on the documented Docker/process allowlist
- **THEN** the wrapper does not pass it to Compose; unrelated application values come only from `.env`

#### Scenario: Compose does not parse `.env`

- **WHEN** Compose starts under the wrapper
- **THEN** it receives an empty env-file and all canonical and unrelated application values through the controlled process environment

### Requirement: Compose wrapper argument allowlist

The wrapper SHALL accept only documented operations, operation-specific options, and allowlisted services. The service allowlist SHALL be `postgres`, `rabbitmq`, and `hermes`; `--profile` SHALL be accepted only as `--profile hermes`. The wrapper SHALL reject alternate files, env files, project names, project directories, unapproved profiles, unknown options, arbitrary commands, and unrecognized positional arguments. Generic `exec` and `run` passthrough SHALL NOT be exposed.

#### Scenario: Allowlisted invocation

- **WHEN** the wrapper receives an allowlisted operation, options, and services
- **THEN** it invokes Compose with those validated tokens and its canonical file selection

#### Scenario: Supported operation set

- **WHEN** the wrapper parses its operation
- **THEN** the accepted operation set is exactly `up`, `down`, `stop`, `start`, `restart`, `ps`, `logs`, `pull`, `build`, `rm`, wrapper-native `rabbitmq-init`, wrapper-native `rabbitmq-health`, and wrapper-native `reset-volumes`

#### Scenario: Ordinary down volume option

- **WHEN** the wrapper receives `down -v`, `down --volumes`, `rm -v`, `rm --volumes`, or any equivalent volume-deletion option outside `reset-volumes`
- **THEN** it rejects the invocation before invoking Compose

#### Scenario: Config output rejected

- **WHEN** a user requests a Compose `config` operation through the wrapper
- **THEN** the wrapper rejects it, and any internal resolved-configuration drift check must redact secret values before reporting

#### Scenario: Unrecognized option

- **WHEN** a user supplies an option not allowed for the operation
- **THEN** the wrapper rejects the invocation before invoking Compose

#### Scenario: Alternate configuration selection

- **WHEN** a user supplies an alternate Compose file, env file, project name, or project directory
- **THEN** the wrapper rejects the invocation before invoking Compose

#### Scenario: Unapproved profile

- **WHEN** a user supplies `--profile` with any value other than `hermes`
- **THEN** the wrapper rejects the invocation

#### Scenario: RabbitMQ profile invariance

- **WHEN** the `hermes` profile is activated
- **THEN** only the `hermes` service is added, and static drift validation proves that the Compose project, configuration sources, RabbitMQ dependencies, ports, volumes, healthcheck, environment, and network attachments do not change

#### Scenario: Unrecognized positional argument

- **WHEN** a user supplies a service name outside `postgres`, `rabbitmq`, and `hermes`, or supplies any extra positional token
- **THEN** the wrapper rejects the invocation before invoking Compose

#### Scenario: No generic command passthrough

- **WHEN** a user supplies `exec`, `run`, an arbitrary command, or an arbitrary positional argument
- **THEN** the wrapper rejects the invocation before invoking Compose

#### Scenario: Service allowlist drift

- **WHEN** the canonical Compose service keys change
- **THEN** drift validation fails until the wrapper service allowlist is explicitly updated and reviewed

### Requirement: Shared consumer loading

A shared loader/validator SHALL be the only parser of the RabbitMQ contract. Compose, Makefile targets, shell scripts, and Python integration tests SHALL obtain values through that loader or a wrapper built on it. Compose v1 behavior SHALL be verified during implementation; Compose v2 behavior SHALL be classified as pending until verified. Multiple independent parsers SHALL NOT be used.

#### Scenario: Single parser

- **WHEN** a consumer requires a canonical RabbitMQ value
- **THEN** it obtains the value through the shared loader or wrapper rather than parsing the contract itself

#### Scenario: Compose v1 verification

- **WHEN** Compose v1.29.2 support is claimed
- **THEN** implementation evidence verifies contract loading, precedence, override rejection, and project/network/volume resolution

#### Scenario: Compose v2 status

- **WHEN** Compose v2 is unavailable
- **THEN** its compatibility remains unverified and is not claimed

### Requirement: Repository-relative wrapper path resolution

The wrapper SHALL resolve the repository root from its own installed location, not the caller's working directory or a user-configurable path. It SHALL resolve `docker/rabbitmq/contract.env`, `.env`, and `docker-compose.yml` under that root and SHALL accept no alternate path. It SHALL invoke Compose with the repository root as child working directory, the canonical file, and an absolute empty env file. Path failures SHALL fail closed without exposing secrets.

#### Scenario: Invocation from another directory

- **WHEN** the wrapper is invoked from a directory other than the repository root
- **THEN** it uses the same repository-relative contract, `.env`, and Compose paths

#### Scenario: Unrelated caller files

- **WHEN** the caller's directory contains an unrelated `.env` or `docker-compose.yml`
- **THEN** the wrapper does not select either file

#### Scenario: Canonical child working directory

- **WHEN** the wrapper invokes Compose
- **THEN** Compose runs with the repository root as its working directory and the wrapper-selected canonical file

#### Scenario: Path failure

- **WHEN** a canonical path is missing or unreadable
- **THEN** the wrapper fails closed before invoking Compose and reports only a non-secret logical path category and reason

#### Scenario: Symlinked wrapper location

- **WHEN** the wrapper is invoked through a symlink
- **THEN** it resolves the repository root from the wrapper's real location rather than the caller's directory

### Requirement: Image pinning and digest integrity

The authoritative configuration SHALL contain an immutable RabbitMQ image reference with a `sha256` digest. That value SHALL be the sole image digest source. Tag-only references, `latest`, missing digests, and independent duplicate digests SHALL be rejected.

#### Scenario: Valid image pin

- **WHEN** the image reference is inspected
- **THEN** it includes an explicit version and immutable `sha256` digest

#### Scenario: Digest drift

- **WHEN** an implementation, script, or test contains a digest different from the authoritative source
- **THEN** static validation fails

#### Scenario: Image update governance

- **WHEN** the RabbitMQ image tag or digest changes
- **THEN** the change requires an explicit contract update, review of the new image identity, reconciliation of cookie and process assumptions, updated validation evidence, and approval before implementation or deployment

#### Scenario: External verification is not claimed

- **WHEN** the current digest is recorded
- **THEN** the contract does not claim that the digest was verified against an external registry unless that verification was actually performed

### Requirement: Internal network and loopback host exposure

RabbitMQ SHALL use a dedicated private Compose bridge network with `internal: false`, normal container egress, and loopback-only host publication of AMQP and management. Actual network names are project-scoped and derived through Compose. RabbitMQ SHALL have no additional network attachments unless an explicit contract change adds one. Non-loopback and public host publication SHALL be rejected. Integration tests and operational tools SHALL use the same local access contract.

#### Scenario: Inspecting network model

- **WHEN** the local RabbitMQ environment is inspected
- **THEN** RabbitMQ uses the selected bridge network with `internal: false` and no additional network attachments

#### Scenario: Rejecting unsafe exposure

- **WHEN** a RabbitMQ host port is bound to a non-loopback or public address
- **THEN** static validation fails

#### Scenario: Distinguishing network isolation

- **WHEN** network isolation is claimed
- **THEN** it is not inferred from loopback host publication alone and no `internal: true` isolation is claimed for the selected model

#### Scenario: Using integration-test access

- **WHEN** local integration tests connect to RabbitMQ
- **THEN** they use the same loopback address and ports as the authoritative contract

### Requirement: Persistence and volume behavior

The local RabbitMQ environment SHALL persist broker state in the contract-defined named volume and mount path, preserve existing data across expected lifecycle operations, and avoid host ownership changes. Actual volume names are project-scoped. Validation SHALL NOT delete or recreate existing volumes or use `chmod`, `chown`, or post-start repair.

#### Scenario: Canonical volume identity

- **WHEN** the contract is inspected
- **THEN** it identifies the logical volume key `specductor-rabbitmq` and mount `/var/lib/rabbitmq`, with actual names project-scoped by Compose

#### Scenario: Fresh-volume initialization

- **WHEN** RabbitMQ starts with a fresh named volume
- **THEN** the official image initialization establishes the required container ownership without host ownership changes

#### Scenario: Restart persistence

- **WHEN** the RabbitMQ container restarts
- **THEN** durable broker data remains available through the named volume

#### Scenario: Existing data preservation

- **WHEN** a compatibility change is applied
- **THEN** existing RabbitMQ volume data is preserved

### Requirement: Destructive volume reset

Volume destruction SHALL be available only through wrapper-native `reset-volumes`. All other operations SHALL reject volume-deletion options. `reset-volumes` SHALL accept no arguments and SHALL require interactive confirmation of the exact line `DELETE ALL VOLUMES` after displaying its scope. Missing, wrong, blank, non-terminal, or extra input SHALL fail before Compose. Validation and automated verification SHALL NOT invoke it. Ordinary shutdown SHALL preserve named volumes.

#### Scenario: Confirmed reset

- **WHEN** an operator invokes `reset-volumes`, sees the canonical project and all-volume warning, and types exactly `DELETE ALL VOLUMES` on an interactive terminal
- **THEN** the wrapper invokes the fixed Compose reset exactly once and deletes all named volumes in the canonical project

#### Scenario: Reset confirmation failure

- **WHEN** confirmation is missing, blank, incorrectly spelled, differently cased, includes extra text, receives EOF, or is supplied without an interactive terminal
- **THEN** the wrapper fails without invoking Compose

#### Scenario: No alternative confirmation source

- **WHEN** confirmation is supplied through a contract key, `.env`, environment variable, command-line option, inherited Compose argument, or a Make target that embeds or pipes the phrase
- **THEN** it is not a supported source; non-terminal confirmation fails, and deliberate terminal emulation or piping is outside the accidental-misuse guard

#### Scenario: Ordinary shutdown preserves data

- **WHEN** `down`, `rm`, `stop`, or another non-reset operation runs
- **THEN** named RabbitMQ, PostgreSQL, and Hermes volumes remain present

#### Scenario: Volume deletion through another operation

- **WHEN** any operation other than `reset-volumes` attempts to pass `-v`, `--volumes`, or an equivalent volume-deletion option
- **THEN** the wrapper rejects the invocation before Compose

#### Scenario: Validation prohibition

- **WHEN** static validation, automated tests, or verification workflows run
- **THEN** they do not invoke `reset-volumes`, and destructive reset verification uses only a disposable test-scoped project or mocked Compose runner

### Requirement: Invalid persistent state

Invalid or unsafe persistent state SHALL fail closed without deleting data and SHALL require explicit operator intervention.

#### Scenario: Invalid persistent state

- **WHEN** persistent state cannot be used safely by the RabbitMQ identity
- **THEN** startup or validation fails closed without deleting data and requires explicit operator intervention

### Requirement: Cookie ownership and process identity

The official RabbitMQ image entrypoint SHALL initialize volume ownership as the image-defined container root identity and drop privileges to `rabbitmq`. The RabbitMQ server and post-initialization PID 1 SHALL run as `rabbitmq` UID 999. On a fresh volume the Erlang cookie SHALL be owned by `999:999` with mode `0400`. Health, initialization, and administrative CLI commands SHALL execute as `rabbitmq`.

#### Scenario: Fresh-volume identity

- **WHEN** a fresh RabbitMQ volume is initialized
- **THEN** the server and PID 1 run as `rabbitmq` UID 999 and the cookie owner and mode are `999:999` and `0400`

#### Scenario: Command identity

- **WHEN** the healthcheck, initialization, or administrative command runs
- **THEN** it executes as `rabbitmq`, not as the container root account

#### Scenario: Prohibited repair workarounds

- **WHEN** cookie ownership or permission behavior is validated
- **THEN** the implementation does not rely on arbitrary `chmod`, `chown`, root CLI execution, volume deletion, or post-start repair

### Requirement: Existing cookie and persistent-state handling

An existing Erlang cookie SHALL be accepted only when its owner UID is 999 and its mode is `0400`. Group 999 is canonical; group 0 MAY be accepted only for an existing volume because mode `0400` grants no group permission. Any other state SHALL fail closed without deleting data and SHALL require explicit operator intervention. Only the official entrypoint's documented ownership preparation is permitted.

#### Scenario: Existing canonical cookie

- **WHEN** an existing cookie has owner 999, group 999, mode `0400`, and the RabbitMQ identity can use it
- **THEN** startup is allowed

#### Scenario: Existing legacy group

- **WHEN** an existing cookie has owner 999, group 0, and mode `0400`
- **THEN** startup is allowed as a legacy-compatible existing-volume state

#### Scenario: Incorrect existing cookie

- **WHEN** an existing cookie has an owner other than 999 or a mode other than `0400`
- **THEN** startup and validation fail closed without deleting or recreating the volume

#### Scenario: Missing or unreadable cookie

- **WHEN** the cookie is missing after startup or cannot be read by the RabbitMQ identity
- **THEN** the service fails closed and requires explicit operator intervention

### Requirement: Cookie filesystem object

An accepted Erlang cookie SHALL be a regular non-symlink file with link count 1, readable by the RabbitMQ identity, and non-empty. Symbolic links, directories, devices, sockets, other non-regular objects, link counts other than 1, and unreadable or empty content SHALL fail closed without data deletion.

#### Scenario: Regular file accepted

- **WHEN** the cookie is a regular non-symlink file with link count 1 and readable non-empty content
- **THEN** object validation succeeds subject to the ownership and mode requirements

#### Scenario: Symlink rejected

- **WHEN** the cookie path is a symbolic link
- **THEN** validation fails closed

#### Scenario: Non-regular object rejected

- **WHEN** the cookie path is a directory, device, socket, or other non-regular object
- **THEN** validation fails closed

#### Scenario: Hardlink rejected

- **WHEN** the cookie file has a link count other than 1
- **THEN** validation fails closed

#### Scenario: Empty or unreadable cookie rejected

- **WHEN** the cookie is empty or cannot be read by the RabbitMQ identity
- **THEN** validation fails closed without deleting data

### Requirement: Cookie content and semantic validity

The platform SHALL treat Erlang cookie content as an opaque secret and SHALL NOT impose a character, length, line-structure, normalization, or rewriting rule beyond non-empty bytes. Semantic validity SHALL be determined by the selected RabbitMQ/Erlang runtime. The platform SHALL NOT print, log, store in assertions, or otherwise expose cookie content. A cookie the runtime cannot use SHALL fail closed without deleting data.

#### Scenario: Opaque content accepted

- **WHEN** a broker-generated cookie has valid filesystem ownership and permissions and non-empty content
- **THEN** the platform does not independently restrict or normalize its characters and startup is allowed subject to runtime validation

#### Scenario: Content validation limitation

- **WHEN** semantic cookie validity cannot be independently established without RabbitMQ/Erlang or exposing the secret
- **THEN** the platform relies on the runtime as the validity oracle and does not invent a content grammar

#### Scenario: Object validity is not semantic validity

- **WHEN** a non-empty cookie passes filesystem-object validation
- **THEN** the platform does not declare it semantically valid before RabbitMQ/Erlang uses it

#### Scenario: Cookie failure classification

- **WHEN** cookie validation fails
- **THEN** filesystem-object rejection is distinguished from RabbitMQ/Erlang cookie-use failure, and neither report contains cookie content

#### Scenario: Runtime rejects cookie

- **WHEN** RabbitMQ/Erlang cannot use the cookie
- **THEN** startup or validation fails closed without deleting data

#### Scenario: Cookie content not exposed

- **WHEN** cookie validation succeeds or fails
- **THEN** no cookie content appears in output, logs, exceptions, or test assertions

### Requirement: Healthcheck and operational command semantics

The canonical healthcheck SHALL execute `gosu rabbitmq rabbitmq-diagnostics -q ping` inside the container. Health waits, initialization, and administrative CLI commands SHALL execute as `rabbitmq`. The contract SHALL distinguish entrypoint bootstrap, server process identity, healthcheck identity, and administrative command identity.

#### Scenario: Healthcheck success

- **WHEN** the broker healthcheck runs
- **THEN** it executes as `rabbitmq`, uses the canonical diagnostics command, and succeeds only when the broker responds

#### Scenario: Wrapper-native health operation

- **WHEN** the wrapper-native `rabbitmq-health` operation runs
- **THEN** it executes the fixed diagnostics command with `--user rabbitmq` and accepts no user-supplied command arguments

#### Scenario: Initialization command

- **WHEN** broker users are initialized
- **THEN** the initialization command executes as `rabbitmq`

#### Scenario: Wrapper-native initialization operation

- **WHEN** the wrapper-native `rabbitmq-init` operation runs
- **THEN** it executes the fixed mounted initialization script with `--user rabbitmq` and accepts no user-supplied command arguments

#### Scenario: Administrative command

- **WHEN** an operator runs a RabbitMQ administrative command
- **THEN** it executes as `rabbitmq` rather than the container root account

### Requirement: Integration-test access derivation

Canonical local integration-test access SHALL be derived by the shared loader from the contract bind address, AMQP host port, vhost, application username, and secret application password. Tests SHALL NOT duplicate RabbitMQ host ports, image digest, or other concrete configuration. An untracked test SHALL NOT be a configuration source. An external broker URL MAY be used only in an explicit external-test mode and SHALL NOT validate the canonical local contract.

#### Scenario: Deriving local test access

- **WHEN** local RabbitMQ integration tests run
- **THEN** they derive the connection URL through the shared loader from the contract and secret values

#### Scenario: Rejecting independent test configuration

- **WHEN** a test contains an independent RabbitMQ digest or port literal
- **THEN** drift validation fails or the test is explicitly classified as non-canonical evidence

#### Scenario: External broker access

- **WHEN** tests connect to an explicitly supplied external broker in external mode
- **THEN** that access is labeled external and does not validate the canonical local contract

### Requirement: Secret-safe integration-test URL construction

The shared loader SHALL percent-encode username, password, and vhost components when constructing the local AMQP URL. Missing or empty secrets, malformed contract values, and contract/test disagreement SHALL fail closed. The secret-bearing URL SHALL NOT be logged, printed, stored in version-controlled files, or included in assertion messages.

#### Scenario: Reserved characters

- **WHEN** a username, password, or vhost contains `@`, `:`, `/`, `%`, or another reserved character
- **THEN** the loader encodes each component independently as UTF-8, leaving only `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, and `~` unescaped

#### Scenario: Vhost slash and percent input

- **WHEN** the vhost contains `/` or `%`
- **THEN** `/` is encoded as `%2F` and a literal `%` as `%25`, with no prior decoding of already-encoded input

#### Scenario: Vhost literal percent sequence

- **WHEN** the vhost contains the valid literal sequence `%2F`
- **THEN** it is not decoded and is encoded as `%252F`

#### Scenario: Standard URI parser verification

- **WHEN** the constructed URL is parsed by a standard URI parser in tests
- **THEN** the decoded username, password, host, port, and vhost match their intended values without printing the secret-bearing URL

#### Scenario: Missing or empty secret

- **WHEN** a required RabbitMQ password is missing or empty
- **THEN** URL construction and the integration test fail closed with a non-secret error

#### Scenario: Contract/test disagreement

- **WHEN** a local test configuration disagrees with the derived contract values
- **THEN** the test fails rather than using the conflicting value

#### Scenario: Secret redaction

- **WHEN** URL construction or a test fails
- **THEN** output and assertion messages contain no password or full secret-bearing URL

### Requirement: Duplicate reconciliation and documentation authority

Every duplicated concrete RabbitMQ value SHALL consume, derive from, verify, or be removed in favor of the authoritative source. Documentation SHALL reference authority rather than define competing values. The stale network description SHALL be corrected. Archived evidence SHALL NOT be current authority.

#### Scenario: Complete consumer inventory

- **WHEN** the reconciliation plan is reviewed
- **THEN** it includes Compose, Makefile, shell scripts, the container initialization script, integration tests, the local setup guide, validation documentation, orchestration documentation, the Hermes environment test, and the untracked static test, with every consumer or reference classified and assigned a disposition

#### Scenario: Reconciling duplicates

- **WHEN** implementation removes duplicate RabbitMQ configuration
- **THEN** each remaining occurrence consumes or verifies the authoritative source

#### Scenario: Documentation authority

- **WHEN** documentation records RabbitMQ configuration or behavior
- **THEN** it references the authoritative source and does not become a second configuration owner

#### Scenario: Stale network description

- **WHEN** documentation is reconciled
- **THEN** the obsolete `specductor-messaging` network description is corrected to the actual declared network behavior

### Requirement: Downstream integration gate

This contract SHALL be approved and integrated before either downstream change is implemented or integrated. Downstream changes SHALL NOT define RabbitMQ values independently or be completed while this contract is unintegrated. A maintainer or designated architecture reviewer SHALL enforce the gate manually; a later planning step SHALL add the gate reference to both downstream changes.

#### Scenario: Downstream implementation before contract approval

- **WHEN** a downstream change is proposed for implementation or integration before this contract is approved and integrated
- **THEN** the responsible reviewer blocks the downstream change

#### Scenario: Contract integration condition

- **WHEN** the downstream changes proceed
- **THEN** the canonical contract and authoritative configuration source are approved, integrated, and reflected in downstream planning

#### Scenario: Downstream reference pending

- **WHEN** this contract is integrated but the downstream changes do not yet reference the gate
- **THEN** downstream implementation remains unauthorized until a later planning step records the reference

#### Scenario: Dependency enforcement limitation

- **WHEN** the gate is described
- **THEN** it is represented as a manual review gate and no unsupported OpenSpec cross-change dependency metadata is claimed
