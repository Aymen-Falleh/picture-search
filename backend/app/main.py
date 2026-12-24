import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import index, photos, search, space, subjects
from app.config import get_settings
from app.db import init_db
from app.indexing.stages import build_indexer
from app.search.service import SearchService
from app.space import Space

# The page may only load its own files and may not be shown inside another site.
PROTECTION = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; "
    "style-src 'self' 'unsafe-inline'; font-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.umask(0o077)  # what the app writes is only for this user
    init_db()
    yield
    app.state.indexer.pause(timeout=5)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Picture search",
        # The documentation pages would load scripts from the internet into this app.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.indexer = build_indexer()
    app.state.search = SearchService()
    app.state.space = Space()
    # There is no login, so other websites open in the browser must not reach this app.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def same_site_only(request: Request, call_next):
        origin = request.headers.get("origin")
        outside = request.headers.get("sec-fetch-site") in ("cross-site", "same-site") or (
            origin is not None and origin != f"http://{request.headers.get('host')}"
        )
        if outside and request.url.path.startswith("/api"):
            response = JSONResponse({"detail": "Requests from other sites are refused"}, 403)
        else:
            response = await call_next(request)
        response.headers.update(PROTECTION)
        return response

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    app.include_router(index.router)
    app.include_router(photos.router)
    app.include_router(search.router)
    app.include_router(space.router)
    app.include_router(subjects.router)
    if settings.static_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="web")
    return app


app = create_app()
