"""Tests for Phase 1 DevOps foundation and infrastructure files."""
import os
from pathlib import Path


def test_env_example_has_all_required_variables():
    """Verify .env.example contains all required environment variables."""
    required_vars = [
        "DATABASE_URL",
        "REDIS_URL",
        "ANTHROPIC_API_KEY",
        "MODEL_CLASSIFY",
        "MODEL_GENERATE",
        "MODEL_CRITIC",
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "GOOGLE_REDIRECT_URI",
        "GOOGLE_PUBSUB_TOPIC",
        "TOKEN_ENCRYPTION_KEY",
        "APP_BASE_URL",
        "SENTRY_DSN",
        "GOOGLE_PROVIDER",
        "TELEGRAM_BOT_TOKEN",
        "JWT_SECRET_KEY",
        "JWT_ALGORITHM",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
    ]
    env_example_path = Path(".env.example")
    assert env_example_path.exists(), ".env.example file must exist in root"
    content = env_example_path.read_text(encoding="utf-8")
    for var in required_vars:
        assert f"{var}=" in content or f"{var} =" in content, f"Missing required env var: {var}"


def test_docker_compose_has_required_services():
    """Verify docker-compose.yml defines postgres, redis, api, worker, beat, and web."""
    compose_path = Path("docker-compose.yml")
    assert compose_path.exists(), "docker-compose.yml must exist in root"
    content = compose_path.read_text(encoding="utf-8")
    for svc in ["postgres:", "redis:", "api:", "worker:", "beat:", "web:"]:
        assert svc in content, f"Missing service definition: {svc}"
    assert "pgvector/pgvector:pg16" in content
    assert "redis:7-alpine" in content
    assert "replypilot-network" in content


def test_dockerfiles_exist():
    """Verify all required Dockerfiles are present in infra/docker/."""
    expected_files = [
        Path("infra/docker/Dockerfile.api"),
        Path("infra/docker/Dockerfile.worker"),
        Path("infra/docker/Dockerfile.web"),
    ]
    for dockerfile in expected_files:
        assert dockerfile.exists(), f"Missing dockerfile: {dockerfile}"


def test_ci_workflow_exists():
    """Verify GitHub Actions CI workflow exists."""
    ci_path = Path(".github/workflows/ci.yml")
    assert ci_path.exists(), ".github/workflows/ci.yml must exist"
    content = ci_path.read_text(encoding="utf-8")
    assert "ruff" in content
    assert "mypy" in content
    assert "pytest" in content


def test_makefile_and_powershell_script_exist():
    """Verify Makefile and dev.ps1 exist with core dev commands."""
    assert Path("Makefile").exists()
    assert Path("dev.ps1").exists()
    makefile_content = Path("Makefile").read_text(encoding="utf-8")
    ps1_content = Path("dev.ps1").read_text(encoding="utf-8")
    for target in ["dev", "test", "seed", "lint"]:
        assert target in makefile_content
        assert target in ps1_content
