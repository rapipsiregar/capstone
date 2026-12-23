"""
CHARM FastAPI Entrypoint.
Mounts /api/v1 REST endpoints and serves the frontend Web Dashboard directly when present (<= 256 LOC).
"""

import os
from typing import Any
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.api.routes import router as api_router

app = FastAPI(
    title="CHARM - Analisis Kepercayaan Publik Kosmetik Halal",
    description="Aplikasi NLP IndoBERT & PartitionSHAP untuk Analisis Kepercayaan Publik terhadap Komunikasi UMKM Kosmetik Halal",
    version="2.0.0",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")


@app.get("/", include_in_schema=False)
def serve_root() -> Any:
    """Serves the main Web Dashboard HTML entrypoint or JSON service status fallback."""
    index_file = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})
    return {"service": "CHARM Halal Cosmetics NLP & XAI API", "status": "online", "version": "2.0.0"}


if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
