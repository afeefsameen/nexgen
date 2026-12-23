"""Scoped repository wrapper: modules never receive a raw AsyncSession."""

from typing import Any, TypeVar, overload
from uuid import UUID

from sqlalchemy import Executable, Result, Select
from sqlalchemy.ext.asyncio import AsyncSession

from nexgile_api.core.db import FirmScopedMixin

TModel = TypeVar("TModel", bound=FirmScopedMixin)
_TP = TypeVar("_TP", bound=tuple[Any, ...])


class ScopedRepository:
    """Restricted database interface exposed to domain modules."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @overload
    async def execute(self, statement: Select[_TP]) -> Result[_TP]: ...

    @overload
    async def execute(self, statement: Executable) -> Result[Any]: ...

    async def execute(self, statement: Executable) -> Result[Any]:
        """Execute a scoped ORM Select/Update/Delete statement."""
        return await self._session.execute(statement)

    async def get(self, model: type[TModel], pk: UUID) -> TModel | None:
        """Fetch a single entity by primary key within current scope."""
        return await self._session.get(model, pk)

    def add(self, instance: FirmScopedMixin) -> None:
        """Stage a new tenant-scoped entity for flush."""
        self._session.add(instance)

    async def flush(self) -> None:
        """Flush staged changes (validated by before_flush)."""
        await self._session.flush()

    async def commit(self) -> None:
        """Commit current transaction."""
        await self._session.commit()
