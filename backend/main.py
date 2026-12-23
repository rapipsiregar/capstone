"""
Sensereine FastAPI Entrypoint.
Serves the Web Dashboard. The public server (default) opens only the pages, their files, and short-lived data links;
/docs, /api/v1, and adding products exist only with APP_MODE=development (<= 256 LOC).
"""

from contextlib import asynccontextmanager
import os
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend import config
from backend.api.answer_cache import AnswerCache
from backend.api.browser_protection import BrowserProtection
from backend.api.data_links import INTERNAL_PREFIX, DataLinkGate, add_links
from backend.api.routes import get_catalog_df, page_data_router, router as development_router
from backend.services.page_urls import resolve_page
from backend.services.trust_summary import familiar_words
from backend.services.xai_explainer import load_shap_cache
from backend.services.xai_targets import TARGET_CACHE_PATHS, load_target_cache

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
API_PREFIX = "/api/v1"


def _dashboard(status_code: int = 200) -> Response:
    """The dashboard HTML with fresh data links; never stored, because the links expire."""
    with open(os.path.join(FRONTEND_DIR, "index.html"), encoding="utf-8") as fh:
        return HTMLResponse(add_links(fh.read()), status_code, {"Cache-Control": "no-store"})


def _serve_page(path: str) -> Response:
    """Sends the dashboard for a known address, the exact address for a near miss, or the dashboard with status 404."""
    page = resolve_page(get_catalog_df(), path)
    if page and page["path"] != path:
        return RedirectResponse(page["path"], status_code=307)
    return _dashboard(200 if page else 404)


def _add_pages(app: FastAPI, json_prefixes: tuple) -> None:
    """Adds the page addresses and the answer for addresses that do not exist."""

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def serve_root() -> Response:
        """Serves the homepage."""
        return _dashboard()

    @app.api_route("/index.html", methods=["GET", "HEAD"], include_in_schema=False)
    def serve_index_file() -> Response:
        """Leads the file name to the homepage; the raw file holds no data links."""
        return RedirectResponse("/", status_code=307)

    @app.api_route("/{brand}/produk", methods=["GET", "HEAD"], include_in_schema=False)
    @app.api_route("/{brand}/produk/{product}", methods=["GET", "HEAD"], include_in_schema=False)
    def serve_catalog_page(request: Request) -> Response:
        """Serves the product list of a brand and the review page of a product."""
        return _serve_page(request.url.path)

    @app.exception_handler(StarletteHTTPException)
    async def page_or_json_error(request: Request, exc: StarletteHTTPException) -> Response:
        """Answers an unknown page address with the dashboard; data requests and missing files keep their plain error."""
        path = request.url.path
        is_page = exc.status_code == 404 and request.method in ("GET", "HEAD") and not path.startswith(json_prefixes) and "." not in path.rsplit("/", 1)[-1]
        return _serve_page(path) if is_page else await http_exception_handler(request, exc)

    app.mount("/", StaticFiles(directory=FRONTEND_DIR), name="frontend")


@asynccontextmanager
async def _read_everything_first(app: FastAPI) -> AsyncIterator[None]:
    """Reads the catalog and the stored explanations before the first visitor, so that a crowd never waits for files."""
    familiar_words(get_catalog_df())
    load_shap_cache()
    for target in TARGET_CACHE_PATHS:
        load_target_cache(target, with_weights=config.RUN_MODEL_ON_REQUEST)
    yield


def create_app(public: bool, rate_limit: int = config.RATE_LIMIT_PER_MINUTE) -> FastAPI:
    """Builds the server; everything closed to the public is left out instead of merely refused."""
    closed = {"docs_url": None, "redoc_url": None, "openapi_url": None} if public else {}
    app = FastAPI(
        title="Sensereine - Analisis Kepercayaan Publik Kosmetik Halal",
        description="Aplikasi NLP IndoBERT & PartitionSHAP untuk Analisis Kepercayaan Publik terhadap Komunikasi UMKM Kosmetik Halal",
        version="2.0.0",
        lifespan=_read_everything_first,
        **closed,
    )
    cache = AnswerCache(config.ANSWER_CACHE_MB * 1024 * 1024) if public else None  # development can add products
    app.add_middleware(DataLinkGate, rate_limit=rate_limit, cache=cache)
    app.include_router(page_data_router, prefix=INTERNAL_PREFIX, include_in_schema=False)
    if public:
        app.add_middleware(BrowserProtection)  # not in development: /docs loads its scripts from a CDN
    else:
        app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
        app.include_router(page_data_router, prefix=API_PREFIX)
        app.include_router(development_router, prefix=API_PREFIX)
    _add_pages(app, (f"{INTERNAL_PREFIX}/",) if public else (f"{INTERNAL_PREFIX}/", "/api/"))
    return app


app = create_app(public=config.PUBLIC_MODE)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
