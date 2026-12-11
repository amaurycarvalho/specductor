"""Bounded redaction for platform messages, events, audit metadata, and diagnostics.

Key-based redaction is the primary sensitive-field control. A small, bounded set
of value patterns provides a secondary defense for common credential forms. This
is not comprehensive secret detection: producers remain responsible for not
placing secrets in payloads, metadata, or diagnostic text.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import cast

REDACTED = "[REDACTED]"
MAX_REDACTION_DEPTH = 16

_SENSITIVE_KEY = re.compile(
    r"(password|passwd|secret|token|credential|api[_-]?key|private[_-]?key"
    r"|access[_-]?key|client[_-]?secret|bearer)",
    re.IGNORECASE,
)

_SENSITIVE_VALUE_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{20,}"),
    re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@"),
    re.compile(
        r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|client[_-]?secret)"
        r"\s*[:=]\s*[^\s,;]{4,}"
    ),
)


def is_sensitive_key(key: object) -> bool:
    """Return whether a field name is a known sensitive field."""
    return _SENSITIVE_KEY.search(str(key)) is not None


def contains_sensitive_key(value: object) -> bool:
    """Return whether a nested value contains a known sensitive field name."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if is_sensitive_key(key) or contains_sensitive_key(item):
                return True
        return False
    if isinstance(value, (list, tuple)):
        return any(contains_sensitive_key(item) for item in value)
    return False


def contains_sensitive_value(value: object) -> bool:
    """Return whether a value matches one of the bounded credential patterns."""
    if isinstance(value, str):
        return any(pattern.search(value) is not None for pattern in _SENSITIVE_VALUE_PATTERNS)
    if isinstance(value, Mapping):
        return any(contains_sensitive_value(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(contains_sensitive_value(item) for item in value)
    return False


def redact_text(value: str) -> str:
    """Return redacted text when it matches a bounded sensitive-value pattern."""
    return REDACTED if contains_sensitive_value(value) else value


def redact_value(value: object, *, _depth: int = 0) -> object:
    """Return a recursively redacted copy of structured data."""
    if _depth > MAX_REDACTION_DEPTH:
        return REDACTED
    if isinstance(value, Mapping):
        redacted: dict[str, object] = {}
        for key, item in value.items():
            text_key = str(key)
            redacted[text_key] = (
                REDACTED if is_sensitive_key(text_key) else redact_value(item, _depth=_depth + 1)
            )
        return redacted
    if isinstance(value, (list, tuple)):
        return [redact_value(item, _depth=_depth + 1) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def redact_metadata(metadata: Mapping[str, object]) -> dict[str, object]:
    """Return a redacted copy of structured metadata."""
    return cast("dict[str, object]", redact_value(metadata))
