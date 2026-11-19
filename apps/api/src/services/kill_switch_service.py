import logging
import threading
from typing import Any, Dict, Optional, Union
import uuid

logger = logging.getLogger(__name__)


class KillSwitchService:
    """
    Central operational safety kill switch system.
    Supports:
    - Global kill toggle: halts ALL publishing system-wide immediately.
    - Per-tenant kill toggle: halts publishing for a specific tenant immediately.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._global_halt: bool = False
        self._tenant_halts: Dict[str, bool] = {}

    def is_global_halted(self) -> bool:
        """Check if global kill-switch is active."""
        with self._lock:
            return self._global_halt

    def set_global_halt(self, halt: bool) -> bool:
        """Toggle system-wide global kill switch."""
        with self._lock:
            self._global_halt = bool(halt)
            logger.warning("Kill switch: GLOBAL HALT set to %s", self._global_halt)
            return self._global_halt

    def is_tenant_halted(self, tenant_id: Union[str, uuid.UUID]) -> bool:
        """Check if kill-switch is active for a specific tenant."""
        with self._lock:
            tid = str(tenant_id)
            return self._tenant_halts.get(tid, False)

    def set_tenant_halt(self, tenant_id: Union[str, uuid.UUID], halt: bool) -> bool:
        """Toggle kill switch for a specific tenant."""
        with self._lock:
            tid = str(tenant_id)
            self._tenant_halts[tid] = bool(halt)
            logger.warning("Kill switch: Tenant %s HALT set to %s", tid, halt)
            return self._tenant_halts[tid]

    def is_halted(self, tenant_id: Optional[Union[str, uuid.UUID]] = None) -> bool:
        """
        Check if publishing is blocked either globally or for a specific tenant.
        """
        with self._lock:
            if self._global_halt:
                return True
            if tenant_id:
                return self._tenant_halts.get(str(tenant_id), False)
            return False

    def get_status(self) -> Dict[str, Any]:
        """Return current status of global and per-tenant kill switches."""
        with self._lock:
            return {
                "global_halt": self._global_halt,
                "tenant_halts": dict(self._tenant_halts),
            }

    def reset(self) -> None:
        """Reset all kill switches (useful for test isolation)."""
        with self._lock:
            self._global_halt = False
            self._tenant_halts.clear()


# Global singleton instance
kill_switch_service = KillSwitchService()


def get_kill_switch_service() -> KillSwitchService:
    return kill_switch_service
