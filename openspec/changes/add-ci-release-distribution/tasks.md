# Tasks

## 1. Validation workflows

- [ ] 1.1 Implement pull-request CI that builds, tests, lints, and validates specs; verify it publishes no stable images or bundles.
- [ ] 1.2 Implement main-branch integration validation without stable publication; verify an integration run cannot mint a release.
- [ ] 1.3 Restrict release credentials to the release workflow on `main`; verify a pull-request or integration run cannot publish stable assets.

## 2. Release assets

- [ ] 2.1 Implement `linux/amd64` and `linux/arm64` builds and publish a multi-architecture `ghcr.io/<owner>/specductor` image with a version tag and digest; verify both variants are pullable.
- [ ] 2.2 Build and publish versioned execution images with their own digests and declared platform-contract version; verify they are distinct from the platform image.
- [ ] 2.3 Assemble and publish the deployment bundle as a distinct release asset; verify it matches the release record.
- [ ] 2.4 Record release traceability linking version, source revision, platform and execution image digests, and bundle version; verify the record is complete.
- [ ] 2.5 Verify Windows and macOS use a compatible Linux-container runtime and that no native platform image is required.
- [ ] 2.6 Publish the deployment bundle with a compatible, version-pinned RabbitMQ image or configuration and PostgreSQL service; verify RabbitMQ is not embedded in the platform image and no custom broker image is required by default.
- [ ] 2.7 Record required PostgreSQL and RabbitMQ versions in the release traceability record and document platform-to-broker compatibility; verify the release record is complete.

## 3. Supply-chain evidence and reproducibility

- [ ] 3.1 Implement maturity-gated build provenance, SBOM, vulnerability-scan, and signing evidence in policy order, with signing only where supported; verify an enabled gate blocks a release without its evidence.
- [ ] 3.2 Verify a rebuild from the same version tag and source revision yields the same image digests and bundle version.

## 4. Validation

- [ ] 4.1 Run a fictitious release end to end and verify workflow separation, the three deliverables, and traceability.
- [ ] 4.2 Run `openspec validate add-ci-release-distribution --strict` and verify the change validates.
