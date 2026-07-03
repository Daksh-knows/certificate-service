"""Storage abstraction.

The service depends only on :class:`StorageBackend`; concrete backends
(inline / local / GCS) are selected by configuration. This is the seam that
makes "return directly vs. upload vs. signed URL" a config choice, not a code
change.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass


@dataclass(frozen=True)
class StorageResult:
    """Outcome of persisting one artifact.

    Exactly what is populated depends on the backend:

    * inline  -> ``data`` holds the bytes; ``url`` is None.
    * local   -> ``url`` is a file path/URI; ``data`` may be None.
    * gcs     -> ``url`` is a signed download URL; ``data`` is None.
    """

    key: str
    content_type: str
    url: str | None = None
    data: bytes | None = None


class StorageBackend(abc.ABC):
    """Persist a single artifact and describe how to retrieve it."""

    @abc.abstractmethod
    def save(self, key: str, data: bytes, content_type: str) -> StorageResult:
        """Store ``data`` under ``key`` and return a retrieval descriptor."""
        raise NotImplementedError
