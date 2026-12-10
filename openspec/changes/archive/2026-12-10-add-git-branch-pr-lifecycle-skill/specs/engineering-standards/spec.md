# Spec Delta

## ADDED Requirements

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
