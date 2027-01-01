import logging
import math
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from database import models
from utils import texts

logger = logging.getLogger(__name__)
router = Router(name="quests")


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("quests edit_text xatosi: %s", e)


async def render_quests_and_chests(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    quests = await models.get_daily_quests(callback.from_user.id)
    chests = await models.get_chest_status(callback.from_user.id)

    lines = [
        "🎁 <b>KUNLIK TOPSHIRIQLAR VA SANDIQLAR</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    rows = []
    for q in quests:
        status = "✅ Olindi" if q["claimed"] else (f"🟢 {q['progress']}/{q['target']}" if q["completed"] else f"⏳ {q['progress']}/{q['target']}")
        rew = f"+{q['reward_gold']}🪙" + (f" +{q['reward_energy']}⚡" if q["reward_energy"] else "")
        lines.append(f"• <b>{q['title']}</b> ({status})\n   └ {q['desc']} → <i>{rew}</i>")
        if q["completed"] and not q["claimed"]:
            rows.append([InlineKeyboardButton(text=f"🎁 Mukofotni Olish: {q['title']}", callback_data=f"quest:claim:{q['quest_code']}")])

    lines.append("\n━━━━━━━━━━━━━━━━━━━━\n<b>Resurs Sandiqlari:</b>")
    if chests["free_ready"]:
        lines.append("• 📦 <b>Yog'och Sandiq:</b> 🟢 TAYYOR! (Bepul)")
        free_btn = InlineKeyboardButton(text="📦 Bepul Sandiqni Ochish", callback_data="chest:open:free")
    else:
        mins = max(1, math.ceil(chests["free_remaining_seconds"] / 60))
        lines.append(f"• 📦 <b>Yog'och Sandiq:</b> ⏳ {mins} daqiqa qoldi")
        free_btn = InlineKeyboardButton(text=f"📦 Kutish ({mins} daq)", callback_data="noop")

    lines.append(f"• 👑 <b>Qirollik Sandig'i:</b> {chests['royal_cost']:,} 🪙")
    rows.append([free_btn])
    rows.append([InlineKeyboardButton(text=f"👑 Qirollik Sandig'i ({chests['royal_cost']:,}🪙)", callback_data="chest:open:royal")])
    rows.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")])

    await safe_edit_text(
        callback.message,
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data == "menu:quests")
async def cb_quests_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    await render_quests_and_chests(callback)


@router.callback_query(F.data.startswith("quest:claim:"))
async def cb_claim_quest(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    qcode = (callback.data or "").split(":")[-1]
    ok, msg = await models.claim_daily_quest(callback.from_user.id, qcode)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_quests_and_chests(callback)


@router.callback_query(F.data.startswith("chest:open:"))
async def cb_open_chest(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    ctype = (callback.data or "").split(":")[-1]
    ok, msg, _rew = await models.open_chest(callback.from_user.id, ctype)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_quests_and_chests(callback)
