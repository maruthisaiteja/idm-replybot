from typing import Any, Generic, List, Optional, Type, TypeVar, Union
import uuid
from sqlalchemy import select, update, delete
from sqlalchemy.orm import Session
from src.core.database import Base
from src.core.tenant import (
    TenantScopedMixin,
    get_current_tenant_id,
    require_current_tenant_id,
    TenantAccessDeniedError,
)

ModelType = TypeVar("ModelType", bound=Base)

class BaseRepository(Generic[ModelType]):
    """
    Generic Repository with automatic tenant isolation enforcement.
    Guarantees queries and mutations on tenant-scoped models respect active tenant context.
    """

    def __init__(self, model: Type[ModelType]):
        self.model = model
        self.is_tenant_scoped = issubclass(model, TenantScopedMixin)

    def _apply_tenant_filter(self, query: Any, system_bypass: bool = False) -> Any:
        if self.is_tenant_scoped and not system_bypass:
            tenant_id = require_current_tenant_id()
            query = query.where(getattr(self.model, "tenant_id") == tenant_id)
        return query

    def get(
        self,
        db: Session,
        id: Union[uuid.UUID, str],
        system_bypass: bool = False,
    ) -> Optional[ModelType]:
        parsed_id = uuid.UUID(str(id)) if isinstance(id, str) else id
        stmt = select(self.model).where(getattr(self.model, "id") == parsed_id)
        stmt = self._apply_tenant_filter(stmt, system_bypass=system_bypass)
        return db.execute(stmt).scalars().first()

    def list(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        system_bypass: bool = False,
    ) -> List[ModelType]:
        stmt = select(self.model).offset(skip).limit(limit)
        stmt = self._apply_tenant_filter(stmt, system_bypass=system_bypass)
        return list(db.execute(stmt).scalars().all())

    def create(
        self,
        db: Session,
        obj_in: dict[str, Any] | ModelType,
        system_bypass: bool = False,
    ) -> ModelType:
        if isinstance(obj_in, dict):
            data = dict(obj_in)
            if self.is_tenant_scoped and "tenant_id" not in data:
                data["tenant_id"] = require_current_tenant_id()
            elif self.is_tenant_scoped and not system_bypass:
                # Enforce that provided tenant_id matches current context
                active_tenant = get_current_tenant_id()
                if active_tenant and data.get("tenant_id") != active_tenant:
                    raise TenantAccessDeniedError(data["tenant_id"])
            db_obj = self.model(**data)
        else:
            db_obj = obj_in
            if self.is_tenant_scoped and getattr(db_obj, "tenant_id", None) is None:
                setattr(db_obj, "tenant_id", require_current_tenant_id())

        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update(
        self,
        db: Session,
        db_obj: ModelType,
        obj_in: dict[str, Any],
    ) -> ModelType:
        # Enforce that object belongs to active tenant
        if self.is_tenant_scoped:
            active_tenant = get_current_tenant_id()
            if active_tenant and getattr(db_obj, "tenant_id", None) != active_tenant:
                raise TenantAccessDeniedError(getattr(db_obj, "tenant_id", "unknown"))

        for field, value in obj_in.items():
            if hasattr(db_obj, field):
                setattr(db_obj, field, value)

        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def delete(
        self,
        db: Session,
        id: Union[uuid.UUID, str],
        system_bypass: bool = False,
    ) -> bool:
        db_obj = self.get(db, id=id, system_bypass=system_bypass)
        if not db_obj:
            return False
        db.delete(db_obj)
        db.commit()
        return True
