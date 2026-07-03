"""Google Cloud Storage backend returning V4 signed download URLs.

The ``google-cloud-storage`` import is deferred so the service can run (with
inline/local storage) in environments where GCS isn't configured or installed.

Signing on Cloud Run
--------------------
Generating a V4 signed URL requires the ability to sign bytes. When running on
Cloud Run with the default service account (no key file), grant the runtime
service account ``roles/iam.serviceAccountTokenCreator`` on *itself* and this
backend signs via the IAM API using the SA email + an access token. Locally,
Application Default Credentials with a key file sign directly.
"""

from __future__ import annotations

from datetime import timedelta

from app.storage.base import StorageBackend, StorageResult


class GCSStorage(StorageBackend):
    def __init__(
        self,
        bucket: str,
        prefix: str = "",
        signed_url_expiry_seconds: int = 3600,
        project: str | None = None,
    ) -> None:
        if not bucket:
            raise ValueError("GCS storage requires a bucket name (CERT_GCS_BUCKET)")
        # Deferred import keeps GCS optional.
        from google.cloud import storage  # noqa: PLC0415

        self._client = storage.Client(project=project) if project else storage.Client()
        self._bucket = self._client.bucket(bucket)
        self._prefix = prefix.strip("/")
        self._expiry = int(signed_url_expiry_seconds)

    def _object_name(self, key: str) -> str:
        return f"{self._prefix}/{key}" if self._prefix else key

    def save(self, key: str, data: bytes, content_type: str) -> StorageResult:
        object_name = self._object_name(key)
        blob = self._bucket.blob(object_name)
        blob.upload_from_string(data, content_type=content_type)
        url = self._signed_url(blob, content_type)
        return StorageResult(key=object_name, content_type=content_type, url=url)

    def _signed_url(self, blob, content_type: str) -> str:
        kwargs = dict(
            version="v4",
            expiration=timedelta(seconds=self._expiry),
            method="GET",
            response_type=content_type,
        )
        try:
            return blob.generate_signed_url(**kwargs)
        except Exception:  # noqa: BLE001 - fall back to IAM-based signing
            import google.auth  # noqa: PLC0415
            from google.auth.transport import requests as gauth_requests  # noqa: PLC0415

            credentials, _ = google.auth.default()
            credentials.refresh(gauth_requests.Request())
            return blob.generate_signed_url(
                service_account_email=getattr(credentials, "service_account_email", None),
                access_token=credentials.token,
                **kwargs,
            )
