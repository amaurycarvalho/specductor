# SpecDuctor

Orchestrate the execution of independent software projects (ASF) through structured specifications (SDD), AI agents, engineering workflows, governance, and verifiable delivery processes.

SpecDuctor is an independent, multi-project, specification-driven software execution platform. It separates a Control Plane that owns governance and persistent state from Execution Plane workloads that run project work in isolated environments.

The platform is at its foundation stage. Runnable release assets will be published through the release-distribution capability as implementation lands.

[![Spec-Driven Development](https://img.shields.io/badge/SDD-OpenSpec-yellow)](openspec/specs/spec-driven-execution/spec.md)

## Documentation

- [Product Requirements (1-Pager)](docs/PRD.md)
- [Specifications](openspec/specs/)
- [Architecture Decision Records](docs/adrs/)
- [Requests for Comments](docs/rfcs/)
- [Local Container Services Setup](docs/misc/local-container-services.md)

## User

If you want to download, install, use, or contribute to SpecDuctor without developing the platform:

1. Download a published release together with its matching deployment bundle.
2. Install a Linux container runtime with Docker Compose support: Docker Rootless or Docker Engine on Linux, or Docker Desktop on Windows and macOS. The local service assets do not require host root, `sudo`, `docker` group membership, or privileged containers, and they do not mount the Docker socket or use host-specific UID/GID values.
3. Configure the deployment through external configuration; do not edit release images or bundles to add secrets, client-project settings, or machine-specific paths.
4. Start the documented Docker Compose profile and follow the operational and compatibility guidance shipped with the release.

You can also contribute as a user by reporting bugs, requesting features, improving documentation, or sharing use cases. For those contributions, read the [User section of CONTRIBUTING.md](CONTRIBUTING.md#user).

## Developer

If you want to develop or change the SpecDuctor platform, read the [Developer section of CONTRIBUTING.md](CONTRIBUTING.md#developer) first. It covers the issue-and-worktree workflow, branch protection, commit and versioning conventions, post-merge specification synchronization, and the project's contribution standards.
