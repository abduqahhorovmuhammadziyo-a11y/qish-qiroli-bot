from pathlib import Path
from typing import Any, Dict
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import DRAGONS_CATALOG
from database import init_db, models

BASE_DIR = Path(__file__).resolve().parent.parent
WEBAPP_DIR = BASE_DIR / "webapp"

app = FastAPI(
    title="Shadow of the Dragon: Westeros API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _startup() -> None:
    await init_db()


@app.get("/api/health")
async def api_health() -> Dict[str, Any]:
    return {"status": "online", "game": "Shadow of the Dragon: Westeros"}


@app.get("/api/state")
async def api_state(user_id: int = Query(default=0, ge=0)) -> Dict[str, Any]:
    """Foydalanuvchi, Qirollik Bandargohi, xaritadagi qal'alar va Top-20 reyting."""
    return await models.get_webapp_state(user_id=user_id)


@app.get("/api/dragons")
async def api_dragons() -> Dict[str, Any]:
    """Barcha ajdarholar katalogi va narxlari."""
    return {"dragons": DRAGONS_CATALOG}


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(WEBAPP_DIR / "index.html")


if WEBAPP_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR)), name="static")
