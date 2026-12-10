# Tasks

## 1. Validation workflow

- [ ] 1.1 Implement pull-request CI that builds, tests, lints, and validates specs; verify it publishes no stable images or bundles.
- [ ] 1.2 Restrict release credentials to the release workflow on `main`; verify a pull-request run cannot publish stable assets.

## 2. Release assets

- [ ] 2.1 Implement `linux/amd64` and `linux/arm64` builds and publish a multi-architecture `ghcr.io/<owner>/specductor` image with a version tag and digest; verify both variants are pullable.
- [ ] 2.2 Assemble and publish the deployment bundle as a distinct release asset; verify it matches the release record.
- [ ] 2.3 Record release traceability linking version, source revision, image digests, and bundle version; verify the record is complete.

## 3. Supply-chain evidence

- [ ] 3.1 Implement maturity-gated provenance, SBOM, vulnerability-scan, and signing evidence in policy order; verify an enabled gate blocks a release without its evidence.

## 4. Validation

- [ ] 4.1 Run a fictitious release end to end and verify validation/publication separation and traceability.
- [ ] 4.2 Run `openspec validate add-ci-release-distribution --strict` and verify the change validates.
