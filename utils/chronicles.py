import html
import logging
from typing import Optional
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config import BOT_USERNAME, PLOT_CHANNEL_ID

logger = logging.getLogger(__name__)


def _esc(val: object) -> str:
    return html.escape(str(val or ""))


async def _send_chronicle(
    bot: Optional[Bot],
    text: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
) -> None:
    if not bot or not PLOT_CHANNEL_ID:
        return
    try:
        await bot.send_message(
            chat_id=PLOT_CHANNEL_ID,
            text=text,
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )
    except Exception as e:
        logger.warning("Syujet kanaliga xronika yuborishda xatolik: %s", e)


def _bot_link_kb(button_text: str) -> Optional[InlineKeyboardMarkup]:
    if not BOT_USERNAME:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=button_text, url=f"https://t.me/{BOT_USERNAME}")]
        ]
    )


async def post_throne_captured(
    bot: Optional[Bot],
    lord_name: str,
    house_name: str,
    alliance_name: Optional[str] = None,
) -> None:
    ally = _esc(alliance_name or "Mustaqil")
    text = (
        "🔥 <b>QON VA OLOV XRONIKASI: Qirollik Bandargohi quladi!</b>\n\n"
        f"<b>{ally}</b> bayrog'i ostidagi <b>Lord {_esc(lord_name)}</b> "
        f"(<i>{_esc(house_name)}</i>) Temir Taxtni egalladi va Vesteros hukmdoriga aylandi!\n\n"
        "<i>Endi barcha lordlar unga bosh egadimi yoki yangi urush boshlanadimi?</i>"
    )
    await _send_chronicle(bot, text, reply_markup=_bot_link_kb("⚔️ Taxtga Yurish Qilish"))


async def post_dragon_claimed(
    bot: Optional[Bot],
    lord_name: str,
    house_name: str,
    dragon_name: str,
    power: int,
) -> None:
    text = (
        "🐉 <b>OSMONDAGI SOYA: Vesteros osmonida dahshatli na'ra yangradi!</b>\n\n"
        f"<b>{_esc(house_name)}</b> hukmdori <b>Lord {_esc(lord_name)}</b> "
        f"afsonaviy ajdarho <b>{_esc(dragon_name)}</b> ni bo'ysundirdi!\n"
        f"🔥 Endi uning jangovar qudrati: <b>+{int(power):,}</b>!"
    )
    await _send_chronicle(bot, text, reply_markup=_bot_link_kb("🐉 Ajdarholar Bozori"))


async def post_assassination_success(
    bot: Optional[Bot],
    target_house: str,
    mission_summary: str,
) -> None:
    text = (
        "🗡️ <b>SOYADAGI PICHOQ:</b>\n\n"
        f"Tunda <b>{_esc(target_house)}</b> qal'asiga noma'lum qotillar kirib bordi!\n"
        f"{mission_summary}\n\n"
        "<i>Valiriya Soyalari uyg'ondi...</i>"
    )
    await _send_chronicle(bot, text, reply_markup=_bot_link_kb("🗡️ Assasinlar Jamiyati"))


async def post_alliance_created(
    bot: Optional[Bot],
    lord_name: str,
    house_name: str,
    alliance_name: str,
) -> None:
    text = (
        "🚩 <b>YANGI BAYROQ KO'TARILDI:</b>\n\n"
        f"<b>Lord {_esc(lord_name)}</b> (<i>{_esc(house_name)}</i>) Vesterosda "
        f"yangi qudratli ittifoq — <b>{_esc(alliance_name)}</b> ga asos soldi!"
    )
    await _send_chronicle(bot, text, reply_markup=_bot_link_kb("🤝 Ittifoqlarga Qo'shilish"))
