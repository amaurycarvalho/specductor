"""Canonical identifier generation."""

from uuid import UUID

from uuid6 import uuid7


def new_uuid7() -> UUID:
    """Return a new time-ordered UUIDv7 canonical identifier."""
    return uuid7()
