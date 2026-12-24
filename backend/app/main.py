from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import db_manager
from app.core.exceptions import (
    VaultSenseError,
    generic_exception_handler,
    vaultsense_exception_handler,
)
from app.routers import (
    analytics,
    anomalies,
    assistant,
    auth,
    budgets,
    insights,
    predictions,
    reports,
    statements,
    subscriptions,
    transactions,
    users,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    try:
        db_manager.connect()
    except Exception:
        # Allow app startup even if DB connection is initialized lazily or overridden in tests
        pass
    yield
    db_manager.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="VaultSense API",
        description="AI-Powered Personal Finance Analyzer REST API",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX.strip() or None,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    app.add_exception_handler(VaultSenseError, vaultsense_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(statements.router)
    app.include_router(transactions.router)
    app.include_router(analytics.router)
    app.include_router(budgets.router)
    app.include_router(insights.router)
    app.include_router(assistant.router)
    app.include_router(anomalies.router)
    app.include_router(predictions.router)
    app.include_router(reports.router)
    app.include_router(subscriptions.router)

    @app.get("/api/health", tags=["System"])
    def health_check():
        return {"status": "ok", "service": "VaultSense"}

    return app


app = create_app()
