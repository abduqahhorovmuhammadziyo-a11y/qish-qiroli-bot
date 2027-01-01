import logging
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import TROOP_TYPES, get_barracks_army_limit
from database import models
from keyboards import inline
from utils import texts

logger = logging.getLogger(__name__)
router = Router(name="castle")


class RecruitStates(StatesGroup):
    waiting_count = State()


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

    limit = get_barracks_army_limit(int(castle["barracks_level"]))
    text = (
        "⚔️ <b>QO'SHIN YOLLASH</b>\n"
        f"💰 Oltin: <b>{int(user['gold']):,}</b> | ⚡ Energiya: <b>{int(user['energy'])}/100</b>\n"
        f"🪖 Qo'shin kuchi: <b>{int(user['army_power']):,} / {limit:,}</b>\n\n"
        "• 🛡️ Piyoda: <code>1🪙</code> | +1 kuch | 1⚡ / 10 dona\n"
        "• 🏹 Kamonchi: <code>2🪙</code> | +2 kuch | 1⚡ / 8 dona\n"
        "• 🐎 Otliq: <code>5🪙</code> | +6 kuch | 1⚡ / 5 dona"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🛡️ +100 Piyoda (100🪙)", callback_data="castle:rec:small"),
                InlineKeyboardButton(text="🏹 +100 Kamonchi (200🪙)", callback_data="castle:rec:medium"),
            ],
            [
                InlineKeyboardButton(text="🐎 +50 Otliq (250🪙)", callback_data="castle:rec:large"),
            ],
            [
                InlineKeyboardButton(text="✍️ Qo'lda sonini kiritish", callback_data="castle:rec_manual"),
            ],
            [
                InlineKeyboardButton(text="🔙 Qal'amga qaytish", callback_data="menu:castle"),
                InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main"),
            ],
        ]
    )
    await safe_edit_text(callback.message, text, reply_markup=kb)


@router.callback_query(F.data == "menu:castle")
async def cb_castle_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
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
    ok, msg, _meta = await models.start_building_upgrade(callback.from_user.id, building_key)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_upgrades_menu(callback)


@router.callback_query(F.data == "castle:recruit")
async def cb_recruit_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    await render_recruit_menu(callback)


@router.callback_query(F.data.startswith("castle:rec:"))
async def cb_recruit_pack(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    pack_key = (callback.data or "").split(":")[-1]
    ok, msg, _meta = await models.recruit_troops(callback.from_user.id, pack_key)
    plain_msg = msg.replace("<b>", "").replace("</b>", "")
    await callback.answer(plain_msg[:195], show_alert=True)
    if ok:
        await render_recruit_menu(callback)


@router.callback_query(F.data == "castle:rec_manual")
async def cb_recruit_manual_pick(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.message:
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🛡️ Piyoda (1🪙 | +1 kuch)", callback_data="castle:rm_type:infantry")],
            [InlineKeyboardButton(text="🏹 Kamonchi (2🪙 | +2 kuch)", callback_data="castle:rm_type:archer")],
            [InlineKeyboardButton(text="🐎 Og'ir Otliq (5🪙 | +6 kuch)", callback_data="castle:rm_type:cavalry")],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="castle:recruit")],
        ]
    )
    await safe_edit_text(
        callback.message,
        "✍️ <b>QO'LDA ASKAR YOLLASH (1-qadam)</b>\n\nQaysi qo'shin turini yollamoqchisiz?",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("castle:rm_type:"))
async def cb_recruit_manual_type(callback: CallbackQuery, state: FSMContext) -> None:
    t_type = (callback.data or "").split(":")[-1]
    tpl = TROOP_TYPES.get(t_type)
    if not tpl or not callback.message:
        await callback.answer("Noto'g'ri tur.", show_alert=True)
        return

    await callback.answer()
    await state.set_state(RecruitStates.waiting_count)
    await state.update_data(troop_type=t_type)
    await safe_edit_text(
        callback.message,
        f"✍️ <b>{tpl['emoji']} {tpl['name']}</b>\n\n"
        f"Nechta yollamoqchi ekanligingizni son bilan yozing (masalan: <code>150</code>):\n"
        f"<i>Bekor qilish uchun /cancel yozing.</i>",
        reply_markup=inline.back_to_main_kb(),
    )


@router.message(RecruitStates.waiting_count, Command("cancel"))
async def msg_recruit_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Qo'shin yollash bekor qilindi.", reply_markup=inline.back_to_main_kb())


@router.message(RecruitStates.waiting_count)
async def msg_recruit_count(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    raw = (message.text or "").strip().replace(" ", "").replace(",", "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("❗ Iltimos, musbat butun son kiriting (masalan: <code>150</code>) yoki /cancel yozing:")
        return

    data = await state.get_data()
    t_type = data.get("troop_type", "infantry")
    await state.clear()
    _ok, msg, _meta = await models.recruit_troops_manual(message.from_user.id, t_type, int(raw))
    await message.answer(msg, reply_markup=inline.back_to_main_kb())
