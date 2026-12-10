# Versioning and Compatibility Policy

- Status: Active
- Scope: Platform images, execution-environment images, deployment bundles, database schema, and configuration
- Related: `openspec/specs/release-distribution/spec.md`, `openspec/specs/deployment-and-operations/spec.md`, `openspec/specs/repository-governance/spec.md`

## Purpose

This policy defines how SpecDuctor versions each release asset and how versions are checked for compatibility. It keeps a published release reproducible and makes upgrade and rollback decisions explicit. Release versions follow Semantic Versioning, as required by `repository-governance`.

## Versioned assets

| Asset | Version scheme | Canonical reference | Notes |
| --- | --- | --- | --- |
| Platform images | Semantic Versioning, aligned with the platform release version | `ghcr.io/<owner>/specductor:<major>.<minor>.<patch>` plus its image digest | `latest`, `stable`, and development tags are convenience pointers only; a version tag and digest form the reproducible deployment reference |
| Execution-environment images | Semantic Versioning, independent of the platform release | `<image>:<major>.<minor>.<patch>` plus its image digest | The platform records the digest in each execution contract; execution-environment majors do not force a platform major |
| Deployment bundles | Semantic Versioning, aligned with the platform release it deploys | Bundle version `major.minor.patch` recorded with the matching platform image digest | A bundle contains the Compose files and configuration templates for one supported platform release |
| Database schema | Monotonic integer schema version applied through ordered migrations | Schema version reported by the running platform | Schema version progresses forward; rollback restores from backup unless a tested down-migration exists |
| Configuration | Schema version `major.minor` with a documented compatibility window | Configuration schema version declared by each deployment | Configuration is external and never baked into images or bundles |

## Compatibility rules

1. **Platform release.** The platform version is the unit a user selects. Every release records the platform image digest, the compatible deployment-bundle version, the supported database schema versions, and the supported configuration schema version.
2. **Database schema.** A platform minor release may add backward-compatible schema changes applied by forward migrations. A breaking schema change requires a platform major release and a documented migration or restore path.
3. **Configuration.** Adding an optional configuration key is a minor change. Removing, renaming, or changing the meaning of a key is a major change and requires a deprecation note in the changelog and deployment guide. Unknown keys are rejected unless explicitly marked forward-compatible.
4. **Execution-environment images.** An execution-environment image declares the platform contract version it targets. The platform refuses to run an image whose declared contract major is incompatible with the platform.
5. **Deployment bundles.** A bundle declares the platform release and configuration schema it targets. A bundle and platform image are compatible only when their recorded versions match the release record.
6. **Pointers.** `latest` and `stable` may move; version tags and digests must not. Deployment guidance must reference a version tag and digest, not only a pointer.

## Upgrade and rollback decision record

### Decision

Upgrades are explicit and versioned, and rollback is backup-first. An operator upgrades by selecting a target platform release, applying its ordered schema migrations, and applying the matching deployment bundle and configuration schema version. Rollback restores the last verified backup and redeploys the previously running platform version and bundle unless a tested down-migration is published for that specific upgrade.

### Context

SpecDuctor distinguishes persistent platform state from temporary execution data. A database schema change can make older platform versions unable to read updated state, while temporary workspaces and caches can be discarded and recreated. The decision must protect persistent project, governance, execution, and audit state without pretending that temporary data is authoritative.

### Options considered

1. **Automatic in-place upgrade with automatic rollback.** Fast for operators, but unsafe when a rollback would require an unverified down-migration on persistent audit state.
2. **Backup-first, operator-driven upgrade with documented rollback.** Requires an operator action but keeps a verified restore point and works the same way across local and remote profiles. Chosen.
3. **No rollback support; forward-only releases.** Simple, but unacceptable for a platform that owns audit and governance state.

### Consequences

- Every release publishes a compatibility record (platform version, image digest, bundle version, schema versions, configuration schema version).
- The deployment guide must document a backup step before migrations and a restore-based rollback step.
- Down-migrations are optional and may only be relied upon when explicitly published and tested for a given upgrade.
- Temporary workspaces, worktrees, caches, and non-retained logs are not restored; they are cleaned up after a successful upgrade or rollback.
- An upgrade or rollback that fails leaves persistent state consistent with one known version; a partially applied schema migration is treated as an incident and resolved by restore.

### Upgrade sequence

1. Record the current platform version, bundle version, schema version, configuration schema version, and latest verified backup.
2. Take a fresh backup of persistent state.
3. Select the target release and confirm the compatibility record covers the current schema and configuration versions.
4. Apply the target deployment bundle and configuration schema version.
5. Apply ordered forward migrations.
6. Start the target platform image, verify health signals, and confirm the reported schema and configuration versions.

### Rollback sequence

1. Stop the platform.
2. Restore the last verified backup of persistent state.
3. Redeploy the previously running platform image digest and deployment bundle.
4. Start the platform and verify health signals and the restored schema version.
5. Discard temporary workspaces, worktrees, caches, and non-retained logs; no temporary data is treated as authoritative.

## Verification

- The release record links the platform image digest and deployment-bundle version to the release version and source revision.
- The deployment guide contains the backup-first upgrade and restore-based rollback steps above.
- `release-distribution` and `deployment-and-operations` specifications supply the normative requirements this policy implements.
