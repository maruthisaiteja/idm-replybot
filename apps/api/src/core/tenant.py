import contextvars
from contextlib import contextmanager, asynccontextmanager
from typing import Any, AsyncGenerator, Generator, Optional, Union
import uuid
from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria

# Context variable tracking current active tenant ID across async execution contexts
_current_tenant_ctx: contextvars.ContextVar[Optional[uuid.UUID]] = contextvars.ContextVar(
    "current_tenant_id", default=None
)

class TenantError(Exception):
    """Base exception for multi-tenancy operations."""
    pass

class TenantRequiredError(TenantError):
    """Raised when an operation requires an active tenant context but none is set."""
    def __init__(self, message: str = "Active tenant context required for this operation"):
        super().__init__(message)

class TenantAccessDeniedError(TenantError):
    """Raised when user/client attempts to access a tenant outside their authorization scope."""
    def __init__(self, tenant_id: Union[uuid.UUID, str], message: str = "Access to tenant denied"):
        super().__init__(f"{message}: {tenant_id}")
        self.tenant_id = tenant_id

def get_current_tenant_id() -> Optional[uuid.UUID]:
    """Return currently active tenant ID from context, or None if global/unscoped."""
    return _current_tenant_ctx.get()

def require_current_tenant_id() -> uuid.UUID:
    """Return currently active tenant ID or raise TenantRequiredError."""
    tenant_id = _current_tenant_ctx.get()
    if not tenant_id:
        raise TenantRequiredError("Operation attempted without active tenant context.")
    return tenant_id

def set_current_tenant_id(tenant_id: Optional[Union[uuid.UUID, str]]) -> contextvars.Token:
    """Set active tenant context and return token for resetting."""
    parsed_id = uuid.UUID(str(tenant_id)) if tenant_id is not None else None
    return _current_tenant_ctx.set(parsed_id)

def reset_current_tenant_id(token: contextvars.Token) -> None:
    """Reset tenant context using token."""
    _current_tenant_ctx.reset(token)

@contextmanager
def tenant_context(tenant_id: Optional[Union[uuid.UUID, str]]) -> Generator[Optional[uuid.UUID], None, None]:
    """Synchronous context manager for scoping execution to a specific tenant."""
    parsed_id = uuid.UUID(str(tenant_id)) if tenant_id is not None else None
    token = _current_tenant_ctx.set(parsed_id)
    try:
        yield parsed_id
    finally:
        _current_tenant_ctx.reset(token)

@asynccontextmanager
async def async_tenant_context(tenant_id: Optional[Union[uuid.UUID, str]]) -> AsyncGenerator[Optional[uuid.UUID], None]:
    """Asynchronous context manager for scoping execution to a specific tenant."""
    parsed_id = uuid.UUID(str(tenant_id)) if tenant_id is not None else None
    token = _current_tenant_ctx.set(parsed_id)
    try:
        yield parsed_id
    finally:
        _current_tenant_ctx.reset(token)

def configure_tenant_session_listener(target: Any = Session) -> None:
    """
    Register SQLAlchemy ORM execution listener that automatically injects
    WHERE tenant_id = :current_tenant_id for all models inheriting tenant_id,
    unless execution_options(skip_tenant_filter=True) is explicitly specified.
    """
    @event.listens_for(target, "do_orm_execute")
    def _apply_tenant_isolation(orm_execute_state):
        # Allow system bypass when explicitly requested
        if orm_execute_state.execution_options.get("skip_tenant_filter", False):
            return

        tenant_id = get_current_tenant_id()
        if tenant_id is None:
            return

        if orm_execute_state.is_select:
            from src.models.base import TenantScopedModelMixin
            # Dynamically apply WHERE tenant_id == current_tenant_id across all selected entities
            orm_execute_state.statement = orm_execute_state.statement.options(
                with_loader_criteria(
                    TenantScopedModelMixin,
                    lambda cls: cls.tenant_id == tenant_id,
                    include_aliases=True,
                )
            )

class TenantScopedMixin:
    """
    Marker mixin for all SQLAlchemy models that are strictly scoped to a tenant.
    Enables automatic filtering by session event hooks and BaseRepository.
    """
    pass
