import asyncio
import logging
import sys

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, ErrorEvent
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from api.server import app as fastapi_app
from config import API_HOST, API_PORT, BOT_TOKEN, ENERGY_REGEN_PER_HOUR
from database import init_db, models
from handlers import (
    alliances_router,
    assassins_router,
    castle_router,
    dragons_router,
    start_router,
    throne_router,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def hourly_energy_job() -> None:
    """Har soatda barcha lordlarning energiyasini +10 tiklash (max 100)."""
    try:
        updated = await models.regenerate_all_energy()
        logger.info("⚡ Soatlik energiya tiklandi (+%d): %d ta lord yangilandi.", ENERGY_REGEN_PER_HOUR, updated)
    except Exception as exc:
        logger.error("Energiya tiklash job xatosi: %s", exc)


async def on_error(event: ErrorEvent) -> None:
    logger.exception("Botda kutilmagan xatolik: %s", event.exception)


async def setup_bot_commands(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="🏠 Bosh menyu / Ro'yxatdan o'tish"),
    ]
    await bot.set_my_commands(commands)


async def run_fastapi() -> None:
    """FastAPI (Telegram Mini App backend) serverini bot bilan parallel ishga tushirish."""
    config = uvicorn.Config(
        fastapi_app,
        host=API_HOST,
        port=API_PORT,
        log_level="info",
    )
    server = uvicorn.Server(config)
    logger.info("🌐 FastAPI Mini App serveri ishga tushmoqda: http://%s:%d", API_HOST, API_PORT)
    await server.serve()


async def run_bot() -> None:
    if not BOT_TOKEN:
        logger.error(
            "❌ BOT_TOKEN topilmadi! .env fayliga BOT_TOKEN qiymatini kiriting."
        )
        return

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(start_router)
    dp.include_router(castle_router)
    dp.include_router(throne_router)
    dp.include_router(assassins_router)
    dp.include_router(alliances_router)
    dp.include_router(dragons_router)
    dp.errors.register(on_error)

    await setup_bot_commands(bot)

    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        hourly_energy_job,
        trigger="interval",
        hours=1,
        id="hourly_energy_regen",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("⏱️ APScheduler ishga tushdi (soatlik energiya tiklash faol).")
    logger.info("🐉 Shadow of the Dragon: Westeros boti ishga tushdi!")

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()


async def main() -> None:
    await init_db()
    logger.info("✅ Ma'lumotlar bazasi tayyor.")

    tasks = [asyncio.create_task(run_fastapi())]
    if BOT_TOKEN:
        tasks.append(asyncio.create_task(run_bot()))
    else:
        logger.warning("⚠️ BOT_TOKEN bo'sh — faqat FastAPI Mini App serveri ishga tushirildi.")

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Dastur to'xtatildi.")
