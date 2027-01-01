import asyncio
import logging
import sys
from typing import Any, Awaitable, Callable, Dict

import uvicorn
from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    ErrorEvent,
    MenuButtonWebApp,
    TelegramObject,
    WebAppInfo,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from api.server import app as fastapi_app, set_bot_instance
from config import API_HOST, API_PORT, BOT_TOKEN, DB_PATH, ENERGY_REGEN_PER_HOUR, WEBAPP_URL
from database import init_db, models
from handlers import (
    alliances_router,
    assassins_router,
    castle_router,
    dragons_router,
    quests_router,
    start_router,
    throne_router,
)
from utils import subscription

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


class SubscriptionMiddleware(BaseMiddleware):
    """Asosiy callback tugmalarida majburiy obunani tekshiradi."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery):
            cb_data = event.data or ""
            # Obuna tekshiruvi va admin to'lov tugmalarini o'tkazib yuborish
            if (
                cb_data == "check_subscription"
                or cb_data.startswith("approve_pay_")
                or cb_data.startswith("reject_pay_")
            ):
                return await handler(event, data)

            bot: Bot | None = data.get("bot")
            if bot and event.from_user:
                ok = await subscription.is_user_subscribed(bot, event.from_user.id)
                if not ok:
                    await event.answer(
                        "❌ Avval rasmiy kanal va guruhga obuna bo'ling!",
                        show_alert=True,
                    )
                    if event.message:
                        try:
                            await event.message.answer(
                                subscription.subscription_required_text(),
                                reply_markup=subscription.subscription_required_kb(),
                            )
                        except Exception:
                            pass
                    return None
        return await handler(event, data)


async def hourly_energy_job() -> None:
    try:
        updated = await models.regenerate_all_energy()
        logger.info("⚡ Soatlik energiya tiklandi (+%d): %d ta lord yangilandi.", ENERGY_REGEN_PER_HOUR, updated)
    except Exception as exc:
        logger.error("Energiya tiklash job xatosi: %s", exc)


async def on_error(event: ErrorEvent) -> None:
    logger.exception("Botda kutilmagan xatolik: %s", event.exception)


async def setup_bot_ui(bot: Bot) -> None:
    await bot.set_my_commands([
        BotCommand(command="start", description="🏠 Bosh menyu / Ro'yxatdan o'tish"),
    ])
    if WEBAPP_URL and WEBAPP_URL.startswith("https://"):
        try:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="⚔️ Vesteros",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            )
            logger.info("🗺️ Pastki Menu WebApp tugmasi o'rnatildi: %s", WEBAPP_URL)
        except Exception as e:
            logger.warning("MenuButtonWebApp o'rnatish xatosi: %s", e)


async def run_fastapi() -> None:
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
        logger.error("❌ BOT_TOKEN topilmadi!")
        return

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    set_bot_instance(bot)

    dp = Dispatcher(storage=MemoryStorage())
    dp.callback_query.middleware(SubscriptionMiddleware())

    dp.include_router(start_router)
    dp.include_router(castle_router)
    dp.include_router(throne_router)
    dp.include_router(assassins_router)
    dp.include_router(alliances_router)
    dp.include_router(dragons_router)
    dp.include_router(quests_router)
    dp.errors.register(on_error)

    await setup_bot_ui(bot)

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
        set_bot_instance(None)
        scheduler.shutdown(wait=False)
        await bot.session.close()


async def main() -> None:
    await init_db()
    logger.info("✅ Ma'lumotlar bazasi tayyor: %s", DB_PATH)

    tasks = [asyncio.create_task(run_fastapi())]
    if BOT_TOKEN:
        tasks.append(asyncio.create_task(run_bot()))
    else:
        logger.warning("⚠️ BOT_TOKEN bo'sh — faqat FastAPI serveri ishga tushirildi.")

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Dastur to'xtatildi.")
