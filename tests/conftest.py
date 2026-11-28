"""Root pytest setup forcing deterministic mock providers during test runs."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["GOOGLE_PROVIDER"] = "mock"
os.environ["USE_MOCK_GOOGLE"] = "true"
os.environ["REPLYPILOT_LLM_PROVIDER"] = "mock"
os.environ["USE_MOCK_LLM"] = "true"
os.environ["ENABLE_BACKGROUND_AUTOMATION"] = "false"
