import logging
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import ADMIN_IDS, DRAGON_BY_CODE
from database import models
from keyboards import inline
from utils import chronicles, texts

logger = logging.getLogger(__name__)
router = Router(name="dragons")


class PaymentStates(StatesGroup):
    waiting_receipt = State()


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("dragons edit_text xatosi: %s", e)


async def render_my_dragons(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    castle = await models.get_castle(callback.from_user.id)
    if not user or not castle:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    dragons = await models.get_user_dragons(callback.from_user.id)
    await safe_edit_text(
        callback.message,
        texts.my_dragons_text(user, castle, dragons),
        reply_markup=inline.dragons_home_kb(dragons),
    )


@router.callback_query(F.data == "menu:dragons")
async def cb_dragons_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    await render_my_dragons(callback)


@router.callback_query(F.data == "dragon:shop")
async def cb_dragon_shop(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    if not callback.from_user or not callback.message:
        return
    user = await models.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return
    await safe_edit_text(
        callback.message,
        texts.dragon_shop_text(user),
        reply_markup=inline.dragon_shop_kb(),
    )


@router.callback_query(F.data.startswith("dragon:buy_gold:"))
async def cb_buy_gold_dragon(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    dragon_code = (callback.data or "").split(":")[-1]
    ok, msg = await models.buy_gold_dragon(callback.from_user.id, dragon_code)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_my_dragons(callback)


@router.callback_query(F.data.startswith("dragon:lvlup:"))
async def cb_level_up_dragon(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    try:
        dragon_id = int((callback.data or "").split(":")[-1])
    except ValueError:
        return
    ok, msg = await models.level_up_dragon(callback.from_user.id, dragon_id)
    await callback.answer(msg, show_alert=True)
    if ok:
        await render_my_dragons(callback)


@router.callback_query(F.data.startswith("dragon:buy_prem:"))
async def cb_buy_premium_dragon(callback: CallbackQuery, state: FSMContext) -> None:
    dragon_code = (callback.data or "").split(":")[-1]
    dragon = DRAGON_BY_CODE.get(dragon_code)
    if not dragon or dragon["tier"] != "premium":
        await callback.answer("Ajdarho topilmadi.", show_alert=True)
        return

    await callback.answer()
    await state.set_state(PaymentStates.waiting_receipt)
    await state.update_data(dragon_code=dragon_code)

    if callback.message:
        await safe_edit_text(
            callback.message,
            texts.premium_payment_text(dragon),
            reply_markup=inline.payment_cancel_kb(),
        )


@router.callback_query(F.data == "dragon:pay_cancel")
async def cb_payment_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer("To'lov bekor qilindi.")
    await cb_dragon_shop(callback, state)


@router.message(PaymentStates.waiting_receipt, Command("cancel"))
async def msg_payment_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("To'lov bekor qilindi.", reply_markup=inline.back_to_main_kb())


@router.message(PaymentStates.waiting_receipt, F.photo | F.document)
async def msg_receive_receipt(message: Message, state: FSMContext, bot: Bot) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    dragon_code = data.get("dragon_code", "")
    dragon = DRAGON_BY_CODE.get(dragon_code)
    if not dragon:
        await state.clear()
        await message.answer("Xatolik: ajdarho topilmadi. Qaytadan urinib ko'ring.")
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

    payment_id, status_code = await models.create_payment(
        user_id=message.from_user.id,
        dragon_code=dragon_code,
        amount_uzs=int(dragon["price_uzs"]),
        receipt_file_id=receipt_file_id,
        file_unique_id=file_unique_id,
        payment_type="dragon",
        item_payload=dragon_code,
    )
    if not payment_id:
        await message.answer(
            "❌ Bu chek avval yuborilgan! Soxta yoki takroriy chek yuborish taqiqlanadi."
        )
        return
    await state.clear()

    user = await models.get_user(message.from_user.id)
    if user and ADMIN_IDS:
        caption = texts.admin_payment_caption(payment_id, user, dragon)
        kb = inline.admin_payment_kb(payment_id)
        for admin_id in ADMIN_IDS:
            try:
                if is_photo:
                    await bot.send_photo(
                        chat_id=admin_id,
                        photo=receipt_file_id,
                        caption=caption,
                        reply_markup=kb,
                    )
                else:
                    await bot.send_document(
                        chat_id=admin_id,
                        document=receipt_file_id,
                        caption=caption,
                        reply_markup=kb,
                    )
            except Exception as e:
                logger.warning("Adminga chek yuborishda xatolik (%s): %s", admin_id, e)

    await message.answer(
        f"✅ <b>Chek qabul qilindi! (To'lov #{payment_id})</b>\n\n"
        f"🐉 Ajdarho: <b>{texts.esc(dragon['name'])}</b>\n"
        "Administrator tekshirib tasdiqlagach, ajdarho avtomatik ravishda iningizga qo'shiladi!",
        reply_markup=inline.back_to_main_kb(),
    )


@router.message(PaymentStates.waiting_receipt)
async def msg_invalid_receipt(message: Message) -> None:
    await message.answer(
        "📸 Iltimos, to'lov chekining <b>rasmini (skrinshot)</b> yoki <b>PDF faylini</b> yuboring!\n"
        "Bekor qilish uchun /cancel yozing."
    )


# ============================================================
# ADMIN: TO'LOVNI TASDIQLASH / RAD ETISH
# ============================================================
@router.callback_query(F.data.startswith("approve_pay_"))
async def cb_admin_approve_payment(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.from_user or callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Faqat administrator uchun!", show_alert=True)
        return

    try:
        payment_id = int((callback.data or "").replace("approve_pay_", ""))
    except ValueError:
        await callback.answer("Noto'g'ri to'lov ID.", show_alert=True)
        return

    ok, status, pay = await models.resolve_payment(payment_id, approve=True)
    if not ok:
        await callback.answer(status, show_alert=True)
        return

    await callback.answer(f"✅ To'lov #{payment_id} tasdiqlandi!", show_alert=True)
    if callback.message:
        try:
            old_caption = callback.message.caption or callback.message.text or ""
            await callback.message.edit_caption(
                caption=f"{old_caption}\n\n✅ <b>TASDIQLANDI</b>",
                reply_markup=None,
            )
        except TelegramBadRequest:
            pass

    if pay:
        p_type = pay.get("payment_type") or "dragon"
        winner = await models.get_user(int(pay["user_id"]))
        if p_type == "alliance":
            ally_name = pay.get("alliance_name") or pay.get("item_payload") or "Ittifoq"
            if winner:
                await chronicles.post_alliance_created(
                    bot,
                    winner["lord_name"],
                    winner["house_name"],
                    ally_name,
                )
            try:
                await bot.send_message(
                    chat_id=int(pay["user_id"]),
                    text=f"🚩 <b>Tabriklaymiz!</b>\n"
                         f"To'lovingiz (#{payment_id}) tasdiqlandi! Yangi ittifoq "
                         f"<b>{texts.esc(ally_name)}</b> yaratildi va siz uning Lideriga aylandingiz!",
                    reply_markup=inline.back_to_main_kb(),
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass
        else:
            if winner:
                await chronicles.post_dragon_claimed(
                    bot,
                    winner["lord_name"],
                    winner["house_name"],
                    pay["dragon_name"],
                    int(winner.get("dragon_power_total") or 0),
                )
            try:
                await bot.send_message(
                    chat_id=int(pay["user_id"]),
                    text=f"🔥 <b>Tabriklaymiz!</b>\n"
                         f"To'lovingiz (#{payment_id}) tasdiqlandi! Afsonaviy "
                         f"<b>{texts.esc(pay['dragon_name'])}</b> endi sizning xonadoningizga xizmat qiladi!",
                    reply_markup=inline.back_to_main_kb(),
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass


@router.callback_query(F.data.startswith("reject_pay_"))
async def cb_admin_reject_payment(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.from_user or callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Faqat administrator uchun!", show_alert=True)
        return

    try:
        payment_id = int((callback.data or "").replace("reject_pay_", ""))
    except ValueError:
        await callback.answer("Noto'g'ri to'lov ID.", show_alert=True)
        return

    ok, status, pay = await models.resolve_payment(payment_id, approve=False)
    if not ok:
        await callback.answer(status, show_alert=True)
        return

    await callback.answer(f"❌ To'lov #{payment_id} rad etildi.", show_alert=True)
    if callback.message:
        try:
            old_caption = callback.message.caption or callback.message.text or ""
            await callback.message.edit_caption(
                caption=f"{old_caption}\n\n❌ <b>RAD ETILDI</b>",
                reply_markup=None,
            )
        except TelegramBadRequest:
            pass

    if pay:
        winner = await models.get_user(int(pay["user_id"]))
        if winner:
            await chronicles.post_dragon_claimed(
                bot,
                winner["lord_name"],
                winner["house_name"],
                pay["dragon_name"],
                int(winner.get("dragon_power_total") or 0),
            )
        try:
            await bot.send_message(
                chat_id=int(pay["user_id"]),
                text=f"❌ <b>To'lov #{payment_id} rad etildi.</b>\n"
                     "Chek noto'g'ri yoki to'lov tasdiqlanmadi. Savollar bo'lsa administratorga murojaat qiling.",
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
