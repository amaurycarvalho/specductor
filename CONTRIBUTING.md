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

Run `make quality-gate` before opening a pull request. Integration tests use PostgreSQL: when `TEST_DATABASE_URL` is set they connect to that server, otherwise a bundled test server is started automatically.

### Pull-request checklist

- [ ] The change is linked to an issue and uses a dedicated worktree.
- [ ] The pull-request title and commits follow Conventional Commits.
- [ ] Required CI checks pass.
- [ ] Tests and documentation for the change are included.
- [ ] No secrets, client-project data, or machine-specific paths are committed.
- [ ] Unmerged behavior remains in change deltas; `openspec/specs/` is unchanged until merge.

## Need help?

If you run into an issue while contributing, open an issue in the project repository and describe what you were trying to do. Maintainers will help you find the right contribution path.
