"""Initial published configuration profiles.

The registry ships one published version for each required category so the first
project can register. Seeded versions are ordinary immutable, resolvable profile
versions, not special cases.
"""

from __future__ import annotations

from specductor.application.configuration_profile import ProfileRegistry
from specductor.domain.configuration_profile import (
    ConfigurationProfile,
    ProfileType,
)
from specductor.domain.errors import ProfileVersionAlreadyPublishedError


def initial_profiles() -> tuple[ConfigurationProfile, ...]:
    """Return the published initial version for each required category."""
    return (
        ConfigurationProfile(
            profile_type=ProfileType.SPECIFICATION_FRAMEWORK,
            profile_id="spec-driven-default",
            version=1,
            definition={
                "framework": "spec-driven",
                "spec_root": "openspec",
                "contract_version": "1",
            },
        ),
        ConfigurationProfile(
            profile_type=ProfileType.AGENT_ORCHESTRATOR_RUNTIME,
            profile_id="runtime-default",
            version=1,
            definition={
                "runtime": "default-orchestrator",
                "protocol_version": "1",
                "endpoint_ref": "service://orchestrator",
            },
        ),
        ConfigurationProfile(
            profile_type=ProfileType.EXECUTION_ENVIRONMENT,
            profile_id="sandbox-default",
            version=1,
            definition={
                "image": "specductor/execution-environment:sandbox",
                "mount_policy_ref": "policy://mounts/default",
                "egress_policy_ref": "policy://egress/deny-all",
                "cpu_limit": "2",
                "memory_limit": "4Gi",
            },
        ),
        ConfigurationProfile(
            profile_type=ProfileType.AUTHORIZATION_POLICY,
            profile_id="standard-approval",
            version=1,
            definition={
                "policy_ref": "policy://approval/standard",
                "approval_required": True,
                "capability_set_ref": "policy://capabilities/default",
            },
        ),
    )


def ensure_initial_profiles(registry: ProfileRegistry) -> tuple[ConfigurationProfile, ...]:
    """Publish the initial profiles, leaving already-published versions intact."""
    resolved: list[ConfigurationProfile] = []
    for profile in initial_profiles():
        try:
            resolved.append(registry.publish(profile))
        except ProfileVersionAlreadyPublishedError:
            stored = registry.get(profile.profile_type, profile.profile_id, profile.version)
            if stored is None:
                raise
            resolved.append(stored)
    return tuple(resolved)
