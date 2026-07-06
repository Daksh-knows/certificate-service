"""Firestore-backed verification store.

Replaces the script's inline ``db.collection("certificates").document(id).set(...)``
calls. The ``google-cloud-firestore`` import is deferred so the service can run
with the in-memory backend when Firestore isn't configured.
"""

from __future__ import annotations

from app.models.certificate import CertificateRecord
from app.verification.base import VerificationRepository


class FirestoreRepository(VerificationRepository):
    def __init__(self, collection: str, project: str | None = None) -> None:
        from google.cloud import firestore  # noqa: PLC0415

        self._client = firestore.Client(project=project) if project else firestore.Client()
        self._collection = collection

    def save(self, record: CertificateRecord) -> None:
        doc = self._client.collection(self._collection).document(record.certificate_id)
        doc.set(record.to_storage())

    def get(self, certificate_id: str) -> CertificateRecord | None:
        snapshot = (
            self._client.collection(self._collection)
            .document(certificate_id)
            .get()
        )
        if not snapshot.exists:
            return None
        return CertificateRecord.from_storage(snapshot.to_dict())

    def delete(self, certificate_id: str) -> bool:
        doc_ref = self._client.collection(self._collection).document(certificate_id)
        snapshot = doc_ref.get()
        if not snapshot.exists:
            return False
        doc_ref.delete()
        return True
