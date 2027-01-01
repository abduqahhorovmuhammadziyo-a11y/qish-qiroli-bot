import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qsl

from aiogram import Bot
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import (
    BOT_TOKEN,
    BOT_USERNAME,
    CREATE_ALLIANCE_COST,
    CREATE_ALLIANCE_PRICE_UZS,
    DB_PATH,
    DEBUG,
    DRAGONS_CATALOG,
    PAYMENT_CARD_HOLDER,
    PAYMENT_CARD_NUMBER,
)
from database import init_db, models
from utils import chronicles

BASE_DIR = Path(__file__).resolve().parent.parent
WEBAPP_DIR = BASE_DIR / "webapp"

_bot_instance: Optional[Bot] = None


def set_bot_instance(bot: Optional[Bot]) -> None:
    global _bot_instance
    _bot_instance = bot


def verify_telegram_init_data(init_data: str) -> Optional[int]:
    """Telegram WebApp initData HMAC-SHA256 imzosini tekshirib, user_id qaytaradi."""
    if not init_data or not BOT_TOKEN:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = pairs.pop("hash", "")
        if not received_hash:
            return None

        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
        computed_hash = hmac.new(
            secret_key, data_check_string.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(computed_hash, received_hash):
            return None

        user_raw = pairs.get("user", "")
        if not user_raw:
            return None
        user_obj = json.loads(user_raw)
        uid = int(user_obj.get("id", 0))
        return uid if uid > 0 else None
    except Exception:
        return None


def resolve_user_id(init_data: Optional[str], fallback_user_id: int) -> int:
    """
    Haqiqiy user_id ni X-Telegram-Init-Data dan oladi.
    Agar initData bo'sh bo'lsa, faqat DEBUG=1 rejimida fallback_user_id ga ruxsat beradi.
    """
    if init_data:
        verified = verify_telegram_init_data(init_data)
        if verified:
            return verified
        raise HTTPException(status_code=401, detail="Noto'g'ri Telegram initData imzosi!")

    if DEBUG and fallback_user_id > 0:
        return fallback_user_id

    raise HTTPException(status_code=401, detail="Telegram autentifikatsiyasi (X-Telegram-Init-Data) talab qilinadi!")


app = FastAPI(
    title="Shadow of the Dragon: Westeros API",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CollectReq(BaseModel):
    user_id: int = Field(default=0, ge=0)


class UpgradeReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    action: str
    key: str = ""


class AttackThroneReq(BaseModel):
    user_id: int = Field(default=0, ge=0)


class EspionageReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    target_id: int = Field(gt=0)
    action: str


class BuyDragonReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    dragon_code: str


class AllianceReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    action: str
    alliance_id: Optional[int] = None
    name: str = ""


class BuildStartReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    building_type: str


class BuildFinishReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    building_type: str


class BuyBuilderReq(BaseModel):
    user_id: int = Field(default=0, ge=0)


class TrainTroopsReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    troop_type: str = "infantry"
    count: int = Field(default=100, gt=0)


class ClaimQuestReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    quest_code: str


class OpenChestReq(BaseModel):
    user_id: int = Field(default=0, ge=0)
    chest_type: str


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
        "debug_mode": DEBUG,
    }


@app.get("/api/state")
async def api_state(
    user_id: int = Query(default=0, ge=0),
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> Dict[str, Any]:
    verified_uid = resolve_user_id(x_telegram_init_data, user_id)
    data = await models.get_webapp_state(user_id=verified_uid)
    data["bot_username"] = BOT_USERNAME
    data["alliance_prices"] = {
        "gold": CREATE_ALLIANCE_COST,
        "uzs": CREATE_ALLIANCE_PRICE_UZS,
    }
    return data


@app.get("/api/dragons")
async def api_dragons() -> Dict[str, Any]:
    return {
        "dragons": DRAGONS_CATALOG,
        "payment_card": {"number": PAYMENT_CARD_NUMBER, "holder": PAYMENT_CARD_HOLDER},
        "bot_username": BOT_USERNAME,
    }


@app.post("/api/collect")
async def api_collect(
    req: CollectReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, amount, new_gold, msg = await models.collect_castle_gold(uid)
    return JSONResponse({
        "ok": ok, "amount": amount, "gold": new_gold, "message": msg,
        "state": await models.get_webapp_state(uid),
    })


@app.post("/api/upgrade")
async def api_upgrade(
    req: UpgradeReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    if req.action == "building":
        ok, msg, _ = await models.upgrade_building(uid, req.key)
    elif req.action == "recruit":
        ok, msg, _ = await models.recruit_troops(uid, req.key)
    elif req.action == "spy":
        ok, msg = await models.hire_spy(uid)
    elif req.action == "assassin":
        ok, msg = await models.hire_assassin(uid)
    elif req.action == "counter_intel":
        ok, msg = await models.upgrade_counter_intel(uid)
    elif req.action == "dragon_lvlup":
        try:
            ok, msg = await models.level_up_dragon(uid, int(req.key))
        except ValueError:
            ok, msg = False, "Noto'g'ri ajdarho ID."
    else:
        ok, msg = False, "Noma'lum amal."

    return JSONResponse({"ok": ok, "message": msg, "state": await models.get_webapp_state(uid)})


@app.post("/api/attack_throne")
async def api_attack_throne(
    req: AttackThroneReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    result = await models.attack_throne(uid)
    if result.get("ok") and result.get("won"):
        attacker = await models.get_user(uid)
        await chronicles.post_throne_captured(
            _bot_instance,
            result["attacker_name"],
            result["attacker_house"],
            attacker.get("alliance_name") if attacker else None,
        )
    return JSONResponse({**result, "state": await models.get_webapp_state(uid)})


@app.post("/api/espionage")
async def api_espionage(
    req: EspionageReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    if req.action == "spy":
        result = await models.perform_spy_mission(uid, req.target_id)
    else:
        result = await models.perform_assassination(uid, req.target_id, req.action)
        if result.get("ok") and result.get("success"):
            await chronicles.post_assassination_success(
                _bot_instance,
                result["target"]["house_name"],
                result["outcome_text"],
            )
    return JSONResponse({**result, "state": await models.get_webapp_state(uid)})


@app.post("/api/buy_dragon")
async def api_buy_dragon(
    req: BuyDragonReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg = await models.buy_gold_dragon(uid, req.dragon_code)
    return JSONResponse({"ok": ok, "message": msg, "state": await models.get_webapp_state(uid)})


@app.post("/api/alliance")
async def api_alliance(
    req: AllianceReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    if req.action == "join" and req.alliance_id:
        alliance = await models.get_alliance_by_id(req.alliance_id)
        if not alliance:
            ok, msg = False, "Ittifoq topilmadi."
        else:
            await models.set_user_alliance(uid, req.alliance_id)
            ok, msg = True, f"{alliance['name']} ittifoqiga qo'shildingiz!"
    elif req.action == "leave":
        await models.set_user_alliance(uid, None)
        ok, msg = True, "Siz ittifoqdan chiqdingiz (Betaraf)."
    elif req.action == "create":
        ok, msg, _ = await models.create_alliance(uid, req.name)
        if ok:
            creator = await models.get_user(uid)
            if creator:
                await chronicles.post_alliance_created(
                    _bot_instance,
                    creator["lord_name"],
                    creator["house_name"],
                    req.name.strip(),
                )
    else:
        ok, msg = False, "Noto'g'ri ittifoq amali."

    return JSONResponse({"ok": ok, "message": msg, "state": await models.get_webapp_state(uid)})


@app.post("/api/build_start")
async def api_build_start(
    req: BuildStartReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg, meta = await models.start_building_upgrade(uid, req.building_type)
    return JSONResponse({"ok": ok, "message": msg, **meta, "state": await models.get_webapp_state(uid)})


@app.post("/api/build_finish_instant")
async def api_build_finish_instant(
    req: BuildFinishReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg = await models.finish_upgrade_instant(uid, req.building_type)
    return JSONResponse({"ok": ok, "message": msg, "state": await models.get_webapp_state(uid)})


@app.post("/api/buy_builder")
async def api_buy_builder(
    req: BuyBuilderReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg = await models.buy_second_builder(uid)
    return JSONResponse({"ok": ok, "message": msg, "state": await models.get_webapp_state(uid)})


@app.post("/api/train_troops")
async def api_train_troops(
    req: TrainTroopsReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg, meta = await models.recruit_troops_manual(uid, req.troop_type, req.count)
    return JSONResponse({"ok": ok, "message": msg, **meta, "state": await models.get_webapp_state(uid)})


@app.post("/api/claim_quest")
async def api_claim_quest(
    req: ClaimQuestReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg = await models.claim_daily_quest(uid, req.quest_code)
    return JSONResponse({"ok": ok, "message": msg, "state": await models.get_webapp_state(uid)})


@app.post("/api/open_chest")
async def api_open_chest(
    req: OpenChestReq,
    x_telegram_init_data: Optional[str] = Header(default=None, alias="X-Telegram-Init-Data"),
) -> JSONResponse:
    uid = resolve_user_id(x_telegram_init_data, req.user_id)
    ok, msg, reward = await models.open_chest(uid, req.chest_type)
    return JSONResponse({"ok": ok, "message": msg, "reward": reward, "state": await models.get_webapp_state(uid)})


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(WEBAPP_DIR / "index.html")


if WEBAPP_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR)), name="static")
