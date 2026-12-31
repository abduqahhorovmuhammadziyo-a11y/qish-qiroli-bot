import logging
import math
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, Message

from database import models
from keyboards import inline
from utils import chronicles, texts

logger = logging.getLogger(__name__)
router = Router(name="assassins")

TARGETS_PER_PAGE = 6


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("assassins edit_text xatosi: %s", e)


async def render_assassins_menu(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    castle = await models.get_castle(callback.from_user.id)
    if not user or not castle:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    if int(castle["assassin_guild_level"]) < 1:
        await safe_edit_text(
            callback.message,
            texts.assassin_locked_text(user),
            reply_markup=inline.assassin_locked_kb(),
        )
        return

    await safe_edit_text(
        callback.message,
        texts.assassin_menu_text(user, castle),
        reply_markup=inline.assassin_menu_kb(int(user.get("counter_intel_level") or 1)),
    )


async def notify_victim(bot: Bot, victim_id: int, message_text: str) -> None:
    try:
        await bot.send_message(chat_id=victim_id, text=message_text)
    except (TelegramForbiddenError, TelegramBadRequest):
        pass
    except Exception as e:
        logger.debug("notify_victim xatosi: %s", e)


@router.callback_query(F.data == "menu:assassins")
async def cb_assassins_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    await render_assassins_menu(callback)


@router.callback_query(F.data.startswith("ass:hire:"))
async def cb_hire(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    kind = (callback.data or "").split(":")[-1]
    if kind == "spy":
        ok, msg = await models.hire_spy(callback.from_user.id)
    elif kind == "assassin":
        ok, msg = await models.hire_assassin(callback.from_user.id)
    elif kind == "ci":
        ok, msg = await models.upgrade_counter_intel(callback.from_user.id)
    else:
        await callback.answer("Noma'lum amal.", show_alert=True)
        return

    await callback.answer(msg, show_alert=True)
    if ok:
        await render_assassins_menu(callback)


@router.callback_query(F.data.startswith("ass:targets:"))
async def cb_targets_list(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user or not callback.message:
        return
    parts = (callback.data or "").split(":")
    action = parts[2] if len(parts) > 2 else "spy"
    try:
        page = int(parts[3]) if len(parts) > 3 else 1
    except ValueError:
        page = 1

    targets = await models.get_target_lords(callback.from_user.id, limit=60)
    if not targets:
        await safe_edit_text(
            callback.message,
            "👁️ <b>Hozircha Vesterosda boshqa lordlar yo'q.</b>",
            reply_markup=inline.assassin_menu_kb(1),
        )
        return

    total_pages = max(1, math.ceil(len(targets) / TARGETS_PER_PAGE))
    page = max(1, min(page, total_pages))
    start = (page - 1) * TARGETS_PER_PAGE
    page_targets = targets[start : start + TARGETS_PER_PAGE]

    title = (
        "👁️ <b>JOSUSLIK UCHUN NISHON TANLANG</b>"
        if action == "spy"
        else "🩸 <b>SUIQASD UCHUN NISHON TANLANG</b>"
    )
    await safe_edit_text(
        callback.message,
        f"{title}\n<i>Sahifa {page}/{total_pages}</i>",
        reply_markup=inline.targets_pagination_kb(page_targets, action, page, total_pages),
    )


@router.callback_query(F.data.startswith("ass:do_spy:"))
async def cb_do_spy(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.from_user or not callback.message:
        return
    try:
        target_id = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Noto'g'ri nishon.", show_alert=True)
        return

    result = await models.perform_spy_mission(callback.from_user.id, target_id)
    if not result.get("ok"):
        await callback.answer(result.get("reason", "Xatolik."), show_alert=True)
        return

    if result["success"]:
        await callback.answer("👁️ Razvedka muvaffaqiyatli!", show_alert=True)
    else:
        await callback.answer("🚨 Josus qo'lga tushdi!", show_alert=True)
        await notify_victim(
            bot,
            target_id,
            f"🚨 <b>DIQQAT!</b> Sizning qal'angizda <b>{texts.esc(result['attacker_house'])}</b> josusi ushlandi!",
        )

    await safe_edit_text(
        callback.message,
        texts.spy_report_text(result),
        reply_markup=inline.back_to_main_kb(),
    )


@router.callback_query(F.data.startswith("ass:pick_kill:"))
async def cb_pick_kill_mission(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.message:
        return
    try:
        target_id = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Noto'g'ri nishon.", show_alert=True)
        return

    target = await models.get_user(target_id)
    if not target:
        await callback.answer("Lord topilmadi.", show_alert=True)
        return

    await safe_edit_text(
        callback.message,
        f"🩸 <b>SUIQASD NISHONI: Lord {texts.esc(target['lord_name'])}</b> [{texts.esc(target['house_name'])}]\n\n"
        "<i>Assasin qanday topshiriq bajarsin? (1 Assasin + 30 ⚡ sarflanadi)</i>",
        reply_markup=inline.kill_mission_kb(target_id),
    )


@router.callback_query(F.data.startswith("ass:exec:"))
async def cb_exec_assassination(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.from_user or not callback.message:
        return
    parts = (callback.data or "").split(":")
    try:
        target_id = int(parts[2])
        mission_type = parts[3]
    except (ValueError, IndexError):
        await callback.answer("Noto'g'ri topshiriq.", show_alert=True)
        return

    result = await models.perform_assassination(callback.from_user.id, target_id, mission_type)
    if not result.get("ok"):
        await callback.answer(result.get("reason", "Xatolik."), show_alert=True)
        return

    if result["success"]:
        await callback.answer("🩸 Suiqasd muvaffaqiyatli!", show_alert=True)
        await chronicles.post_assassination_success(
            bot,
            result["target"]["house_name"],
            result["outcome_text"],
        )
        await notify_victim(
            bot,
            target_id,
            f"🩸 <b>DIQQAT! QAL'ANGIZGA SUIQASD UYUSHTIRILDI!</b>\n\n"
            f"Natija: {result['outcome_text']}",
        )
    else:
        await callback.answer("❌ Assasin halok bo'ldi!", show_alert=True)
        await notify_victim(
            bot,
            target_id,
            f"🛡️ <b>QAL'ANGIZ HIMOYA QILINDI!</b>\n"
            f"<b>{texts.esc(result['attacker_house'])}</b> tomonidan yuborilgan suiqasdchi "
            "soqchilaringiz tomonidan yo'q qilindi!",
        )

    await safe_edit_text(
        callback.message,
        texts.assassination_result_text(result),
        reply_markup=inline.back_to_main_kb(),
    )
