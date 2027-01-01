import logging
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import (
    ADMIN_IDS,
    CREATE_ALLIANCE_COST,
    CREATE_ALLIANCE_PRICE_UZS,
    PAYMENT_CARD_HOLDER,
    PAYMENT_CARD_NUMBER,
)
from database import models
from keyboards import inline
from utils import chronicles, texts

logger = logging.getLogger(__name__)
router = Router(name="alliances")


class AllianceStates(StatesGroup):
    waiting_name = State()
    waiting_payment_method = State()
    waiting_receipt = State()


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

    await callback.answer()
    await state.set_state(AllianceStates.waiting_name)
    await safe_edit_text(
        callback.message,
        f"➕ <b>YANGI ITTIFOQ OCHISH</b>\n"
        f"• 💰 O'yin oltini bilan: <b>{CREATE_ALLIANCE_COST:,} 🪙</b>\n"
        f"• 💳 Karta orqali: <b>{CREATE_ALLIANCE_PRICE_UZS:,} so'm</b>\n\n"
        "Avval yangi ittifoq nomini yozing (masalan: <i>🔥 Qora Olov Ittifoqi</i>):\n"
        "<i>Bekor qilish uchun /cancel yozing.</i>",
        reply_markup=inline.back_to_main_kb(),
    )


@router.message(AllianceStates.waiting_name, Command("cancel"))
@router.message(AllianceStates.waiting_payment_method, Command("cancel"))
@router.message(AllianceStates.waiting_receipt, Command("cancel"))
async def msg_cancel_create_alliance(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ittifoq yaratish bekor qilindi.", reply_markup=inline.back_to_main_kb())


@router.message(AllianceStates.waiting_name)
async def msg_create_alliance_name(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    name = (message.text or "").strip()
    if len(name) < 3 or len(name) > 40:
        await message.answer("❗ Ittifoq nomi 3 tadan 40 tagacha belgi bo'lishi kerak. Qaytadan kiriting:")
        return

    if await models.is_alliance_name_taken(name):
        await message.answer("❗ Bu nomdagi ittifoq allaqachon mavjud! Boshqa nom kiriting:")
        return

    await state.update_data(alliance_name=name)
    await state.set_state(AllianceStates.waiting_payment_method)

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"💰 O'yin oltini bilan ({CREATE_ALLIANCE_COST:,} Oltin)", callback_data="alliance:pay:gold")],
            [InlineKeyboardButton(text=f"💳 Karta orqali naqd to'lov ({CREATE_ALLIANCE_PRICE_UZS:,} so'm)", callback_data="alliance:pay:card")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="menu:alliances")],
        ]
    )
    await message.answer(
        f"🚩 Ittifoq nomi: <b>{texts.esc(name)}</b>\n\n"
        "To'lov usulini tanlang:",
        reply_markup=kb,
    )


@router.callback_query(AllianceStates.waiting_payment_method, F.data == "alliance:pay:gold")
async def cb_alliance_pay_gold(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        return
    data = await state.get_data()
    name = data.get("alliance_name", "")
    ok, msg, _new_id = await models.create_alliance(callback.from_user.id, name)
    if not ok:
        await callback.answer(msg, show_alert=True)
        return

    await state.clear()
    await callback.answer("🎉 Ittifoq muvaffaqiyatli yaratildi!", show_alert=True)
    creator = await models.get_user(callback.from_user.id)
    if creator and callback.bot:
        await chronicles.post_alliance_created(
            callback.bot,
            creator["lord_name"],
            creator["house_name"],
            name,
        )
    await safe_edit_text(callback.message, msg, reply_markup=inline.back_to_main_kb())


@router.callback_query(AllianceStates.waiting_payment_method, F.data == "alliance:pay:card")
async def cb_alliance_pay_card(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        return
    data = await state.get_data()
    name = data.get("alliance_name", "")
    await callback.answer()
    await state.set_state(AllianceStates.waiting_receipt)

    await safe_edit_text(
        callback.message,
        f"💳 <b>YANGI ITTIFOQ UCHUN TO'LOV</b>\n"
        f"🚩 Ittifoq nomi: <b>{texts.esc(name)}</b>\n"
        f"💰 Summa: <b>{CREATE_ALLIANCE_PRICE_UZS:,} so'm</b>\n\n"
        f"💳 Karta: <code>{texts.esc(PAYMENT_CARD_NUMBER)}</code>\n"
        f"👤 Karta egasi: <b>{texts.esc(PAYMENT_CARD_HOLDER)}</b>\n\n"
        "📸 <b>To'lovni amalga oshirgach, chek rasmini (skrinshot) shu yerga yuboring!</b>\n"
        "<i>Bekor qilish uchun /cancel yozing.</i>",
        reply_markup=inline.payment_cancel_kb(),
    )


@router.message(AllianceStates.waiting_receipt, F.photo | F.document)
async def msg_alliance_receipt(message: Message, state: FSMContext, bot: Bot) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    name = data.get("alliance_name", "").strip()
    if not name:
        await state.clear()
        await message.answer("Xatolik: ittifoq nomi topilmadi. Qaytadan urinib ko'ring.")
        return

    is_photo = bool(message.photo)
    receipt_file_id = message.photo[-1].file_id if is_photo else message.document.file_id
    file_unique_id = message.photo[-1].file_unique_id if is_photo else message.document.file_unique_id

    if await models.is_receipt_duplicate(file_unique_id):
        await message.answer(
            "❌ Bu chek avval yuborilgan! Soxta yoki takroriy chek yuborish taqiqlanadi.\n"
            "<i>Iltimos, yangi to'lov chekini yuboring yoki /cancel bosing.</i>"
        )
        return

    payment_id, _status = await models.create_payment(
        user_id=message.from_user.id,
        dragon_code="alliance",
        amount_uzs=CREATE_ALLIANCE_PRICE_UZS,
        receipt_file_id=receipt_file_id,
        file_unique_id=file_unique_id,
        payment_type="alliance",
        item_payload=name,
    )
    if not payment_id:
        await message.answer("❌ Bu chek avval yuborilgan! Soxta yoki takroriy chek yuborish taqiqlanadi.")
        return

    await state.clear()
    user = await models.get_user(message.from_user.id)
    if user and ADMIN_IDS:
        caption = (
            f"💳 <b>YANGI ITTIFOQ TO'LOVI #{payment_id}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 Lord: <b>{texts.esc(user['lord_name'])}</b> (ID: <code>{user['user_id']}</code>)\n"
            f"🛡 Xonadon: <b>{texts.esc(user['house_name'])}</b>\n"
            f"🚩 Ittifoq nomi: <b>{texts.esc(name)}</b>\n"
            f"💰 Summa: <b>{CREATE_ALLIANCE_PRICE_UZS:,} so'm</b>"
        )
        kb = inline.admin_payment_kb(payment_id)
        for admin_id in ADMIN_IDS:
            try:
                if is_photo:
                    await bot.send_photo(chat_id=admin_id, photo=receipt_file_id, caption=caption, reply_markup=kb)
                else:
                    await bot.send_document(chat_id=admin_id, document=receipt_file_id, caption=caption, reply_markup=kb)
            except Exception as e:
                logger.warning("Adminga ittifoq cheki yuborishda xatolik: %s", e)

    await message.answer(
        f"✅ <b>Chek qabul qilindi! (To'lov #{payment_id})</b>\n"
        f"🚩 Ittifoq: <b>{texts.esc(name)}</b>\n"
        "Admin tasdiqlashi bilan ittifoq yaratiladi va siz uning Lideriga aylanasiz!",
        reply_markup=inline.back_to_main_kb(),
    )


@router.message(AllianceStates.waiting_receipt)
async def msg_alliance_invalid_receipt(message: Message) -> None:
    await message.answer("📸 Iltimos, to'lov chekining <b>rasmini (skrinshot)</b> yoki <b>PDF faylini</b> yuboring!")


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
