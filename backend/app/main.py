from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, camera, demo, estop, health, reports, robots, users
from app.api.ws import router as ws_router
from app.config import get_settings
from app.db.session import get_session_factory, init_engine
from app.services.bootstrap import ensure_default_robot
from app.services.robot_runtime import runtime


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    init_engine(settings.database_url)
    session_factory = get_session_factory()
    db = session_factory()
    try:
        ensure_default_robot(db)
    except Exception:
        db.rollback()
    finally:
        db.close()

    runtime.start_background_loop()
    try:
        yield
    finally:
        await runtime.stop_background_loop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AgriGuardian Control API",
        version="0.2.0",
        description="Backend API for AgriGuardian — AI-Controlled Solar-Powered Weeder-cum-Sprayer Bot",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Client-Type", "X-Refresh-Token"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/api/v1/auth"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(estop.router, prefix="/api/v1")
    app.include_router(robots.router, prefix="/api/v1")
    app.include_router(camera.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    app.include_router(demo.router, prefix="/api/v1")
    app.include_router(ws_router)

    return app


app = create_app()
