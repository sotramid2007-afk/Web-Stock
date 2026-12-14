from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import Base, engine, get_db
from app.routers import (
    auth,
    categories,
    customers,
    dashboard,
    items,
    movements,
    passkeys,
    reports,
    sales,
    settings as settings_router,
    suppliers,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    cfg = custom_settings or get_settings()
    is_prod = cfg.is_production

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Fail fast in production if JWT_SECRET or strict CORS_ORIGINS is misconfigured
        _ = cfg.effective_secret_key
        _ = cfg.cors_origins_list
        if not is_prod:
            # Local dev convenience; production relies on Alembic (`alembic upgrade head`)
            Base.metadata.create_all(bind=engine)
        (STATIC_DIR / "images").mkdir(parents=True, exist_ok=True)
        Path(cfg.upload_dir).mkdir(parents=True, exist_ok=True)
        yield

    application = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description="Production-ready Inventory & Stock Management API with JWT/Passkey RBAC and audit logging.",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
        if is_prod or request.url.scheme == "https" or forwarded_proto == "https":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains; preload",
            )
        return response

    @application.exception_handler(IntegrityError)
    async def sqlalchemy_integrity_error_handler(_request: Request, _exc: IntegrityError):
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "A database constraint conflict occurred (duplicate or referenced record)."},
        )

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    application.include_router(auth.router)
    application.include_router(passkeys.router)
    application.include_router(dashboard.router)
    application.include_router(categories.router)
    application.include_router(suppliers.router)
    application.include_router(customers.router)
    application.include_router(items.router)
    application.include_router(sales.router)
    application.include_router(movements.router)
    application.include_router(reports.router)
    application.include_router(settings_router.router)

    def _build_health_response(db: Session):
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False

        body = {
            "status": "ok" if db_ok else "unhealthy",
            "database": "connected" if db_ok else "disconnected",
            "storage": "s3" if cfg.is_s3_configured else "local",
            "service": cfg.app_name,
            "version": cfg.app_version,
            "environment": cfg.environment,
        }
        if not db_ok:
            return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body)
        return body

    @application.get("/health", tags=["Health"])
    def root_health_check(db: Session = Depends(get_db)):
        return _build_health_response(db)

    @application.get("/api/health", tags=["Health"])
    def api_health_check(db: Session = Depends(get_db)):
        return _build_health_response(db)

    return application


app = create_app()
