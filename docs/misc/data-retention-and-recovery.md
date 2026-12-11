# Data Retention and Recovery

- Status: Proposed (objectives require validation by a recovery exercise)
- Scope: Platform state, audit records, logs, artifacts, and temporary execution data
- Related: `openspec/specs/deployment-and-operations/spec.md`, `openspec/specs/platform-security-governance/spec.md`, `docs/misc/versioning-policy.md`

## Purpose

This document defines retention classes and backup/recovery objectives for SpecDuctor data. It separates authoritative state, which must be recoverable, from disposable data, which must be cleaned up rather than restored. Objectives are proposals until the recovery exercise below passes.

## Retention classes

| Class | Examples | Authoritative? | Backup | Retention (proposed) | Recovery objective (proposed) |
| --- | --- | --- | --- | --- | --- |
| Platform state | Project metadata, repository relationships, policy references, lifecycle transitions, authorizations, approvals, execution records, audit indexes | Yes | Required, encrypted, off the execution volume | Retained for the life of the project; deletion only through an authorized project removal | RPO ≤ 24h, RTO ≤ 4h |
| Audit records | Authorization decisions, lifecycle transitions, approval outcomes, execution identity, security evidence references | Yes | Required with platform state | Retained at least as long as the project record; never restored from temporary data | RPO ≤ 24h, RTO ≤ 8h |
| Retained logs | Execution and platform logs selected for evidence | Yes, when referenced by audit or an execution record | Included with retained evidence | Per project policy; default 90 days | Restore with the execution record reference; RTO ≤ 8h |
| Retained artifacts | Build outputs, reports, and evidence referenced by an execution record | Yes, when referenced | Included with retained evidence | Per project policy; default 30 days after session end | Restore with the execution record reference |
| Inbox replay-protection records | Processed message identities used to suppress duplicate business effects | No; delivery-protection state only | Not required independently; rebuilt only from surviving delivery behavior | Default 30 days, never shorter than 24 hours; cleanup removes records only after the configured window | Not restored as authoritative evidence; execution and audit records remain authoritative |
| Temporary execution data | Workspaces, worktrees, transient containers, caches, scratch files, non-retained logs | No | Not backed up | Deleted when the session ends or is abandoned | Not restored; recreated on demand |

Authoritative data is platform state, audit records, and any log or artifact referenced by an execution or audit record. Disposable data is everything else in the temporary class. A backup is valid only if it restores authoritative data; restoring disposable data is never required.

## Backup expectations

- Backups cover persistent platform state and authoritative audit, log, and artifact references.
- Backups are encrypted, stored outside temporary execution volumes, and verified by a periodic restore test.
- The backup record states the platform version, database schema version, configuration schema version, and deployment-bundle version captured, so a restore uses a compatible release (see `docs/misc/versioning-policy.md`).
- Secret values are not stored in backups as plaintext; secrets remain in the external secret source and are re-resolved after restore.

## Cleanup expectations

- On normal completion, failure, cancellation, or interruption, the platform removes temporary workspaces, worktrees, caches, and non-retained logs for that session.
- Inbox cleanup removes only replay-protection records older than the configured retention window. It never removes execution, approval, audit, Outbox, or evidence records.
- Interrupted executions preserve their audit and execution record references so an authorized operator can decide to recover, clean up, or retry.
- Cleanup is idempotent and audited; an incomplete cleanup is recorded as a recoverable incident.

## Proposed recovery exercise

The exercise validates that authoritative data is recoverable and disposable data is correctly excluded.

### Setup

1. Register two fictitious projects with separate repositories, executions, logs, and artifacts.
2. Produce authoritative records: a lifecycle transition, an approval decision, an execution record with a referenced log and artifact, and an audit entry.
3. Produce disposable data: workspaces, worktrees, caches, transient containers, and non-retained logs.
4. Take a backup and record the platform, schema, configuration, and bundle versions.

### Steps

1. Simulate loss of the platform volume and remove all temporary data.
2. Restore the backup into a compatible platform release.
3. Verify authoritative recovery:
   - both projects and their repository relationships are present;
   - the lifecycle transition, approval decision, execution record, audit entry, and referenced log and artifact are present and linked;
   - no secret value appears in restored configuration or logs.
4. Verify disposable behavior:
   - workspaces, worktrees, caches, transient containers, and non-retained logs are absent and are not expected to be restored;
   - a new execution recreates fresh workspace and worktree state on demand.
5. Deliver an interruption test: stop an execution mid-run, confirm the interruption and recoverable state are recorded, then confirm the operator can clean up or retry.

### Pass criteria

- Authoritative data is fully recovered within the stated RTO and consistent with the backup's RPO.
- No disposable data is treated as authoritative or required for recovery.
- No secret value is exposed by the restore.
- Each object is classified as authoritative or disposable, and the classification matches the table above.

## Validation status

This document remains **Proposed** until the recovery exercise passes for the local Docker Compose profile and records its results. The exercise outcome is the evidence referenced by the `deployment-and-operations` recovery requirement.
