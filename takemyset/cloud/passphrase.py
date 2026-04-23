"""Passphrase validation and Gist description markers for cloud sync.

A passphrase is a short, user-chosen identifier used to locate a Gist by
description instead of by raw Gist ID. See
``openspec/specs/cloud-storage/spec.md`` (Requirement: Passphrase format
validation) for the authoritative rules.
"""

from __future__ import annotations

from typing import Optional

PASSPHRASE_PREFIX = "takemyset:"
MIN_LENGTH = 6


def validate_passphrase(value: str) -> str:
    """Validate a passphrase and return its normalized (lowercased) form.

    Rules:
      * length >= 6
      * ASCII alphanumeric only (``a-z``, ``A-Z``, ``0-9``)
      * must contain at least one letter AND at least one digit

    Raises ``ValueError`` with a human-readable message on any failure.
    """
    if not isinstance(value, str):
        raise ValueError("passphrase must be a string")
    if len(value) < MIN_LENGTH:
        raise ValueError(
            f"passphrase must be at least {MIN_LENGTH} characters long"
        )
    if not all(c.isascii() and c.isalnum() for c in value):
        raise ValueError(
            "passphrase must contain only ASCII letters and digits"
        )
    has_letter = any(c.isalpha() for c in value)
    has_digit = any(c.isdigit() for c in value)
    if not has_letter:
        raise ValueError("passphrase must contain at least one letter")
    if not has_digit:
        raise ValueError("passphrase must contain at least one digit")
    return value.lower()


def build_description_marker(passphrase: str) -> str:
    """Return the Gist description marker for ``passphrase``.

    The passphrase is assumed already validated/normalized.
    """
    return f"{PASSPHRASE_PREFIX}{passphrase}"


def parse_passphrase_from_description(desc: Optional[str]) -> Optional[str]:
    """Extract a passphrase from a Gist description, if present.

    Matching is case-insensitive and prefix-anchored. Returns the passphrase
    (lowercased, up to the first whitespace) or ``None`` when no marker is
    found.
    """
    if not desc:
        return None
    lower = desc.lower()
    if not lower.startswith(PASSPHRASE_PREFIX):
        return None
    remainder = lower[len(PASSPHRASE_PREFIX):]
    # Allow optional trailing free text after whitespace (e.g. "takemyset:x9 — notes")
    token = remainder.split(maxsplit=1)[0] if remainder.strip() else ""
    return token or None
