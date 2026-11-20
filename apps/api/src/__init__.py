"""ReplyPilot API package."""
import sys
from pathlib import Path

# Ensure apps/api and monorepo package roots are in sys.path
_api_dir = Path(__file__).resolve().parent.parent
_root_dir = _api_dir.parent.parent

for _p in [
    str(_api_dir),
    str(_root_dir),
    str(_root_dir / "packages" / "ai" / "src"),
    str(_root_dir / "packages" / "google" / "src"),
]:
    if _p not in sys.path:
        sys.path.insert(0, _p)
