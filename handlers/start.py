import logging
import math
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import CANONICAL_HOUSES, HOUSE_BY_CODE, REGIONS
from database import models
from keyboards import inline
from utils import subscription, texts

logger = logging.getLogger(__name__)
router = Router(name="start")

HOUSES_PER_PAGE = 5


class RegistrationStates(StatesGroup):
    lord_name = State()
    choose_path = State()
    choose_canonical = State()
    choose_region = State()
    custom_house = State()
    custom_castle = State()
    choose_alliance = State()


async def safe_edit_text(message: Message, text: str, reply_markup=None) -> None:
    """Xabarni xavfsiz edit_text qilish (bir xil matn xatosini yutish)."""
    try:
        await message.edit_text(text=text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            logger.warning("edit_text xatosi: %s", e)


async def show_main_dashboard(target: Message | CallbackQuery, user_id: int) -> None:
    """Asosiy menyuni (dashboard) ko'rsatish."""
    user = await models.get_user(user_id)
    if not user:
        if isinstance(target, CallbackQuery):
            await target.answer("Avval /start orqali ro'yxatdan o'ting!", show_alert=True)
        return

    throne = await models.get_throne_state()
    text = texts.main_dashboard_text(user, throne)
    kb = inline.main_menu_kb(user_id=user_id)

    if isinstance(target, CallbackQuery) and target.message:
        await safe_edit_text(target.message, text, reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, reply_markup=kb)


async def render_canonical_page(callback: CallbackQuery, page: int) -> None:
    total_pages = max(1, math.ceil(len(CANONICAL_HOUSES) / HOUSES_PER_PAGE))
    page = max(1, min(page, total_pages))
    start_idx = (page - 1) * HOUSES_PER_PAGE
    page_houses = CANONICAL_HOUSES[start_idx : start_idx + HOUSES_PER_PAGE]
    taken = await models.get_taken_house_names()

    text = texts.choose_canonical_house_text(page, total_pages, page_houses, taken)
    kb = inline.canonical_houses_kb(page_houses, taken, page, total_pages)
    if callback.message:
        await safe_edit_text(callback.message, text, reply_markup=kb)


# ============================================================
# /start VA RO'YXATDAN O'TISH (FSM)
# ============================================================
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.clear()
    if message.bot and not await subscription.is_user_subscribed(message.bot, message.from_user.id):
        await message.answer(
            subscription.subscription_required_text(),
            reply_markup=subscription.subscription_required_kb(),
        )
        return
    user = await models.get_user(message.from_user.id)
    if user:
        await show_main_dashboard(message, message.from_user.id)
        return

    await state.set_state(RegistrationStates.lord_name)
    await message.answer(texts.welcome_new_user_text())


@router.callback_query(F.data == "check_subscription")
async def cb_check_subscription(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.bot:
        return
    subscribed = await subscription.is_user_subscribed(callback.bot, callback.from_user.id)
    if not subscribed:
        await callback.answer("❌ Siz hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
        return

    await callback.answer("✅ Obuna tasdiqlandi! Xush kelibsiz!")
    await state.clear()
    user = await models.get_user(callback.from_user.id)
    if user:
        await show_main_dashboard(callback, callback.from_user.id)
    elif callback.message:
        await state.set_state(RegistrationStates.lord_name)
        await safe_edit_text(callback.message, texts.welcome_new_user_text())


@router.message(RegistrationStates.lord_name)
async def process_lord_name(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    if len(raw) < 2 or len(raw) > 25:
        await message.answer(
            "❗ Lord ismi 2 tadan 25 tagacha belgidan iborat bo'lishi kerak. Qaytadan kiriting:"
        )
        return

    await state.update_data(lord_name=raw)
    await state.set_state(RegistrationStates.choose_path)
    await message.answer(
        texts.choose_path_text(raw),
        reply_markup=inline.register_path_kb(),
    )


@router.callback_query(F.data == "reg:back_path")
async def cb_back_path(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()
    lord_name = data.get("lord_name", "Lord")
    await state.set_state(RegistrationStates.choose_path)
    if callback.message:
        await safe_edit_text(
            callback.message,
            texts.choose_path_text(lord_name),
            reply_markup=inline.register_path_kb(),
        )


@router.callback_query(F.data == "reg:path:canonical")
async def cb_path_canonical(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(RegistrationStates.choose_canonical)
    await render_canonical_page(callback, page=1)


@router.callback_query(F.data.startswith("reg:house_page:"))
async def cb_house_page(callback: CallbackQuery) -> None:
    await callback.answer()
    try:
        page = int((callback.data or "").split(":")[-1])
    except ValueError:
        page = 1
    await render_canonical_page(callback, page=page)


@router.callback_query(F.data.startswith("reg:house_taken:"))
async def cb_house_taken(callback: CallbackQuery) -> None:
    await callback.answer("Bu xonadon allaqachon boshqa Lord tomonidan band qilingan!", show_alert=True)


@router.callback_query(F.data.startswith("reg:house:"))
async def cb_select_canonical_house(callback: CallbackQuery, state: FSMContext) -> None:
    code = (callback.data or "").split(":")[-1]
    house = HOUSE_BY_CODE.get(code)
    if not house:
        await callback.answer("Xonadon topilmadi.", show_alert=True)
        return

    if await models.is_house_name_taken(house["name"]):
        await callback.answer("Kechirasiz, bu xonadon hozirgina band qilindi!", show_alert=True)
        await render_canonical_page(callback, page=1)
        return

    await callback.answer(f"{house['name']} tanlandi!")
    await state.update_data(
        house_name=house["name"],
        house_type="canonical",
        region=house["region"],
        castle_name=house["castle"],
    )
    data = await state.get_data()
    default_alliances = await models.get_default_alliances()
    await state.set_state(RegistrationStates.choose_alliance)

    if callback.message:
        await safe_edit_text(
            callback.message,
            texts.choose_alliance_text(
                data.get("lord_name", "Lord"),
                house["name"],
                house["castle"],
            ),
            reply_markup=inline.alliance_choice_kb(default_alliances),
        )


@router.callback_query(F.data == "reg:path:custom")
async def cb_path_custom(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(RegistrationStates.choose_region)
    counts = await models.get_region_slot_counts()
    if callback.message:
        await safe_edit_text(
            callback.message,
            texts.choose_region_text() + "\n<i>Qavsdagi raqam: bo'sh / jami hududlar soni.</i>",
            reply_markup=inline.regions_kb(counts),
        )


@router.callback_query(F.data.startswith("reg:region_full:"))
async def cb_region_full(callback: CallbackQuery) -> None:
    region = (callback.data or "").split(":", 2)[-1]
    await callback.answer(
        f"❌ {region} hududidagi barcha yerlar band! Iltimos, boshqa hudud tanlang.",
        show_alert=True,
    )


@router.callback_query(F.data.startswith("reg:region:"))
async def cb_select_region(callback: CallbackQuery, state: FSMContext) -> None:
    region = (callback.data or "").split(":", 2)[-1]
    if region not in REGIONS:
        await callback.answer("Noto'g'ri hudud.", show_alert=True)
        return

    counts = await models.get_region_slot_counts()
    if counts.get(region, {}).get("free", 0) <= 0:
        await callback.answer(
            f"❌ {region} hududidagi barcha yerlar band! Boshqa hudud tanlang.",
            show_alert=True,
        )
        return

    await callback.answer(f"{region} tanlandi!")
    await state.update_data(region=region)
    await state.set_state(RegistrationStates.custom_house)
    if callback.message:
        await safe_edit_text(callback.message, texts.enter_custom_house_text(region))


@router.message(RegistrationStates.custom_house)
async def process_custom_house(message: Message, state: FSMContext) -> None:
    house_name = (message.text or "").strip()
    if len(house_name) < 3 or len(house_name) > 35:
        await message.answer("❗ Sulola nomi 3 tadan 35 tagacha belgidan iborat bo'lishi kerak. Qayta yozing:")
        return

    if await models.is_house_name_taken(house_name):
        await message.answer("❗ Bu sulola nomi allaqachon band! Boshqa nom kiriting:")
        return

    await state.update_data(house_name=house_name, house_type="custom")
    await state.set_state(RegistrationStates.custom_castle)
    await message.answer(texts.enter_custom_castle_text(house_name))


@router.message(RegistrationStates.custom_castle)
async def process_custom_castle(message: Message, state: FSMContext) -> None:
    castle_name = (message.text or "").strip()
    if len(castle_name) < 2 or len(castle_name) > 35:
        await message.answer("❗ Qal'a nomi 2 tadan 35 tagacha belgidan iborat bo'lishi kerak. Qayta yozing:")
        return

    await state.update_data(castle_name=castle_name)
    data = await state.get_data()
    default_alliances = await models.get_default_alliances()
    await state.set_state(RegistrationStates.choose_alliance)
    await message.answer(
        texts.choose_alliance_text(
            data.get("lord_name", "Lord"),
            data.get("house_name", "Sulola"),
            castle_name,
        ),
        reply_markup=inline.alliance_choice_kb(default_alliances),
    )


@router.callback_query(F.data.startswith("reg:alliance:"))
async def cb_finish_registration(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    raw_id = (callback.data or "").split(":")[-1]
    alliance_id = int(raw_id) if raw_id.isdigit() and int(raw_id) > 0 else None

    data = await state.get_data()
    required = ("lord_name", "house_name", "house_type", "region", "castle_name")
    if not all(k in data for k in required):
        await callback.answer("Ro'yxatdan o'tish ma'lumotlari topilmadi. /start bosing.", show_alert=True)
        await state.clear()
        return

    ok, reason = await models.create_user_with_castle(
        user_id=callback.from_user.id,
        username=callback.from_user.username,
        lord_name=data["lord_name"],
        house_name=data["house_name"],
        house_type=data["house_type"],
        region=data["region"],
        castle_name=data["castle_name"],
        alliance_id=alliance_id,
    )

    if not ok:
        if await models.get_user(callback.from_user.id):
            await state.clear()
            await callback.answer("Siz allaqachon ro'yxatdan o'tgansiz!")
            await show_main_dashboard(callback, callback.from_user.id)
            return
        if reason == "region_full":
            await callback.answer(
                f"❌ {data['region']} hududidagi barcha yerlar band! Boshqa hudud tanlang.",
                show_alert=True,
            )
            counts = await models.get_region_slot_counts()
            await state.set_state(RegistrationStates.choose_region)
            if callback.message:
                await safe_edit_text(
                    callback.message,
                    texts.choose_region_text(),
                    reply_markup=inline.regions_kb(counts),
                )
            return
        await callback.answer(
            "Bu xonadon nomi allaqachon band qilingan! Boshqasini tanlang.",
            show_alert=True,
        )
        await state.set_state(RegistrationStates.choose_path)
        if callback.message:
            await safe_edit_text(
                callback.message,
                texts.choose_path_text(data["lord_name"]),
                reply_markup=inline.register_path_kb(),
            )
        return

    await state.clear()
    await callback.answer("🎉 Sulolangiz Vesterosda rasman ro'yxatga olindi!")
    await show_main_dashboard(callback, callback.from_user.id)


# ============================================================
# ASOSIY MENYU VA PLACEHOLDER BO'LIMLAR
# ============================================================
@router.callback_query(F.data == "menu:main")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    if callback.from_user:
        await show_main_dashboard(callback, callback.from_user.id)


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()
