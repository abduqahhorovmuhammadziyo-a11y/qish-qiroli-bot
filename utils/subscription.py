import logging
from typing import List, Tuple
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config import ADMIN_IDS, CHAT_GROUP_ID, CHAT_GROUP_URL, PLOT_CHANNEL_ID, PLOT_CHANNEL_URL

logger = logging.getLogger(__name__)
VALID_STATUSES = {"member", "administrator", "creator"}


def get_required_channels() -> List[Tuple[str, str]]:
    """Tekshirilishi kerak bo'lgan (chat_id, label) ro'yxatini qaytaradi."""
    channels: List[Tuple[str, str]] = []
    if PLOT_CHANNEL_ID:
        channels.append((PLOT_CHANNEL_ID, "Syujet Kanali"))
    if CHAT_GROUP_ID:
        channels.append((CHAT_GROUP_ID, "Muhokama Guruhi"))
    return channels


async def is_user_subscribed(bot: Bot, user_id: int) -> bool:
    """Foydalanuvchi majburiy kanal va guruhga obuna bo'lganini tekshiradi."""
    if user_id in ADMIN_IDS:
        return True

    channels = get_required_channels()
    if not channels:
        return True

    for chat_id, label in channels:
        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
            status = getattr(member, "status", "")
            if status not in VALID_STATUSES:
                return False
        except (TelegramBadRequest, TelegramForbiddenError) as e:
            logger.warning("Obuna tekshirish xatosi (%s / %s): %s", label, chat_id, e)
            return False
        except Exception as e:
            logger.warning("Obuna tekshirishda kutilmagan xato (%s): %s", label, e)
            return False
    return True


def subscription_required_text() -> str:
    return (
        "📜 <b>VESTEROSGA KIRISH UCHUN MAJBURIY OBUNA</b>\n\n"
        "O'yinni boshlash va Temir Taxt uchun kurashishdan oldin "
        "quyidagi rasmiy <b>Syujet Kanali</b> va <b>Muhokama Guruhi</b>ga obuna bo'ling:\n\n"
        "<i>Obuna bo'lgach, «✅ Obunani Tekshirish» tugmasini bosing.</i>"
    )


def subscription_required_kb() -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    if PLOT_CHANNEL_URL:
        rows.append([
            InlineKeyboardButton(text="📜 1-kanal: Syujet Kanali", url=PLOT_CHANNEL_URL)
        ])
    if CHAT_GROUP_URL:
        rows.append([
            InlineKeyboardButton(text="💬 2-guruh: Muhokama Guruhi", url=CHAT_GROUP_URL)
        ])
    rows.append([
        InlineKeyboardButton(text="✅ Obunani Tekshirish", callback_data="check_subscription")
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)
