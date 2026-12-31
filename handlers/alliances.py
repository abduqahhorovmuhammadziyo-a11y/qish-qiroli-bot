import logging
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import CREATE_ALLIANCE_COST
from database import models
from keyboards import inline
from utils import chronicles, texts

logger = logging.getLogger(__name__)
router = Router(name="alliances")


class AllianceStates(StatesGroup):
    waiting_name = State()


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("alliances edit_text xatosi: %s", e)


async def render_alliances(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return
    alliances = await models.get_alliances()
    await safe_edit_text(
        callback.message,
        texts.alliances_overview_text(user, alliances),
        reply_markup=inline.alliances_kb(user.get("alliance_id"), alliances),
    )


@router.callback_query(F.data == "menu:alliances")
async def cb_alliances_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    await render_alliances(callback)


@router.callback_query(F.data.startswith("alliance:join:"))
async def cb_join_alliance(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    try:
        alliance_id = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Noto'g'ri ittifoq.", show_alert=True)
        return

    alliance = await models.get_alliance_by_id(alliance_id)
    if not alliance:
        await callback.answer("Ittifoq topilmadi.", show_alert=True)
        return

    await models.set_user_alliance(callback.from_user.id, alliance_id)
    await callback.answer(f"{alliance['name']} ittifoqiga qo'shildingiz!", show_alert=True)
    await render_alliances(callback)


@router.callback_query(F.data == "alliance:leave")
async def cb_leave_alliance(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    await models.set_user_alliance(callback.from_user.id, None)
    await callback.answer("Siz ittifoqdan chiqdingiz (Betaraf).", show_alert=True)
    await render_alliances(callback)


@router.callback_query(F.data == "alliance:create")
async def cb_create_alliance_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return
    if int(user["gold"]) < CREATE_ALLIANCE_COST:
        await callback.answer(
            f"Oltin yetarli emas! Yangi ittifoq ochish narxi: {CREATE_ALLIANCE_COST:,} 🪙.",
            show_alert=True,
        )
        return

    await callback.answer()
    await state.set_state(AllianceStates.waiting_name)
    await safe_edit_text(
        callback.message,
        f"➕ <b>YANGI ITTIFOQ OCHISH</b>\n"
        f"💰 Narxi: <b>{CREATE_ALLIANCE_COST:,} 🪙</b>\n\n"
        "Yangi ittifoq nomini yozing (masalan: <i>🔥 Qora Olov Ittifoqi</i>):\n"
        "<i>Bekor qilish uchun /cancel yozing.</i>",
        reply_markup=inline.back_to_main_kb(),
    )


@router.message(AllianceStates.waiting_name, Command("cancel"))
async def msg_cancel_create_alliance(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ittifoq yaratish bekor qilindi.", reply_markup=inline.back_to_main_kb())


@router.message(AllianceStates.waiting_name)
async def msg_create_alliance_name(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    name = (message.text or "").strip()
    ok, msg, _new_id = await models.create_alliance(message.from_user.id, name)
    if not ok:
        await message.answer(f"❗ {msg}\nQaytadan kiriting yoki /cancel yozing:")
        return

    await state.clear()
    creator = await models.get_user(message.from_user.id)
    if creator:
        await chronicles.post_alliance_created(
            message.bot,
            creator["lord_name"],
            creator["house_name"],
            name,
        )
    await message.answer(msg, reply_markup=inline.back_to_main_kb())


@router.callback_query(F.data == "alliance:tribute")
async def cb_tribute_list(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    if not user or not user.get("alliance_id"):
        await callback.answer("Avval biror ittifoqqa a'zo bo'ling!", show_alert=True)
        return

    members = await models.get_alliance_members(int(user["alliance_id"]), exclude_user_id=user["user_id"])
    if not members:
        await safe_edit_text(
            callback.message,
            "🤝 <b>Ittifoqingizda hozircha boshqa a'zolar yo'q.</b>",
            reply_markup=inline.back_to_main_kb(),
        )
        return

    await safe_edit_text(
        callback.message,
        f"💰 <b>ITTIFOQDOSHGA OLTIN YORDAM (TRIBUTE)</b>\n"
        f"Mavjud oltiningiz: <b>{int(user['gold']):,} 🪙</b>\n\n"
        "Kimni qo'llab-quvvatlaysiz?",
        reply_markup=inline.tribute_members_kb(members),
    )


@router.callback_query(F.data.startswith("alliance:trib_to:"))
async def cb_tribute_pick_amount(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.message:
        return
    try:
        recipient_id = int((callback.data or "").split(":")[-1])
    except ValueError:
        return
    recipient = await models.get_user(recipient_id)
    if not recipient:
        await callback.answer("Lord topilmadi.", show_alert=True)
        return

    await safe_edit_text(
        callback.message,
        f"💰 <b>Lord {texts.esc(recipient['lord_name'])}</b> [{texts.esc(recipient['house_name'])}] ga "
        "qancha oltin yordam yuborasiz?",
        reply_markup=inline.tribute_amount_kb(recipient_id),
    )


@router.callback_query(F.data.startswith("alliance:trib_send:"))
async def cb_tribute_send(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.from_user or not callback.message:
        return
    parts = (callback.data or "").split(":")
    try:
        recipient_id = int(parts[2])
        amount = int(parts[3])
    except (ValueError, IndexError):
        await callback.answer("Noto'g'ri ma'lumot.", show_alert=True)
        return

    ok, msg = await models.send_alliance_tribute(callback.from_user.id, recipient_id, amount)
    await callback.answer(msg, show_alert=True)
    if ok:
        sender = await models.get_user(callback.from_user.id)
        if sender:
            try:
                await bot.send_message(
                    chat_id=recipient_id,
                    text=f"🤝💰 <b>Ittifoqdoshingiz Lord {texts.esc(sender['lord_name'])}</b> "
                         f"sizga <b>+{amount:,} 🪙</b> yordam yubordi!",
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass
        await render_alliances(callback)
