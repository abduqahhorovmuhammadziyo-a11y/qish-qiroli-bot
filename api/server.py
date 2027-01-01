from pathlib import Path
from typing import Any, Dict, Optional

from aiogram import Bot
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import BOT_USERNAME, DB_PATH, DRAGONS_CATALOG, PAYMENT_CARD_HOLDER, PAYMENT_CARD_NUMBER
from database import init_db, models
from utils import chronicles

BASE_DIR = Path(__file__).resolve().parent.parent
WEBAPP_DIR = BASE_DIR / "webapp"

_bot_instance: Optional[Bot] = None


def set_bot_instance(bot: Optional[Bot]) -> None:
    """FastAPI endpointlaridan Syujet kanaliga xronika yuborish uchun Bot ulaydi."""
    global _bot_instance
    _bot_instance = bot


app = FastAPI(
    title="Shadow of the Dragon: Westeros API",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CollectReq(BaseModel):
    user_id: int = Field(gt=0)


class UpgradeReq(BaseModel):
    user_id: int = Field(gt=0)
    action: str  # "building" | "recruit" | "spy" | "assassin" | "counter_intel" | "dragon_lvlup"
    key: str = ""  # building_key / pack_key / dragon_id


class AttackThroneReq(BaseModel):
    user_id: int = Field(gt=0)


class EspionageReq(BaseModel):
    user_id: int = Field(gt=0)
    target_id: int = Field(gt=0)
    action: str  # "spy" | "steal_gold" | "kill_commander" | "wound_dragon"


class BuyDragonReq(BaseModel):
    user_id: int = Field(gt=0)
    dragon_code: str


class AllianceReq(BaseModel):
    user_id: int = Field(gt=0)
    action: str  # "join" | "leave" | "create"
    alliance_id: Optional[int] = None
    name: str = ""


class BuildStartReq(BaseModel):
    user_id: int = Field(gt=0)
    building_type: str


class BuildFinishReq(BaseModel):
    user_id: int = Field(gt=0)
    building_type: str


class BuyBuilderReq(BaseModel):
    user_id: int = Field(gt=0)


class TrainTroopsReq(BaseModel):
    user_id: int = Field(gt=0)
    troop_type: str = "infantry"  # infantry | archer | cavalry
    count: int = Field(default=100, gt=0)


class ClaimQuestReq(BaseModel):
    user_id: int = Field(gt=0)
    quest_code: str


class OpenChestReq(BaseModel):
    user_id: int = Field(gt=0)
    chest_type: str  # free | royal


@app.on_event("startup")
async def _startup() -> None:
    await init_db()


@app.get("/api/health")
async def api_health() -> Dict[str, Any]:
    users = await models.get_all_user_ids()
    return {
        "status": "online",
        "game": "Shadow of the Dragon: Westeros",
        "db_path": str(DB_PATH),
        "db_exists": DB_PATH.exists(),
        "data_dir_exists": Path("/data").is_dir(),
        "users_count": len(users),
    }


@app.get("/api/state")
async def api_state(user_id: int = Query(default=0, ge=0)) -> Dict[str, Any]:
    data = await models.get_webapp_state(user_id=user_id)
    data["bot_username"] = BOT_USERNAME
    return data


@app.get("/api/dragons")
async def api_dragons() -> Dict[str, Any]:
    return {
        "dragons": DRAGONS_CATALOG,
        "payment_card": {
            "number": PAYMENT_CARD_NUMBER,
            "holder": PAYMENT_CARD_HOLDER,
        },
        "bot_username": BOT_USERNAME,
    }


@app.post("/api/collect")
async def api_collect(req: CollectReq) -> JSONResponse:
    ok, amount, new_gold, msg = await models.collect_castle_gold(req.user_id)
    return JSONResponse({
        "ok": ok,
        "amount": amount,
        "gold": new_gold,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/upgrade")
async def api_upgrade(req: UpgradeReq) -> JSONResponse:
    if req.action == "building":
        ok, msg, _ = await models.upgrade_building(req.user_id, req.key)
    elif req.action == "recruit":
        ok, msg, _ = await models.recruit_troops(req.user_id, req.key)
    elif req.action == "spy":
        ok, msg = await models.hire_spy(req.user_id)
    elif req.action == "assassin":
        ok, msg = await models.hire_assassin(req.user_id)
    elif req.action == "counter_intel":
        ok, msg = await models.upgrade_counter_intel(req.user_id)
    elif req.action == "dragon_lvlup":
        try:
            ok, msg = await models.level_up_dragon(req.user_id, int(req.key))
        except ValueError:
            ok, msg = False, "Noto'g'ri ajdarho ID."
    else:
        ok, msg = False, "Noma'lum amal."

    return JSONResponse({
        "ok": ok,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/attack_throne")
async def api_attack_throne(req: AttackThroneReq) -> JSONResponse:
    result = await models.attack_throne(req.user_id)
    if result.get("ok") and result.get("won"):
        attacker = await models.get_user(req.user_id)
        await chronicles.post_throne_captured(
            _bot_instance,
            result["attacker_name"],
            result["attacker_house"],
            attacker.get("alliance_name") if attacker else None,
        )
    return JSONResponse({
        **result,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/espionage")
async def api_espionage(req: EspionageReq) -> JSONResponse:
    if req.action == "spy":
        result = await models.perform_spy_mission(req.user_id, req.target_id)
    else:
        result = await models.perform_assassination(req.user_id, req.target_id, req.action)
        if result.get("ok") and result.get("success"):
            await chronicles.post_assassination_success(
                _bot_instance,
                result["target"]["house_name"],
                result["outcome_text"],
            )
    return JSONResponse({
        **result,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/buy_dragon")
async def api_buy_dragon(req: BuyDragonReq) -> JSONResponse:
    ok, msg = await models.buy_gold_dragon(req.user_id, req.dragon_code)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/alliance")
async def api_alliance(req: AllianceReq) -> JSONResponse:
    if req.action == "join" and req.alliance_id:
        alliance = await models.get_alliance_by_id(req.alliance_id)
        if not alliance:
            ok, msg = False, "Ittifoq topilmadi."
        else:
            await models.set_user_alliance(req.user_id, req.alliance_id)
            ok, msg = True, f"{alliance['name']} ittifoqiga qo'shildingiz!"
    elif req.action == "leave":
        await models.set_user_alliance(req.user_id, None)
        ok, msg = True, "Siz ittifoqdan chiqdingiz (Betaraf)."
    elif req.action == "create":
        ok, msg, _ = await models.create_alliance(req.user_id, req.name)
        if ok:
            creator = await models.get_user(req.user_id)
            if creator:
                await chronicles.post_alliance_created(
                    _bot_instance,
                    creator["lord_name"],
                    creator["house_name"],
                    req.name.strip(),
                )
    else:
        ok, msg = False, "Noto'g'ri ittifoq amali."

    return JSONResponse({
        "ok": ok,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/build_start")
async def api_build_start(req: BuildStartReq) -> JSONResponse:
    ok, msg, meta = await models.start_building_upgrade(req.user_id, req.building_type)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        **meta,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/build_finish_instant")
async def api_build_finish_instant(req: BuildFinishReq) -> JSONResponse:
    ok, msg = await models.finish_upgrade_instant(req.user_id, req.building_type)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/buy_builder")
async def api_buy_builder(req: BuyBuilderReq) -> JSONResponse:
    ok, msg = await models.buy_second_builder(req.user_id)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/train_troops")
async def api_train_troops(req: TrainTroopsReq) -> JSONResponse:
    ok, msg, meta = await models.recruit_troops_manual(req.user_id, req.troop_type, req.count)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        **meta,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/claim_quest")
async def api_claim_quest(req: ClaimQuestReq) -> JSONResponse:
    ok, msg = await models.claim_daily_quest(req.user_id, req.quest_code)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.post("/api/open_chest")
async def api_open_chest(req: OpenChestReq) -> JSONResponse:
    ok, msg, reward = await models.open_chest(req.user_id, req.chest_type)
    return JSONResponse({
        "ok": ok,
        "message": msg,
        "reward": reward,
        "state": await models.get_webapp_state(req.user_id),
    })


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(WEBAPP_DIR / "index.html")


if WEBAPP_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR)), name="static")
