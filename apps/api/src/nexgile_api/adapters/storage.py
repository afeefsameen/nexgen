"""Document storage adapter interface and local filesystem implementation."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

from nexgile_api.core.errors import NotFoundError, ValidationError


@dataclass(frozen=True)
class StoredObject:
    """Metadata returned after storing a document version."""

    storage_key: str
    size_bytes: int
    sha256: str


class StorageAdapter(Protocol):
    """Protocol for object storage backends."""

    def put_bytes(
        self,
        *,
        firm_id: UUID,
        document_id: UUID,
        version: int,
        filename: str,
        data: bytes,
    ) -> StoredObject:
        """Persist bytes for a specific document version."""
        ...

    def get_bytes(self, storage_key: str) -> bytes:
        """Read bytes for a stored object key."""
        ...

    def exists(self, storage_key: str) -> bool:
        """Return True if the object exists."""
        ...


class LocalStorageAdapter:
    """Stores documents in a local directory outside the web root."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, relative_key: str) -> Path:
        candidate = (self.root_dir / relative_key).resolve()
        if self.root_dir not in candidate.parents and candidate != self.root_dir:
            raise ValidationError("Invalid storage key: path traversal blocked")
        return candidate

    def put_bytes(
        self,
        *,
        firm_id: UUID,
        document_id: UUID,
        version: int,
        filename: str,
        data: bytes,
    ) -> StoredObject:
        safe_name = Path(filename).name
        if not safe_name or safe_name in {".", ".."}:
            raise ValidationError("Invalid filename")

        storage_key = f"{firm_id}/{document_id}/v{version}/{safe_name}"
        target = self._safe_resolve(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

        digest = hashlib.sha256(data).hexdigest()
        return StoredObject(
            storage_key=storage_key,
            size_bytes=len(data),
            sha256=digest,
        )

    def get_bytes(self, storage_key: str) -> bytes:
        target = self._safe_resolve(storage_key)
        if not target.is_file():
            raise NotFoundError(f"Stored object not found: {storage_key}")
        return target.read_bytes()

    def exists(self, storage_key: str) -> bool:
        target = self._safe_resolve(storage_key)
        return target.is_file()
