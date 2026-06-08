import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from api.routes import drafts, health, icp, pipeline, triggers
from core.config import settings
from core.logging import get_logger
from db.session import init_db

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("startup_complete")
    yield
    logger.info("shutdown_complete")


app = FastAPI(title="Cortex API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response


class LangSmithTracingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self._client = None
        try:
            import langsmith
            if settings.LANGSMITH_API_KEY:
                self._client = langsmith.Client(api_key=settings.LANGSMITH_API_KEY)
        except Exception:
            pass

    async def dispatch(self, request: Request, call_next):
        if not self._client or not settings.LANGCHAIN_TRACING_V2:
            return await call_next(request)

        run_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        start = datetime.now(timezone.utc)

        try:
            await asyncio.to_thread(
                self._client.create_run,
                name=f"HTTP {request.method} {request.url.path}",
                run_type="chain",
                inputs={
                    "method": request.method,
                    "path": str(request.url.path),
                    "query": str(request.url.query),
                },
                id=run_id,
                start_time=start,
                project_name=settings.LANGCHAIN_PROJECT,
            )
        except Exception:
            pass

        response = await call_next(request)

        try:
            await asyncio.to_thread(
                self._client.update_run,
                run_id,
                outputs={"status_code": response.status_code},
                end_time=datetime.now(timezone.utc),
            )
        except Exception:
            pass

        return response


# Middleware stack — added in reverse execution order (last added = first executed)
app.add_middleware(LangSmithTracingMiddleware)
app.add_middleware(RequestIDMiddleware)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    logger.error(
        "unhandled_exception",
        extra={"error": str(exc), "type": type(exc).__name__, "request_id": request_id},
    )
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc), "request_id": request_id},
    )


app.include_router(triggers.router, prefix="/api/triggers", tags=["triggers"])
app.include_router(drafts.router, prefix="/api/drafts", tags=["drafts"])
app.include_router(icp.router, prefix="/api/icp", tags=["icp"])
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["pipeline"])

# ── Production SPA static file serving ──────────────────────────────────────
import os
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

_DIST = Path(__file__).parent.parent / "frontend" / "dist"

if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    async def serve_root() -> FileResponse:
        return FileResponse(_DIST / "index.html")

    @app.get("/dashboard", include_in_schema=False)
    @app.get("/triggers", include_in_schema=False)
    @app.get("/drafts", include_in_schema=False)
    @app.get("/pipeline", include_in_schema=False)
    @app.get("/icp", include_in_schema=False)
    async def serve_spa_routes() -> FileResponse:
        return FileResponse(_DIST / "index.html")
