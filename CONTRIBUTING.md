# Contributing to SpecDuctor

We welcome contributions from everyone: users who report problems or improve documentation, and developers who change the platform.

This guide has two sections. [User](#user) explains non-code contributions. [Developer](#developer) explains the engineering workflow and the repository rules every change must follow.

## User

Users do not need to write code to help SpecDuctor.

- Report bugs and request features by opening an issue. Prefix the issue title with one of: `[Feature]`, `[Bug]`, `[Improvement]`, `[Question]`, `[Discussion]`, or `[Task]`.
- Improve documentation by proposing corrections or additions through an issue or pull request.
- Share a use case or ask an open-ended question in a discussion.
- Do not include credentials, client-project data, or machine-specific paths in issues, examples, logs, or screenshots.

User-facing changes follow the same review path as code: open a pull request against `main`, wait for the required CI checks and review, and let the maintainers squash-merge it.

## Developer

Developer contributions follow the project's repository governance. The rules below are normative.

### Issue and worktree workflow

1. Choose or open an issue that describes the work.
2. Create a dedicated Git worktree for that issue. Do not reuse a worktree for a different issue.
3. Create a branch for the issue and open a pull request against `main`.

Example:

```bash
git worktree add ../specductor-issue-123 -b feature/issue-123
```

Use a branch prefix that matches the Conventional Commits type, such as `feature/`, `fix/`, `docs/`, `refactor/`, `test/`, or `chore/`.

### Branch protection

`main` is protected:

- History is linear; merge commits are rejected.
- Direct pushes are rejected; every change requires a pull request.
- Required CI checks must pass before merge.
- Only squash merges are allowed.

### Agent branch and pull-request lifecycle Skill

Agents using Codex or OpenCode must load and follow the shared `git-branch-pr-lifecycle` Skill (`.agents/skills/git-branch-pr-lifecycle/SKILL.md`) whenever its invocation policy applies. The Skill encodes how to create branches, prepare and update pull requests, synchronize published branches, complete a Squash and Merge, and review other open pull requests without producing history divergence.

Loading the Skill is mandatory when:

- creating a new working branch for an OpenSpec change or an independent development task;
- preparing a branch for pull-request creation or updating an existing pull request;
- rebasing or otherwise synchronizing a working branch with `origin/main`;
- diagnosing branch divergence, duplicated commits, stale ancestry, or conflicts associated with Squash and Merge;
- completing a pull-request merge and preparing the next development task;
- reviewing the impact of a merged pull request on other open pull requests;
- recovering from a branch that contains commits whose changes were already incorporated into `main` through squash merging.

The Skill is not required for ordinary Git operations during implementation, such as inspecting files, checking diffs, staging changes, or committing work, unless one of the situations above applies. Explicit user instructions take precedence over automatic invocation; when they conflict with this policy, the agent must explain the implications rather than silently override either.

The formal policy is recorded in [ADR-0003](docs/adrs/0003-git-branch-pr-lifecycle.md). The Skill is shared by Codex and OpenCode: do not copy it into `.codex/skills/`, `.opencode/skills/`, or another platform-specific directory, and do not let platform copies diverge without a demonstrated incompatibility recorded in the ADR.

### Commits and pull requests

- Commit messages and pull-request titles follow [Conventional Commits](https://www.conventionalcommits.org/).
- The pull-request title becomes the squash commit message, so it must be a valid Conventional Commit.
- Credit human coauthors only with `Co-authored-by:` trailers.
- Credit tools or agents that assisted the work with `Assisted-by:` trailers, never `Co-authored-by:`.

Example pull-request title:

```text
feat: add repository governance specification
```

### Versioning and changelog

- Releases use [Semantic Versioning](https://semver.org/).
- The changelog follows [Keep a Changelog](https://keepachangelog.com/).
- Document user-visible changes in the changelog before publishing a release.
- An incompatible change increments the major version.

### Specification-driven changes

- SpecDuctor uses OpenSpec. Create or update the change artifacts (proposal, specs, design, tasks) before implementation.
- Keep behavior under change in `openspec/changes/<change>/specs/` deltas until the change is merged.
- Do not edit `openspec/specs/` for unmerged work. `openspec/specs/` must reflect exclusively behavior already merged into `main`.
- A deterministic post-merge workflow synchronizes merged deltas into `openspec/specs/` after the pull request is squash-merged into `main`. Synchronization must not run before merge or derive main specifications from unmerged branches.

### Implementation quality

- Include the tests and documentation that each change calls for.
- Keep execution workloads non-root and project-scoped, following the project's security requirements.
- Use only fictitious project identifiers and non-sensitive portable values in examples.
- Run the project's validation commands before opening a pull request: `make quality-gate` for lint and tests, and `openspec validate <change> --strict` for the change you are implementing.

### Makefile targets

The repository provides a `Makefile` with the standard development commands. Run `make` or `make help` to list the available targets.

| Target | Runs | Purpose |
| --- | --- | --- |
| `make lint` | `ruff format --check`, `ruff check`, `mypy` | Verify formatting, lint, and static typing. |
| `make test` | `pytest` | Run the full test suite, including PostgreSQL-backed integration tests. |
| `make build` | `uv build` | Build the source distribution and wheel into `dist/`. |
| `make quality-gate` | `lint` then `test` | Run the required pre-merge checks. |
| `make migrate` | `alembic upgrade head` | Apply all database migrations. |
| `make revision m="..."` | `alembic revision --autogenerate` | Create a migration from model changes; review it before committing. |
| `make downgrade` | `alembic downgrade -1` | Revert the most recent migration. |
| `make migration-check` | `alembic upgrade head`, `alembic check` | Apply migrations and detect schema drift. |

Run `make quality-gate` before opening a pull request. Integration tests use PostgreSQL: when `TEST_DATABASE_URL` is set they connect to that server, otherwise a bundled test server is started automatically.

Database targets read `DATABASE_URL` from the shell (see `.env.example`) and should run against a local or disposable database. Export it before running host migration targets; the Makefile does not load `.env` for them. `make migration-check` upgrades to head and then compares the live schema with the SQLAlchemy metadata, so it needs an empty or already-migrated database. Integration tests already apply migrations to a clean PostgreSQL database, so schema changes stay verified in the normal gate.

#### Docker Compose targets

The repository Compose file currently defines `postgres` and `rabbitmq`, plus the optional `hermes` profile. The full application stack (`control-plane`, `orchestrator`, and `provisioner`) remains owned by `add-local-compose-deployment`. These targets wrap `docker compose`; commands marked with `s=<service>` accept an optional service filter.

These targets use the Docker daemon selected by the current user's Docker CLI and daemon configuration. They do not call `sudo`, do not require `docker` group membership, and do not hard-code a socket path. On Linux, prefer Docker Rootless; with Docker Compose v1.29.2, export `DOCKER_HOST` because Compose v1 does not reliably follow Docker CLI contexts. Docker Compose v1.29.2 also does not support `up --wait`; use `make messaging-up` and `make hermes-up` for those services.

For rootless, rootful, and Docker Desktop prerequisites plus step-by-step configuration and verification of PostgreSQL, RabbitMQ, and Hermes, see [Local Container Services Setup](docs/misc/local-container-services.md).

| Target | Runs | Purpose |
| --- | --- | --- |
| `make compose-pull` | `docker compose pull` | Pull the pinned service images. |
| `make compose-build` | `docker compose build` | Build service images locally when a build or override exists. |
| `make compose-up` | `docker compose up -d --wait` | Start the stack and wait for health checks. |
| `make compose-down` | `docker compose down` | Stop the stack while keeping volumes. |
| `make compose-reset` | `docker compose down -v` | Delete the stack and its volumes; requires `CONFIRM=1`. |
| `make compose-ps` | `docker compose ps` | Show stack status. |
| `make compose-logs` | `docker compose logs -f --tail=200` | Follow logs; optional `s=<service>`. |
| `make compose-config` | `docker compose config` | Validate and print the resolved configuration. |
| `make compose-restart` | `docker compose restart` | Restart services; optional `s=<service>`. |
| `make compose-shell` | `docker compose exec <service> sh` | Open a shell; requires `s=<service>`. |
| `make compose-exec` | `docker compose exec <service> sh -c ...` | Run a command; requires `s=<service>` and `c="<cmd>"`. |
| `make db-shell` | `docker compose exec postgres psql` | Open psql in the `postgres` service. |
| `make compose-migrate` | `docker compose run --rm control-plane alembic upgrade head` | Run migrations in a one-off `control-plane` container. |
| `make dev-up` | `compose-pull`, then `compose-up` | Pull images and start the full stack. |

`make compose-migrate` assumes the `control-plane` image includes the Alembic entrypoint. If it does not, run `make migrate` on the host with `DATABASE_URL` pointing at the Compose PostgreSQL service instead. `make compose-reset` is destructive because it deletes the platform and broker volumes.

### Pull-request checklist

- [ ] The change is linked to an issue and uses a dedicated worktree.
- [ ] The pull-request title and commits follow Conventional Commits.
- [ ] Required CI checks pass.
- [ ] Tests and documentation for the change are included.
- [ ] No secrets, client-project data, or machine-specific paths are committed.
- [ ] Unmerged behavior remains in change deltas; `openspec/specs/` is unchanged until merge.

## Need help?

If you run into an issue while contributing, open an issue in the project repository and describe what you were trying to do. Maintainers will help you find the right contribution path.
