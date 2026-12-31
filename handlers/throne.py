import asyncio
import logging
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, Message

from config import ANNOUNCE_CHAT_ID
from database import models
from keyboards import inline
from utils import chronicles, texts

logger = logging.getLogger(__name__)
router = Router(name="throne")


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("throne edit_text xatosi: %s", e)


async def broadcast_throne_capture(bot: Bot, attacker_id: int, result: dict) -> None:
    """Taxt egallanganda kanal/guruhga va barcha o'yinchilarga e'lon yuborish."""
    announcement = texts.throne_announcement_text(result)

    if ANNOUNCE_CHAT_ID:
        try:
            await bot.send_message(chat_id=ANNOUNCE_CHAT_ID, text=announcement)
        except Exception as e:
            logger.warning("Kanal/guruhga e'lon yuborishda xatolik: %s", e)

    old_holder_id = result.get("old_holder_id")
    user_ids = await models.get_all_user_ids()
    for uid in user_ids:
        if uid == attacker_id:
            continue
        msg = announcement
        if old_holder_id and uid == old_holder_id:
            msg = (
                "⚔️ <b>DIQQAT! SIZ TEMIR TAXTDAN AG'DARILDINGIZ!</b>\n\n"
                + announcement
            )
        try:
            await bot.send_message(chat_id=uid, text=msg)
            await asyncio.sleep(0.03)
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
        except Exception as e:
            logger.debug("Broadcast xatosi (%s): %s", uid, e)


@router.callback_query(F.data == "menu:throne")
async def cb_throne_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    throne = await models.get_throne_state()
    is_holder = throne.get("holder_id") == user["user_id"]
    await safe_edit_text(
        callback.message,
        texts.throne_overview_text(user, throne),
        reply_markup=inline.throne_menu_kb(is_holder),
    )


@router.callback_query(F.data == "throne:attack")
async def cb_throne_attack(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.from_user or not callback.message:
        return

    result = await models.attack_throne(callback.from_user.id)
    if not result.get("ok"):
        await callback.answer(result.get("reason", "Yurish amalga oshmadi."), show_alert=True)
        return

    if result["won"]:
        await callback.answer("👑 G'ALABA! Temir Taxt sizniki!", show_alert=True)
        attacker = await models.get_user(callback.from_user.id)
        asyncio.create_task(broadcast_throne_capture(bot, callback.from_user.id, result))
        asyncio.create_task(
            chronicles.post_throne_captured(
                bot,
                result["attacker_name"],
                result["attacker_house"],
                attacker.get("alliance_name") if attacker else None,
            )
        )
    else:
        await callback.answer("⚔️ Yurish mag'lubiyat bilan yakunlandi.", show_alert=True)

    await safe_edit_text(
        callback.message,
        texts.throne_battle_result_text(result),
        reply_markup=inline.throne_menu_kb(is_holder=result["won"]),
    )


@router.callback_query(F.data == "menu:ranking")
async def cb_season_ranking(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.message:
        return
    ranking = await models.get_season_ranking(limit=10)
    await safe_edit_text(
        callback.message,
        texts.season_ranking_text(ranking),
        reply_markup=inline.ranking_kb(),
    )
