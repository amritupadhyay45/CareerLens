from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.analyses import router as analyses_router
from app.api.applications import router as applications_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.health import router as health_router
from app.api.optimizer import router as optimizer_router
from app.api.resumes import router as resumes_router
from app.core.config import Settings, settings
from app.core.middleware import RequestSizeLimitMiddleware, SecurityHeadersMiddleware

ALLOWED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
ALLOWED_HEADERS = ["Authorization", "Content-Type"]


def create_app(app_settings: Settings = settings) -> FastAPI:
    docs = app_settings.docs_enabled
    app = FastAPI(
        title=app_settings.app_name,
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )

    # Added first = innermost. CORS is added last so it wraps everything, which keeps
    # CORS headers on the 413 and 429 responses produced further in.
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=app_settings.max_request_bytes)
    app.add_middleware(SecurityHeadersMiddleware, app_settings=app_settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=ALLOWED_METHODS,
        allow_headers=ALLOWED_HEADERS,
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(resumes_router)
    app.include_router(analyses_router)
    app.include_router(dashboard_router)
    app.include_router(optimizer_router)
    app.include_router(applications_router)

    @app.get("/", tags=["health"])
    def root() -> dict:
        return {
            "name": app_settings.app_name,
            "status": "ok",
            "docs": "/docs" if docs else None,
            "version": "0.1.0",
        }

    return app


app = create_app()
