import logging
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from database import models
from keyboards import inline
from utils import texts

logger = logging.getLogger(__name__)
router = Router(name="castle")


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("castle edit_text xatosi: %s", e)


async def render_castle_overview(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    castle = await models.get_castle(callback.from_user.id)
    if not user or not castle:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    pending_gold, elapsed_minutes, income_per_hour = models.calculate_pending_gold(
        int(castle["mine_level"]),
        castle["last_collected"],
        user["house_name"],
    )
    text = texts.castle_overview_text(user, castle, pending_gold, elapsed_minutes, income_per_hour)
    kb = inline.castle_menu_kb(pending_gold)
    await safe_edit_text(callback.message, text, reply_markup=kb)


async def render_upgrades_menu(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    castle = await models.get_castle(callback.from_user.id)
    if not user or not castle:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    await safe_edit_text(
        callback.message,
        texts.upgrade_menu_text(user, castle),
        reply_markup=inline.upgrades_kb(user, castle),
    )


async def render_recruit_menu(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    castle = await models.get_castle(callback.from_user.id)
    if not user or not castle:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    await safe_edit_text(
        callback.message,
        texts.recruit_menu_text(user, castle),
        reply_markup=inline.recruit_kb(user, castle),
    )


@router.callback_query(F.data == "menu:castle")
async def cb_castle_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    await render_castle_overview(callback)


@router.callback_query(F.data == "castle:collect")
async def cb_collect_gold(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    ok, _amount, _new_gold, msg = await models.collect_castle_gold(callback.from_user.id)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_castle_overview(callback)


@router.callback_query(F.data == "castle:upgrades")
async def cb_upgrades_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    await render_upgrades_menu(callback)


@router.callback_query(F.data.startswith("castle:up:"))
async def cb_upgrade_building(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    building_key = (callback.data or "").split(":")[-1]
    ok, msg, _meta = await models.upgrade_building(callback.from_user.id, building_key)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_upgrades_menu(callback)


@router.callback_query(F.data == "castle:recruit")
async def cb_recruit_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    await render_recruit_menu(callback)


@router.callback_query(F.data.startswith("castle:rec:"))
async def cb_recruit_pack(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    pack_key = (callback.data or "").split(":")[-1]
    ok, msg, _meta = await models.recruit_troops(callback.from_user.id, pack_key)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_recruit_menu(callback)
