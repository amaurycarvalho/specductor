# Documentation Map and Ownership

- Status: Active
- Scope: SpecDuctor project-maintained documentation
- Related: `openspec/config.yaml` (no overrides), `openspec/specs/engineering-standards/spec.md`, `openspec/specs/project-isolation/spec.md`

## Purpose

This map defines the scope, location, and ownership of SpecDuctor documentation so that each document has a single, non-overlapping responsibility. All project-maintained documentation, specifications, configuration descriptions, and examples are written in English and use fictitious, non-sensitive, portable values.

Normative behavior lives in OpenSpec specifications; this map only routes documentation to the correct owner.

## Document ownership

| Document | Location | Single responsibility | Explicitly not responsible for |
| --- | --- | --- | --- |
| Code of Conduct | `CODE_OF_CONDUCT.md` | Community behavior expectations, reporting channels, and enforcement process | Technical contribution workflow, licensing, or security disclosure |
| Security Policy | `SECURITY.md` (planned) | Vulnerability reporting channel, supported versions, disclosure timeline, and security contacts | Threat analysis (`docs/misc/threat-model.md`) or security requirements (`platform-security-governance` spec) |
| License | `LICENSE` | Legal terms for use, modification, and redistribution | Contribution policy or community behavior |
| Changelog | `CHANGELOG.md` (planned) | User-visible changes for each released version, following Keep a Changelog | Design rationale (ADRs), proposals (RFCs), or deployment steps |
| Product requirements | `docs/PRD.md` | One-page product problem, users, value, scope, and success measures | Normative behavior (specs), architecture decisions, or implementation detail |
| Architecture decision records | `docs/adrs/` | Accepted architecture decisions with context, status, consequences, and C4 levels 1-3 | Product intent (PRD), open proposals (RFCs), or code-level (C4 level 4) design |
| Requests for comments | `docs/rfcs/` | PROBE-format proposals for significant, unresolved, or cross-cutting decisions | Accepted decisions (ADRs) or stable behavior (specs) |
| Architecture overview | `docs/misc/architecture.md` (planned) | Narrative summary of accepted architecture that links to ADRs and specifications | New decisions; the overview must not contradict or replace an ADR |
| Deployment guide | `docs/misc/deployment.md` (planned) | Operator runbook for a published release: prerequisites, Compose profile, health signals, external configuration, backup/restore, and upgrade/rollback steps | Configuration reference or release supply-chain policy |
| Configuration reference | `docs/misc/configuration.md` (planned) | Reference for external configuration inputs, scopes, defaults, and secret-by-reference conventions | Deployment procedures or secret values |
| Development guide | `docs/misc/development.md` (planned) | Local development environment, build/test/lint commands, and coding practices | Repository governance rules (CONTRIBUTING developer section) or user contribution guidance |
| Release process | `docs/misc/release-process.md` (planned) | Versioning, packaging, image and bundle publication, traceability evidence, and release checklist | Changelog entries or deployment procedures |
| Contribution guide | `CONTRIBUTING.md` | User and developer contribution workflow, governance rules, and quality gates | Product requirements, architecture decisions, or release runbooks |
| Engineering standards | `openspec/specs/engineering-standards/spec.md` | Normative documentation formats and mandatory engineering practices | Individual documents' content |
| Capability specifications | `openspec/specs/` and change deltas | Normative, testable platform and project behavior | Narrative guidance, examples, or decisions still under proposal |
| Project README | `README.md` | Project identity, discovery links, and entry points for users and developers | Detailed guidance owned by linked documents |
| Threat model | `docs/misc/threat-model.md` | Trust boundaries, threats, and mitigations for privileged and untrusted execution | Security reporting policy or general security requirements |
| Data retention and recovery | `docs/misc/data-retention-and-recovery.md` | Retention classes, backup/recovery objectives, and the recovery exercise | Deployment steps or secret handling |
| GitHub integration permissions | `docs/misc/github-integration-permissions.md` | Minimum GitHub App/token scopes and release-evidence policy | GitHub governance lifecycle (specs) or CI workflow detail |
| Versioning policy | `docs/misc/versioning-policy.md` | Versioning of images, bundles, schema, and configuration plus upgrade/rollback decision | Changelog entries or release execution steps |
| Actor identity contract | `docs/misc/actor-identity.md` | Actor context fields, identification-versus-authorization boundary, and propagation across asynchronous operations | Authentication providers, sessions, or authorization policy evaluation |
| Hermes runtime homologation | `docs/misc/hermes-homologation.md` | Pinned orchestration-runtime version and per-capability verification evidence | Runtime protocol implementation, execution state, or broker configuration |
| RabbitMQ messaging validation | `docs/misc/rabbitmq-validation.md` | Local broker provenance, topology, retry/dead-letter behavior, test commands, and real-broker evidence | Application messaging contracts, execution state, or authorization policy |
| Local container services setup | `docs/misc/local-container-services.md` | Docker Rootless, rootful, and Docker Desktop prerequisites plus step-by-step local configuration, startup, verification, and cleanup of PostgreSQL, RabbitMQ, and the optional Hermes profile | Runtime homologation evidence, broker validation evidence, or application messaging contracts |
| Messaging-backed orchestration | `docs/misc/orchestration-messaging.md` | Application command/event wiring, transaction boundaries, runtime-reference persistence, and the application/transport/runtime responsibility split | Broker topology or real-broker evidence, execution state ownership, or authorization policy |
| Messaging data safety and Inbox retention | `docs/misc/messaging-data-safety.md` | Permitted message fields, minimization, bounded redaction limits, producer responsibilities, special-path idempotency, and Inbox retention | Broker topology, execution lifecycle semantics, or audit record ownership |

## Ownership rules

1. **One primary owner per topic.** A topic is documented in exactly one file; other files link to it instead of restating it.
2. **Decisions versus proposals.** Accepted decisions are ADRs; unresolved or cross-cutting options are RFCs; stable testable behavior is specifications. An RFC becomes an ADR or specification when accepted.
3. **Narrative versus normative.** Guides and maps explain and route; specifications define required behavior. When they differ, the specification controls.
4. **User versus developer guidance.** `README.md` routes to `CONTRIBUTING.md#user` and `CONTRIBUTING.md#developer`; `docs/misc/development.md` covers environment and tooling only.
5. **No secrets or client material.** No document contains secret values, client-project data, or machine-specific paths; examples use fictitious identifiers.
6. **English only.** Every project-maintained document is authored and reviewed in English.

## Non-overlap verification

- Conduct, security, and license are separate root files with distinct audiences: community, vulnerability reporters, and legal consumers.
- Changelog records released user-visible changes; release process records how a release is produced and traced; versioning policy records how versions are chosen. These responsibilities do not repeat each other.
- Architecture decisions (ADRs), the architecture overview, and specifications separate rationale, narrative, and normative behavior.
- Deployment, configuration, and release documents separate runbook, input reference, and supply-chain publication.
- Development guidance (environment and tooling) is distinct from the repository governance rules in `CONTRIBUTING.md`.
