# backend/app/main.py

import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from .api.endpoints import editorial
from .api.endpoints import treatments
from .api.endpoints import rehearsals
from .api.endpoints import projects, sections, review, auth, books, agents, chat, snippets, snippet_manager
from .api.endpoints import templates as templates_ep, phase_data as phase_data_ep, list_items as list_items_ep
from .api.endpoints import wizards as wizards_ep, ai_chat as ai_chat_ep
from .api.endpoints import breakdown as breakdown_ep
from .api.endpoints import shots as shots_ep
from .api.endpoints import media as media_ep
from .api.endpoints import breakdown_chat as breakdown_chat_ep
from .api.endpoints import storyboard as storyboard_ep
from .api.endpoints import shows as shows_ep
from .api.endpoints import seasons as seasons_ep
from .api.endpoints import socratic as socratic_ep
from .config import settings
from .middleware import (
    LoggingMiddleware,
    SecurityMiddleware,
    RequestSizeLimitMiddleware,
    RateLimitMiddleware,
    ApiKeyRateLimitMiddleware
)
from .api_docs import custom_openapi
from .db import init_db
from .mcp_server.server import mcp as mcp_server, mcp_app
import contextlib
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


# Test harnesses create one TestClient(app) per test, each entering the app
# lifespan. The MCP StreamableHTTPSessionManager.run() can only be entered once
# per instance, so plain REST tests (which never touch /mcp) set this flag to
# skip starting the MCP manager. Production never sets it. The dedicated MCP
# integration test enters the real lifespan once itself.
SKIP_MCP_LIFESPAN = os.environ.get("SKIP_MCP_LIFESPAN") == "1"
# Tests drive the app via TestClient against an in-memory SQLite engine (see
# conftest.py), so the app lifespan must NOT run init_db()/run_migrations against
# the real settings.DATABASE_URL (Postgres) — that connects to localhost:5432 and
# fails on CI runners with no Postgres. Production never sets this flag.
SKIP_DB_INIT = os.environ.get("SKIP_DB_INIT") == "1"


def _maybe_init_db():
    if SKIP_DB_INIT:
        logging.info("Skipping init_db() (SKIP_DB_INIT=1)")
        return
    init_db()


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    """Composed app lifespan.

    The MCP Streamable HTTP session manager MUST run for the whole app lifetime
    or tool calls fail with 'Task group is not initialized'. We compose the
    mounted MCP sub-app's OWN lifespan (which calls session_manager.run()) rather
    than calling run() ourselves — this keeps the running manager bound to the
    exact ASGI app we mounted. init_db() (formerly an @app.on_event startup
    handler) runs inside the same context so startup order is preserved.
    """
    if SKIP_MCP_LIFESPAN:
        logging.info("Starting VAPAI Writer API (MCP manager skipped)...")
        _maybe_init_db()
        yield
        return
    async with mcp_app.router.lifespan_context(mcp_app):
        logging.info("Starting VAPAI Writer API...")
        _maybe_init_db()
        logging.info("Database initialized successfully")
        yield
        logging.info("Shutting down VAPAI Writer API...")


app = FastAPI(
    title="VAPAI Writer API",
    description="MVP API for screenwriting tool",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Custom OpenAPI schema
def custom_openapi_wrapper():
    return custom_openapi(app)

app.openapi = custom_openapi_wrapper

# Add middleware (order matters - executed from bottom to top)
# Rate limit generous for dev; tighten for production
app.add_middleware(ApiKeyRateLimitMiddleware, default_rate_limit=1000)
app.add_middleware(RateLimitMiddleware, requests_per_minute=600)
app.add_middleware(RequestSizeLimitMiddleware, max_size=25 * 1024 * 1024)  # 25MB (supports 20MB media uploads + multipart overhead)
app.add_middleware(SecurityMiddleware)
app.add_middleware(LoggingMiddleware)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom exception handler for validation errors
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        field = " -> ".join(str(loc) for loc in error["loc"])
        message = error["msg"]
        errors.append({"field": field, "message": message})
    
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation error", "errors": errors}
    )

@app.exception_handler(ValidationError)
async def pydantic_validation_exception_handler(request: Request, exc: ValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation error", "errors": exc.errors()}
    )

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(editorial.router, prefix="/api/projects/{project_id}/editorial", tags=["editorial"])
app.include_router(treatments.router, prefix="/api/projects/{project_id}/editorial/treatments", tags=["editorial"])
app.include_router(rehearsals.router, prefix="/api/projects/{project_id}/editorial/rehearsals", tags=["editorial"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(sections.router, prefix="/api/sections", tags=["sections"])
app.include_router(review.router, prefix="/api/review", tags=["review"])
app.include_router(books.router, prefix="/api/books", tags=["books"])
app.include_router(snippets.router, prefix="/api/books", tags=["snippets"])
app.include_router(snippet_manager.router, prefix="/api/snippets", tags=["snippet-manager"])
app.include_router(agents.router, prefix="/api/agents", tags=["agents"])
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])

# Template system routers
app.include_router(templates_ep.router, prefix="/api/templates", tags=["templates"])
app.include_router(phase_data_ep.router, prefix="/api/phase-data", tags=["phase-data"])
app.include_router(list_items_ep.router, prefix="/api/list-items", tags=["list-items"])
app.include_router(wizards_ep.router, prefix="/api/wizards", tags=["wizards"])
app.include_router(ai_chat_ep.router, prefix="/api/ai", tags=["ai"])
app.include_router(breakdown_ep.router, prefix="/api/breakdown", tags=["breakdown"])
app.include_router(shots_ep.router, prefix="/api/shots", tags=["shots"])
app.include_router(media_ep.router, prefix="/api/media", tags=["media"])
app.include_router(breakdown_chat_ep.router, prefix="/api/breakdown-chat", tags=["breakdown-chat"])
app.include_router(storyboard_ep.router, prefix="/api/storyboard", tags=["storyboard"])
app.include_router(shows_ep.router, prefix="/api/shows", tags=["shows"])
# Bare /api prefix: season routes nest two ways (/shows/{id}/seasons, /seasons/{id}, /slots/{id}).
app.include_router(seasons_ep.router, prefix="/api", tags=["seasons"])
app.include_router(socratic_ep.router, prefix="/api/projects", tags=["socratic"])

# Serve uploaded media files
os.makedirs(settings.MEDIA_DIR, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Mount the MCP server in-process over Streamable HTTP (v8.0). Auth is handled
# by the MCP TokenVerifier (reusing the v5.0 sa_<key> gateway); /mcp is exempt
# from the BaseHTTPMiddleware stack (see middleware.py) because those middlewares
# buffer responses and break streaming.
app.mount("/mcp", mcp_app)

