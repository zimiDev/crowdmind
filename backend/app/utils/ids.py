"""Identifier validation and path containment.

Route handlers accept only the formats our own generators produce. Service-level
path helpers additionally require a single safe path segment that stays inside
its base directory, so a missed route check cannot escape ``uploads/``.
"""

import os
import re

_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"

ID_PATTERNS = {
    "project": re.compile(r"proj_[0-9a-f]{12}"),
    "simulation": re.compile(r"sim_[0-9a-f]{12}"),
    "report": re.compile(r"report_[0-9a-f]{12}"),
    "task": re.compile(_UUID),
    "graph": re.compile(r"socimorrow_[0-9a-f]{16}"),
    "entity": re.compile(_UUID, re.IGNORECASE),
}

_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,128}")


class InvalidIdError(ValueError):
    """An identifier that must not be used to build a path."""


def is_valid_id(kind: str, value) -> bool:
    return isinstance(value, str) and ID_PATTERNS[kind].fullmatch(value) is not None


def safe_join(base: str, *parts: str) -> str:
    """Join ``parts`` to ``base``; the result must be strictly inside ``base``."""

    joined = os.path.join(base, *parts)
    root = os.path.realpath(base)
    resolved = os.path.realpath(joined)
    if resolved == root or os.path.commonpath([root, resolved]) != root:
        raise InvalidIdError("Path escapes its base directory")
    return joined


def safe_id_path(base: str, identifier: str, *parts: str) -> str:
    """``base/identifier/parts...`` where ``identifier`` is one safe segment."""

    if not isinstance(identifier, str) or not _SEGMENT.fullmatch(identifier):
        raise InvalidIdError("Invalid identifier")
    return safe_join(base, identifier, *parts)
