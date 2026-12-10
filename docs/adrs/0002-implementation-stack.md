# ADR-0002: Implementation Stack

- Status: Accepted
- Date: 2026-12-10
- Source: Approved implementation-stack decision for SpecDuctor
- Related: `docs/adrs/0001-control-plane-execution-plane.md`, `openspec/changes/archive/2026-12-10-add-project-registration/`

## Context

SpecDuctor needs a concrete implementation stack for its Control Plane so that the foundation and follow-up capability changes can be built, tested, and validated against a real relational database. The foundation and `add-project-registration` fix domain concepts, UUIDv7 canonical identifiers, a project lifecycle, project-scoped persistence, PostgreSQL, and migration-driven schema evolution, but they do not choose a language or framework. This ADR records that choice and its consequences.

The Control Plane is the component that owns persistent platform state, project governance, authorization decisions, and execution records. It is not the client project execution environment, which remains a contained, replaceable runtime described by `add-restricted-execution-provisioning` and `docs/misc/threat-model.md`.

## Decision

The Control Plane is implemented in **Python**. The approved stack is:

| Concern | Technology |
| --- | --- |
| Language | Python |
| API framework | FastAPI |
| Data validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Database | PostgreSQL |
| Database driver | Psycopg 3 |
| Database migrations | Alembic |
| Testing | pytest |
| Dependency and environment management | uv |
| Linting and formatting | Ruff |
| Static type checking | mypy |

Persistence uses SQLAlchemy 2.x with **synchronous** database sessions. Asynchronous database access is not introduced without a demonstrated requirement. Agent orchestration, execution workers, and external integrations may adopt asynchronous execution independently of the persistence strategy.

PostgreSQL is the only persistence backend. SQLite is not introduced as an alternative. Every schema change is delivered as an Alembic migration.

Pydantic validates API payloads and configuration; it is not the domain model.

The code keeps explicit boundaries between the domain model and business rules, application services and use cases, infrastructure and persistence, and API and external interfaces. Abstractions and framework-specific patterns are added only when the current change needs them.

### C4 Level 1 — System Context

```mermaid
flowchart TB
    operator([Operator / Maintainer])
    developer([Developer])
    specductor[SpecDuctor Control Plane]
    client[Client Project Execution Environment]
    github[GitHub]
    registry[Container Registry]

    operator --> specductor
    developer --> specductor
    specductor -->|authorized execution contract| client
    specductor --> github
    specductor --> registry
```

Python governs the **Control Plane** only. Client project execution remains its own contained environment and may use a different language or image.

### C4 Level 2 — Containers

```mermaid
flowchart TB
    subgraph ControlPlane[Control Plane]
        api[FastAPI application]
        services[Application services]
        domain[Domain model]
        persistence[SQLAlchemy 2.x persistence]
        db[(PostgreSQL)]
    end
    operator([Operator]) --> api
    api --> services
    services --> domain
    services --> persistence
    persistence --> db
```

- **FastAPI application:** external HTTP interface and dependency wiring.
- **Application services:** registration and lifecycle use cases; transaction boundaries.
- **Domain model:** plain Python aggregates, entities, and value objects; no ORM or API dependency.
- **SQLAlchemy 2.x persistence:** ORM mappings, repositories, and synchronous sessions.
- **PostgreSQL:** authoritative relational store, migrated by Alembic.

### C4 Level 3 — Components

Component structure is introduced per capability as implementation lands, not up front. For `add-project-registration` it is: a project registration service, a project repository, ORM mappings for Project, Repository, and slug aliases, and a UUIDv7 identifier generator. Level 3 is referenced here; level 4 code structure lives in source and its own change.

## Rationale

- **Domain clarity and delivery speed.** Python with type hints supports an explicit domain model and use cases without a large framework surface.
- **Fit with the approved persistence.** SQLAlchemy 2.x, Psycopg 3, PostgreSQL, and Alembic are mature together and support explicit, synchronous transaction boundaries.
- **Testability.** pytest plus a real PostgreSQL instance (local service, container, or a bundled test server) gives reproducible integration tests without a second backend.
- **Operational simplicity.** A Python service is easy to package into the released platform image and to run under the Docker Compose profile.
- **Tooling maturity.** uv, Ruff, and mypy keep dependency management, linting, formatting, and typing reproducible and fast.

## Alternatives considered

### TypeScript / Node.js

Strong typing and a large ecosystem (Fastify/NestJS, Drizzle/Prisma, Vitest). Rejected because the approved decision favors Python for this Control Plane: the team's preferred domain modeling and test evidence fit Python, and adding a Node runtime for the same service would not reduce operational surface.

### Go

Excellent runtime performance, strong concurrency, and a single binary (chi, pgx, golang-migrate). Rejected because the current change is domain- and persistence-heavy rather than throughput-bound; Go's boilerplate would slow the first increments and the approved decision selects Python.

## Trade-offs

- **Performance.** Python is slower than Go for CPU-bound work. The Control Plane is coordination- and I/O-bound; workers and execution environments can adopt other runtimes.
- **Type safety.** Python typing is gradual. mypy runs in strict mode on the package to keep boundaries honest.
- **Synchronous persistence.** Synchronous sessions simplify transaction reasoning. If a measured concurrency limit appears, async access becomes a recorded decision, not an incidental change.
- **Dependency footprint.** uv and a bundling backend add tooling, but keep environments reproducible.

## Database and migration strategy

- PostgreSQL is the single backend for development, tests, and deployment.
- A schema change is applied only through an Alembic revision committed with the change.
- Migrations are reproducible from an empty database and reversible only when a tested down-migration exists; otherwise recovery is backup-first per `docs/misc/versioning-policy.md`.
- Tests run against a real PostgreSQL instance supplied by `DATABASE_URL`; where no instance is available, a bundled PostgreSQL test server may stand in. It is still PostgreSQL, never SQLite.
- Synchronous SQLAlchemy sessions define transaction boundaries in application services; the domain model never depends on SQLAlchemy.

## Testing and quality standards

- Test-Driven Development: behavior tests are written before or with the implementation and must pass.
- Unit tests cover domain rules; integration tests cover persistence, uniqueness, and lifecycle transitions against PostgreSQL.
- Ruff enforces formatting and lint; mypy enforces static typing.
- Alembic migrations are exercised in tests or a migration check so they remain reproducible.
- A task is complete only with its tests, lint, type check, and database evidence.

## Docker deployment and CI/CD consequences

- The platform image installs the Python package with its runtime dependencies and runs the FastAPI application; the image carries no development tooling or database.
- PostgreSQL runs as a separate service in the Docker Compose profile.
- Pull-request CI installs from the lockfile, runs Ruff, mypy, and pytest against PostgreSQL, and validates migrations.
- Release workflows build the multi-architecture platform images and deployment bundles described by `add-ci-release-distribution`; the Python stack does not change those contracts.

## Control Plane versus client execution environments

The Python stack applies to the Control Plane. A client project's execution environment is defined by its execution-environment profile and constrained by the restricted provisioner; it remains a contained, replaceable runtime and is not required to use Python. This preserves the foundation's replaceability and isolation requirements.

## Consequences

### Positive

- One documented stack with reproducible dependency, lint, type, and test tooling.
- Explicit domain/persistence/API boundaries that fit the foundation and project-registration design.
- Real PostgreSQL verification from the first increment.

### Negative / Trade-offs

- Python's runtime and typing limits are accepted for the Control Plane.
- Synchronous persistence may need a later, measured async decision.
- A test-time PostgreSQL provisioner is required for fully reproducible local tests.

### Follow-ups

- Provide the first Alembic migration with `add-project-registration`.
- Add CI quality gates when the contribution-workflow and release changes land.
- Revisit async persistence only with a demonstrated requirement.
