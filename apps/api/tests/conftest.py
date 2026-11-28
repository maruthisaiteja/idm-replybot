import os
import sys
from pathlib import Path

# Force deterministic mock providers during automated unit/API tests, overriding live .env
os.environ["ENVIRONMENT"] = "test"
os.environ["GOOGLE_PROVIDER"] = "mock"
os.environ["USE_MOCK_GOOGLE"] = "true"
os.environ["REPLYPILOT_LLM_PROVIDER"] = "mock"
os.environ["USE_MOCK_LLM"] = "true"
os.environ["ENABLE_BACKGROUND_AUTOMATION"] = "false"

_tests_dir = Path(__file__).resolve().parent
_api_dir = _tests_dir.parent
_root_dir = _api_dir.parent.parent
for _p in [
    str(_api_dir),
    str(_root_dir),
    str(_root_dir / "packages" / "ai" / "src"),
    str(_root_dir / "packages" / "google" / "src"),
]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from src.core.config import settings

settings.ENVIRONMENT = "test"
settings.GOOGLE_PROVIDER = "mock"
settings.USE_MOCK_GOOGLE = True
settings.USE_MOCK_LLM = True
settings.ENABLE_BACKGROUND_AUTOMATION = False
