"""Verification metadata store abstraction.

All the certificate-metadata persistence that used to be inline
``db.collection(...).set(...)`` calls in the script lives behind this
interface. Firestore is one implementation; an in-memory one backs tests and
local dev. Swapping stores never touches the rendering or API code.
"""

from __future__ import annotations

import abc

from app.models.certificate import CertificateRecord


class VerificationRepository(abc.ABC):
    @abc.abstractmethod
    def save(self, record: CertificateRecord) -> None:
        """Persist (or overwrite) a certificate record by its id."""
        raise NotImplementedError

    @abc.abstractmethod
    def get(self, certificate_id: str) -> CertificateRecord | None:
        """Return the record for ``certificate_id`` or None if absent."""
        raise NotImplementedError

    @abc.abstractmethod
    def delete(self, certificate_id: str) -> bool:
        """Delete the record for ``certificate_id``. Return True if found and deleted, False otherwise."""
        raise NotImplementedError
