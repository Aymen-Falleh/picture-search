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


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
    app.state.indexer.pause(timeout=5)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Picture search",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.indexer = build_indexer()
    app.state.search = SearchService()
    app.state.space = Space()
    # There is no login, so other websites open in the browser must not reach this app.
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def same_site_only(request: Request, call_next):
        outside = request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
        if outside and request.url.path.startswith("/api"):
            return JSONResponse({"detail": "Requests from other sites are refused"}, 403)
        return await call_next(request)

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
