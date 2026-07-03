"""Certificate id generation.

Mirrors the original script's compact id format: a 12-char uppercase,
dash-free slice of a UUID4.
"""

from __future__ import annotations

import uuid


def generate_certificate_id() -> str:
    return uuid.uuid4().hex[:12].upper()
