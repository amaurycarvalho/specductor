# engineering-standards Specification

## Purpose

Defines how SpecDuctor documents and practices engineering so that product intent, architecture decisions, change proposals, and quality practices stay consistent, traceable, and reviewable.

## Requirements

### Requirement: Documentation locations

The project SHALL store the product requirements document at `docs/PRD.md`, architecture decision records under `docs/adrs/`, requests for comments under `docs/rfcs/`, and other relevant documents under `docs/misc/`. Documents SHALL NOT be duplicated across these locations.

#### Scenario: Adding a new engineering document

- **WHEN** an author creates a product, architecture, proposal, or miscellaneous document
- **THEN** the author places it in the matching `docs/` location and does not duplicate it elsewhere

### Requirement: One-page PRD format

The product requirements document SHALL use the Lenny's Template 1-Pager structure and SHALL fit on a single page covering the problem, target users, value proposition, scope, and success measures.

#### Scenario: Updating the PRD

- **WHEN** product scope or intent changes
- **THEN** `docs/PRD.md` is updated within the 1-Pager sections rather than expanded into a long-form document

### Requirement: ADR uses the C4 Model

Each architecture decision record SHALL record its context, decision, status, and consequences using the C4 Model. It SHALL map only C4 levels 1 through 3 and SHALL reference level 3 rather than expanding level 4 code diagrams.

#### Scenario: Writing an architecture decision

- **WHEN** an author records an architecture decision as an ADR
- **THEN** the ADR contains C4 levels 1-3 context and links to the level 3 component view instead of including level 4 detail

### Requirement: RFC uses the PROBE format

Each request for comments SHALL follow the PROBE structure: Problem, Root Cause, Options, Better Solution, and Evaluations.

#### Scenario: Proposing a significant change

- **WHEN** an author proposes a significant or cross-cutting change as an RFC
- **THEN** the RFC contains Problem, Root Cause, Options, Better Solution, and Evaluations sections

### Requirement: Domain-Driven Design

Engineering work SHALL apply Domain-Driven Design, using an explicit domain model, ubiquitous language, and bounded contexts to define ownership boundaries before implementation.

#### Scenario: Introducing a new domain concern

- **WHEN** a change introduces a new domain concept or boundary
- **THEN** its design identifies the bounded context, ubiquitous language, and ownership before code is written

### Requirement: System Design

Each non-trivial change SHALL document a System Design covering components, responsibilities, data flow, interfaces, and failure behavior before implementation.

#### Scenario: Designing a non-trivial change

- **WHEN** a change affects multiple components or introduces a new interface
- **THEN** its design describes components, data flow, interfaces, and failure behavior

### Requirement: Test-Driven Development

Implementation SHALL follow Test-Driven Development, adding or updating automated tests before or alongside the behavior they verify, and every change SHALL keep the test suite passing.

#### Scenario: Implementing behavior

- **WHEN** a change adds or modifies behavior
- **THEN** the change includes automated tests that verify that behavior and pass in the required quality gate

### Requirement: Security by Design

Engineering work SHALL apply Security by Design using Shift Left and Shift Right. Security requirements and threat analysis SHALL be considered during design, and security verification SHALL continue through delivery and operation.

#### Scenario: Reviewing a design

- **WHEN** a change introduces a new trust boundary or credential flow
- **THEN** the design records its threat analysis and the delivery gates include the corresponding security verification

### Requirement: Spec-Driven Development

All behavior changes SHALL be driven by validated specifications and SHALL keep unmerged behavior in change deltas until the change is merged into main.

#### Scenario: Starting implementation

- **WHEN** a developer begins a behavior change
- **THEN** a validated specification exists for the change and `openspec/specs/` is not modified for unmerged work

### Requirement: Quality Gates

The project SHALL define quality gates for every change, including passing tests, specification validation, security checks, and required review, and SHALL block merge until the gates pass.

#### Scenario: Merging a change

- **WHEN** a pull request is ready to merge
- **THEN** all configured quality gates pass before the merge is allowed

### Requirement: Evals

Agent and automation behavior SHALL be evaluated with explicit evals that define scenarios, expected outcomes, and regression baselines before the behavior is relied upon.

#### Scenario: Adding agent behavior

- **WHEN** a change adds or changes agent or automation behavior
- **THEN** the change includes evals covering the expected outcomes and regression cases

### Requirement: Human-in-the-Loop

Governed or high-impact automated actions SHALL require a Human-in-the-Loop decision recorded as approval or rejection before the action takes effect.

#### Scenario: Approving a high-impact action

- **WHEN** an automated action is classified as high-impact or governed
- **THEN** the action waits for a recorded human decision before proceeding

### Requirement: Skills creation and use

The project SHALL capture reusable engineering procedures as Skills and SHALL use existing Skills, rather than re-deriving workflows manually, when a matching Skill exists.

#### Scenario: Repeating a workflow

- **WHEN** a contributor performs a workflow that a Skill already captures
- **THEN** the contributor uses that Skill, and recurring uncaptured workflows are proposed as new Skills

### Requirement: Single portable shared Skill

A Skill used by more than one agent platform SHALL be maintained as one portable copy at `.agents/skills/<skill-name>/SKILL.md` and SHALL NOT be duplicated across platform-specific directories unless a demonstrated technical incompatibility requires it.

#### Scenario: Adding a shared Skill

- **WHEN** a contributor adds a Skill intended for both Codex and OpenCode
- **THEN** the Skill exists once under `.agents/skills/` and is not copied into platform-specific skill directories

#### Scenario: Documenting a platform incompatibility

- **WHEN** a concrete incompatibility prevents sharing one Skill copy
- **THEN** the incompatibility is demonstrated and recorded before a platform-specific implementation is introduced

### Requirement: Shared Skill discovery metadata

A shared Skill SHALL declare YAML frontmatter with a `name` and a `description` that states when the agent should load the Skill and is suitable for automatic skill discovery.

#### Scenario: Discovering a shared Skill

- **WHEN** an agent platform discovers shared Skills
- **THEN** the Skill's frontmatter identifies it by `name` and its `description` communicates the situations that require loading it

### Requirement: Verified platform compatibility

Compatibility of a shared Skill with an agent platform SHALL be verified using the repository's supported versions or available local tooling, and any version-specific limitation SHALL be documented rather than assumed.

#### Scenario: Verifying shared Skill support

- **WHEN** a shared Skill is introduced or changed
- **THEN** its discovery by each supported agent platform is verified or the unverified status and any limitation are recorded
