# Tasks

## 1. Specification reconciliation

- [ ] 1.1 Review the new requirements with maintainers and confirm ownership between `platform-security-governance` and `deployment-and-operations` without duplicating `local-messaging-environment` or execution-containment requirements.
- [ ] 1.2 Perform planning-time dependency validation: confirm the dependency direction is `establish-unprivileged-container-runtime-compatibility` → `add-local-compose-deployment` (the deployment depends on this change), that this change does not depend on local deployment details, and that no cycle exists. Record the manual merge-order gate in both changes and state that OpenSpec provides no supported cross-change dependency metadata.
- [ ] 1.3 Re-run strict OpenSpec validation for this change and the affected canonical specifications after any artifact revision.
- [ ] 1.4 Confirm the platform-wide exception-governance requirement is reviewed for justification, scope, operational consequences, authorized approval, and less-privileged alternatives, and that the downstream deployment plan consumes it without defining a competing exception rule.

## 2. Existing implementation reconciliation

- [ ] 2.1 Record the existing uncommitted compatibility baseline and verify reconciliation preserves images, digests, versions, persistent volumes, and application architecture. The specific corrections remain owned by tasks 2.2–2.10.
- [ ] 2.2 Include `tests/unit/test_docker_runtime_compatibility.py` in version control as part of the change implementation.
- [ ] 2.3 Correct the documentation to distinguish Docker Compose v1 ignored `deploy.resources.limits` behavior, the supported CPU and memory enforcement path, cgroup v2 and systemd user-delegation prerequisites, and actual resource-limit enforcement.
- [ ] 2.4 Strengthen the static compatibility test to enumerate every published port and reject non-loopback or privileged host bindings.
- [ ] 2.5 Audit Makefile targets and supporting scripts for consistent Docker CLI and Compose selection. Document the disposable RabbitMQ volume script's intentional direct Docker CLI use or introduce an explicit Docker CLI variable, and record the chosen disposition in this task.
- [ ] 2.6 Correct stale documentation in `docs/misc/rabbitmq-validation.md` and `docs/misc/hermes-homologation.md`: fix the RabbitMQ network description and ensure references to archived OpenSpec changes do not imply those changes are active.
- [ ] 2.7 Replace wording that presents unverified rootless behavior as established fact with expected, pending, or unverified language.
- [ ] 2.8 Resolve the Compose v1 `--wait` limitation in `compose-up` and `dev-up`, or explicitly identify those targets as Compose v2-only in help and documentation. Record the chosen disposition in this task.
- [ ] 2.9 Audit `Makefile`, `scripts/`, and setup documentation for automatic host-security mutations, including permission changes, group membership changes, daemon configuration changes, ownership changes, and equivalent host-level security changes. Add a static regression guard where appropriate. SpecDuctor must not require host-level administrative privileges or require users to weaken host security to run the platform.
- [ ] 2.10 Validate Docker context and `DOCKER_HOST` documentation in `README.md`, `CONTRIBUTING.md`, and `docs/misc/local-container-services.md` for Docker Compose v1 and v2. Confirm that conventional Docker socket access is documented as root-equivalent, `docker` group membership is not mandatory, and Docker Rootless is not implied to be the only supported execution model.

## 3. Static and configuration validation

- [ ] 3.1 Run `uv run pytest -p no:cacheprovider tests/unit/test_docker_runtime_compatibility.py` after task 2.4 and record that every published local-only service port binds to loopback and uses an unprivileged host port.
- [ ] 3.2 Run the static compatibility test and inspect the service definitions to validate that no platform service or local support service uses privileged mode, a Docker socket mount, unnecessary host capabilities, host networking, host-specific UID/GID injection, or permanent root execution of an application service.
- [ ] 3.3 Run `make compose-config` with the required RabbitMQ values from `.env` or explicit placeholder values, and confirm named volumes, official image entrypoints, the preserved RabbitMQ digest, and service isolation.
- [ ] 3.4 Run `uv run pytest tests/unit -q` and `make lint`. Do not mark this task complete while change-introduced failures remain. Distinguish failures introduced by this change from pre-existing baseline failures with exact command and file evidence; do not bypass, waive, or weaken the quality gate. Record the result explicitly as static and configuration validation only.

## 4. Policy evidence and conformance

- [ ] 4.1 Verify that the runtime profiles, host prerequisites, evidence classification, and compatibility limitations are explicitly defined in the policy and reflected in the downstream deployment requirements; record the policy-to-deployment mapping.
- [ ] 4.2 Verify that no downstream requirement weakens or redefines the policy, and record any gap or approved exception against the platform exception-governance requirement.
- [ ] 4.3 Verify that static, conventional-runtime, rootless-runtime, and Docker Desktop evidence categories remain distinct; unavailable profiles remain pending, failed runtime tests remain distinct from unavailable environments, and no runtime claim is inferred from static or configuration evidence.
- [ ] 4.4 Record policy-level evidence limitations and confirm this change does not claim deployment runtime behavior. Actual deployment runtime evidence remains owned by `add-local-compose-deployment`.

## 5. Dependency and follow-up ownership

- [ ] 5.1 Confirm that this policy change can be completed independently of `add-local-compose-deployment`; implementation-time conformance verification remains owned by the deployment change.
- [ ] 5.2 Confirm that no archived OpenSpec change was modified or reopened by this work.
