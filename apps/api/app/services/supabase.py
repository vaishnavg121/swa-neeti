"""The two Supabase services the API calls itself: private file storage and account deletion."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol
from urllib.parse import quote
from uuid import UUID

import httpx

from app.core.config import Settings


class StorageError(RuntimeError):
    pass


class DocumentStorage(Protocol):
    """Original files as uploaded. Paths always start with the owner and the case."""

    async def prepare(self) -> None: ...
    async def save(self, owner: str, case_id: UUID, document_id: UUID, content: bytes, media_type: str) -> None: ...
    async def read(self, owner: str, case_id: UUID, document_id: UUID) -> bytes | None: ...
    async def delete(self, owner: str, case_id: UUID, document_ids: list[UUID]) -> None: ...


class LocalDocumentStorage:
    def __init__(self, root: Path):
        self.root = root

    async def prepare(self) -> None:
        """Folders are made when a file is saved."""

    def _path(self, owner: str, case_id: UUID, document_id: UUID) -> Path:
        return self.root / owner / str(case_id) / str(document_id)

    async def save(self, owner: str, case_id: UUID, document_id: UUID, content: bytes, media_type: str) -> None:
        path = self._path(owner, case_id, document_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    async def read(self, owner: str, case_id: UUID, document_id: UUID) -> bytes | None:
        path = self._path(owner, case_id, document_id)
        return path.read_bytes() if path.is_file() else None

    async def delete(self, owner: str, case_id: UUID, document_ids: list[UUID]) -> None:
        for document_id in document_ids:
            self._path(owner, case_id, document_id).unlink(missing_ok=True)
        folder = self.root / owner / str(case_id)
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def _headers(settings: Settings) -> dict[str, str]:
    key = settings.supabase_secret_key.get_secret_value() if settings.supabase_secret_key else ""
    headers = {"apikey": key}
    if key.startswith("eyJ"):  # legacy service_role key
        headers["Authorization"] = f"Bearer {key}"
    return headers


class SupabaseDocumentStorage:
    """A private bucket. Files are only reachable through this API, which checks the owner first."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.bucket = settings.document_bucket
        self.max_bytes = settings.max_upload_mb * 1024 * 1024
        self.base = f"{settings.supabase_url.rstrip('/')}/storage/v1"
        self.client = httpx.AsyncClient(headers=_headers(settings), timeout=60, transport=transport)

    def _path(self, owner: str, case_id: UUID, document_id: UUID) -> str:
        return f"{owner}/{case_id}/{document_id}"

    async def _send(self, method: str, path: str, **options) -> httpx.Response:
        try:
            return await self.client.request(method, f"{self.base}/{path}", **options)
        except httpx.HTTPError as exc:
            raise StorageError("The document store could not be reached.") from exc

    async def prepare(self) -> None:
        """Create the bucket if it is missing, and refuse one that anybody on the internet can read."""
        response = await self._send("GET", f"bucket/{self.bucket}")
        if response.status_code in (400, 404):
            response = await self._send("POST", "bucket", json={"id": self.bucket, "name": self.bucket, "public": False, "file_size_limit": self.max_bytes})
            if response.status_code < 300:
                return
        if response.status_code >= 300:
            raise StorageError(f"The document store answered with status {response.status_code}.")
        if response.json().get("public"):
            raise RuntimeError(f"The storage bucket '{self.bucket}' is public. Make it private in Supabase before starting the server.")

    async def save(self, owner: str, case_id: UUID, document_id: UUID, content: bytes, media_type: str) -> None:
        response = await self._send("POST", f"object/{self.bucket}/{quote(self._path(owner, case_id, document_id))}", content=content,
                                    headers={"Content-Type": media_type, "x-upsert": "true"})
        if response.status_code >= 300:
            raise StorageError(f"Saving the document failed with status {response.status_code}.")

    async def read(self, owner: str, case_id: UUID, document_id: UUID) -> bytes | None:
        response = await self._send("GET", f"object/authenticated/{self.bucket}/{quote(self._path(owner, case_id, document_id))}")
        if response.status_code in (400, 404):
            return None
        if response.status_code >= 300:
            raise StorageError(f"Reading the document failed with status {response.status_code}.")
        return response.content

    async def delete(self, owner: str, case_id: UUID, document_ids: list[UUID]) -> None:
        if not document_ids:
            return
        response = await self._send("DELETE", f"object/{self.bucket}", json={"prefixes": [self._path(owner, case_id, item) for item in document_ids]})
        if response.status_code >= 300:
            raise StorageError(f"Deleting documents failed with status {response.status_code}.")


def create_document_storage(settings: Settings) -> DocumentStorage:
    if settings.supabase_url and settings.supabase_secret_key and settings.database_url:
        return SupabaseDocumentStorage(settings)
    return LocalDocumentStorage(Path(settings.swaneeti_data_dir) / "documents")


async def delete_sign_in(settings: Settings, user_id: str) -> None:
    """Remove the person from the sign-in service. Already gone counts as done."""
    async with httpx.AsyncClient(headers=_headers(settings), timeout=30) as client:
        try:
            response = await client.delete(f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{UUID(user_id)}")
        except httpx.HTTPError as exc:
            raise StorageError("The sign-in service could not be reached.") from exc
    if response.status_code >= 300 and response.status_code != 404:
        raise StorageError(f"Deleting the sign-in failed with status {response.status_code}.")
