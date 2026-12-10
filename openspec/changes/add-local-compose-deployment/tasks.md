# Tasks

## 1. Deployment assets

- [ ] 1.1 Author the Docker Compose profile with control-plane, provisioner, PostgreSQL, named volumes, and documented networks; verify a clean start from the bundle without cloning source.
- [ ] 1.2 Author the deployment-bundle configuration template and compatibility metadata (platform version, bundle version, schema versions, configuration schema version); verify the metadata matches the release record.
- [ ] 1.3 Implement external configuration and secret-reference loading; verify no secret value or environment-specific path is required in image or bundle.

## 2. Operations

- [ ] 2.1 Implement health signals for platform and dependencies; verify a dependency outage surfaces a degraded state without secret values.
- [ ] 2.2 Implement observability for execution status and failures; verify logs and metrics expose references, not secret values.
- [ ] 2.3 Document and test backup, restore, upgrade, and rollback following `docs/misc/versioning-policy.md`; verify authoritative state is recovered.

## 3. Validation

- [ ] 3.1 Validate the same release in two configurations without rebuilding the image; verify each uses its own external configuration.
- [ ] 3.2 Run `openspec validate add-local-compose-deployment --strict` and verify the change validates.
