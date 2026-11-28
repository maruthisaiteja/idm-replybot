import asyncio
import sys
from pathlib import Path

# Ensure apps/api and monorepo package roots are in sys.path when running from any cwd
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

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from src.core.config import settings
from src.core.tenant import TenantError, TenantAccessDeniedError, TenantRequiredError
from src.services.automation_runner import bootstrap_database, run_automation_loop

@asynccontextmanager
async def lifespan(app: FastAPI):
    worker_task = None
    if "pytest" not in sys.modules:
        bootstrap_database()
        if settings.ENABLE_BACKGROUND_AUTOMATION:
            worker_task = asyncio.create_task(run_automation_loop())
    try:
        yield
    finally:
        if worker_task is not None:
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    description="Multi-Tenant Google Business Profile Review Management Platform for Agencies",
    lifespan=lifespan,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Phase 2 & Phase 4 Routers
from src.routers.google import router as google_router
from src.routers.locations import router as locations_router
from src.routers.pubsub import router as pubsub_router
from src.routers.tenants import router as tenants_router
from src.routers.admin import router as admin_router
from src.routers.reviews import router as reviews_router
from src.routers.replies import router as replies_router
from src.routers.qr import router as qr_router

app.include_router(google_router)
app.include_router(locations_router)
app.include_router(pubsub_router)
app.include_router(tenants_router)
app.include_router(admin_router)
app.include_router(reviews_router)
app.include_router(replies_router)
app.include_router(qr_router)

# Also expose under /api/v1 prefix
app.include_router(google_router, prefix="/api/v1")
app.include_router(locations_router, prefix="/api/v1")
app.include_router(pubsub_router, prefix="/api/v1")
app.include_router(tenants_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(reviews_router, prefix="/api/v1")
app.include_router(replies_router, prefix="/api/v1")
app.include_router(qr_router, prefix="/api/v1")

@app.exception_handler(TenantAccessDeniedError)
async def tenant_access_denied_handler(request: Request, exc: TenantAccessDeniedError):
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": str(exc)},
    )

@app.exception_handler(TenantRequiredError)
async def tenant_required_handler(request: Request, exc: TenantRequiredError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": str(exc)},
    )

@app.get("/health", tags=["System"])
async def health_check():
    """System health check endpoint."""
    return {
        "status": "ok",
        "service": "replypilot-api",
        "environment": settings.ENVIRONMENT,
    }

@app.get("/api/v1/health", tags=["System"])
async def v1_health_check():
    """V1 API health check probe."""
    return {
        "status": "healthy",
        "service": "replypilot-api",
        "version": "0.1.0",
        "environment": settings.ENVIRONMENT,
    }
