"""Stage a minimal, self-contained FastAPI + AI + Google bundle for Zoho Catalyst AppSail."""
import json
import os
import shutil
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPSAIL_DIR = ROOT / "infra" / "appsail"
BUILD_DIR = APPSAIL_DIR / "build"

RUNTIME_REQUIREMENTS = """fastapi>=0.111.0,<0.112.0
uvicorn>=0.30.0,<0.31.0
pydantic>=2.7.0,<3.0.0
pydantic-settings>=2.2.0,<3.0.0
sqlalchemy>=2.0.30,<2.1.0
greenlet>=3.0.0,<4.0.0
aiosqlite>=0.20.0,<0.22.0
pyjwt[crypto]>=2.8.0,<2.9.0
bcrypt>=4.1.2,<4.2.0
cryptography>=42.0.5,<43.0.0
httpx>=0.27.0,<0.28.0
python-multipart>=0.0.9,<0.1.0
python-dotenv>=1.0.1,<2.0.0
email-validator>=2.1.0,<3.0.0
"""

RUN_SERVER_PY = """import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for p in [
    str(ROOT / "vendor"),
    str(ROOT),
    str(ROOT / "apps" / "api"),
    str(ROOT / "packages" / "ai" / "src"),
    str(ROOT / "packages" / "google" / "src"),
]:
    if p not in sys.path:
        sys.path.insert(0, p)

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("X_ZOHO_CATALYST_LISTEN_PORT") or os.environ.get("PORT") or 9000)
    print(f"[AppSail] Starting ReplyPilot API on 0.0.0.0:{port}", flush=True)
    uvicorn.run("apps.api.src.main:app", host="0.0.0.0", port=port)
"""


def parse_env(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def main() -> None:
    app_base_override = sys.argv[1] if len(sys.argv) > 1 else None

    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    APPSAIL_DIR.mkdir(parents=True, exist_ok=True)

    # Copy monorepo backend & packages cleanly
    shutil.copytree(ROOT / "apps" / "api" / "src", BUILD_DIR / "apps" / "api" / "src")
    (BUILD_DIR / "apps" / "__init__.py").write_text("", encoding="utf-8")
    (BUILD_DIR / "apps" / "api" / "__init__.py").write_text("", encoding="utf-8")
    shutil.copytree(ROOT / "packages" / "ai" / "src", BUILD_DIR / "packages" / "ai" / "src")
    shutil.copytree(ROOT / "packages" / "ai" / "prompts", BUILD_DIR / "packages" / "ai" / "prompts")
    shutil.copytree(ROOT / "packages" / "google" / "src", BUILD_DIR / "packages" / "google" / "src")

    (BUILD_DIR / "requirements.txt").write_text(RUNTIME_REQUIREMENTS, encoding="utf-8")
    (BUILD_DIR / "run_server.py").write_text(RUN_SERVER_PY, encoding="utf-8")
    (APPSAIL_DIR / ".catalystignore").write_text("__pycache__/\n*.pyc\n*.db\n.env\n", encoding="utf-8")

    vendor_dir = BUILD_DIR / "vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    pip_cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--platform",
        "manylinux2014_x86_64",
        "--platform",
        "manylinux_2_17_x86_64",
        "--platform",
        "manylinux_2_28_x86_64",
        "--implementation",
        "cp",
        "--python-version",
        "3.11",
        "--only-binary=:all:",
        "--upgrade",
        "--no-compile",
        "-r",
        str(BUILD_DIR / "requirements.txt"),
        "-t",
        str(vendor_dir),
    ]
    print("Vendoring Linux Python 3.11 dependencies into", vendor_dir)
    subprocess.run(pip_cmd, check=True)

    dot_env = parse_env(ROOT / ".env")
    app_base = (app_base_override or "https://idm-replybot-api-50047954203.development.catalystappsail.in").rstrip("/")
    env_vars = {
        "ENVIRONMENT": "production",
        "DEBUG": "false",
        "WEB_BASE_URL": "https://idm-replybot-tqumzimg.onslate.in",
        "APP_BASE_URL": app_base,
        "DATABASE_URL": "sqlite+aiosqlite:////tmp/replypilot_live.db",
        "SYNC_DATABASE_URL": "sqlite:////tmp/replypilot_live.db",
        "JWT_SECRET_KEY": dot_env.get("JWT_SECRET_KEY", ""),
        "JWT_ALGORITHM": dot_env.get("JWT_ALGORITHM", "HS256"),
        "ACCESS_TOKEN_EXPIRE_MINUTES": dot_env.get("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"),
        "SECRET_KEY": dot_env.get("SECRET_KEY", ""),
        "ALGORITHM": dot_env.get("ALGORITHM", "HS256"),
        "TOKEN_ENCRYPTION_KEY": dot_env.get("TOKEN_ENCRYPTION_KEY", ""),
        "REPLYPILOT_LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": dot_env.get("GEMINI_API_KEY", ""),
        "MODEL_CLASSIFY": dot_env.get("MODEL_CLASSIFY", "gemini-2.5-flash"),
        "MODEL_GENERATE": dot_env.get("MODEL_GENERATE", "gemini-2.5-flash"),
        "MODEL_CRITIC": dot_env.get("MODEL_CRITIC", "gemini-2.5-flash"),
        "GOOGLE_PROVIDER": "live",
        "USE_MOCK_GOOGLE": "false",
        "USE_MOCK_LLM": "false",
        "GOOGLE_CLIENT_ID": dot_env.get("GOOGLE_CLIENT_ID", ""),
        "GOOGLE_CLIENT_SECRET": dot_env.get("GOOGLE_CLIENT_SECRET", ""),
        "GOOGLE_REDIRECT_URI": f"{app_base}/api/v1/google/callback",
        "GOOGLE_PUBSUB_TOPIC": dot_env.get("GOOGLE_PUBSUB_TOPIC", ""),
        "ENABLE_BACKGROUND_AUTOMATION": "true",
        "POLL_INTERVAL_SECONDS": "300",
        "PUBLISH_SCAN_INTERVAL_SECONDS": "60",
    }

    app_config = {
        "command": "python3 run_server.py",
        "build_path": "build",
        "stack": "python_3_11",
        "env_variables": env_vars,
        "memory": 512,
        "scripts": {},
    }
    (APPSAIL_DIR / "app-config.json").write_text(json.dumps(app_config, indent=2), encoding="utf-8")
    print(f"Staged AppSail bundle at {BUILD_DIR} (APP_BASE_URL={app_base})")


if __name__ == "__main__":
    main()
