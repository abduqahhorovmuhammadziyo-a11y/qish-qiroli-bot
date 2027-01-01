from typing import Any, Dict, List, Optional
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from config import (
    ASSASSIN_HIRE_COST,
    BUILDINGS_CONFIG,
    CREATE_ALLIANCE_COST,
    DRAGONS_CATALOG,
    MAX_BUILDING_LEVEL,
    RECRUIT_PACKS,
    REGION_EMOJIS,
    REGIONS,
    SPY_HIRE_COST,
    WEBAPP_URL,
    get_counter_intel_cost,
    get_dragon_level_up_cost,
    get_recruit_army_gain,
    get_recruit_cost,
    get_upgrade_cost,
)


def main_menu_kb(user_id: Optional[int] = None) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []

    if WEBAPP_URL and WEBAPP_URL.startswith("https://"):
        sep = "&" if "?" in WEBAPP_URL else "?"
        url = f"{WEBAPP_URL}{sep}user_id={user_id}" if user_id else WEBAPP_URL
        rows.append([
            InlineKeyboardButton(
                text="🗺️ VESTEROS OLAMIGA KIRISH (MINI APP)",
                web_app=WebAppInfo(url=url),
            )
        ])

    rows.extend([
        [
            InlineKeyboardButton(text="🏰 Mening Qal'am", callback_data="menu:castle"),
            InlineKeyboardButton(text="👑 Qirollik Bandargohi", callback_data="menu:throne"),
        ],
        [
            InlineKeyboardButton(text="🗡️ Assasinlar Jamiyati", callback_data="menu:assassins"),
            InlineKeyboardButton(text="🐉 Ajdarholar Ini", callback_data="menu:dragons"),
        ],
        [
            InlineKeyboardButton(text="🤝 Ittifoqlar", callback_data="menu:alliances"),
            InlineKeyboardButton(text="🎁 Topshiriq & Sandiq", callback_data="menu:quests"),
        ],
        [
            InlineKeyboardButton(text="🏆 Sezon Reytingi", callback_data="menu:ranking"),
        ],
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_to_main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")]]
    )


def register_path_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏰 Mashhur 15 Xonadondan birini tanlash", callback_data="reg:path:canonical")],
            [InlineKeyboardButton(text="⚔️ O'z sulolam va qal'amni yaratish", callback_data="reg:path:custom")],
        ]
    )


def canonical_houses_kb(
    page_houses: List[Dict[str, Any]],
    taken_names: set[str],
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for h in page_houses:
        if h["name"] in taken_names:
            rows.append([InlineKeyboardButton(text=f"🔴 {h['name']} (Band)", callback_data=f"reg:house_taken:{h['code']}")])
        else:
            rows.append([InlineKeyboardButton(text=f"{h['emoji']} {h['name']} — {h['castle']}", callback_data=f"reg:house:{h['code']}")])

    nav: List[InlineKeyboardButton] = []
    if page > 1:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"reg:house_page:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"📄 {page}/{total_pages}", callback_data="noop"))
    if page < total_pages:
        nav.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"reg:house_page:{page + 1}"))
    rows.append(nav)
    rows.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="reg:back_path")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def regions_kb(slot_counts: Optional[Dict[str, Dict[str, int]]] = None) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    row: List[InlineKeyboardButton] = []
    slot_counts = slot_counts or {}
    for region in REGIONS:
        emoji = REGION_EMOJIS.get(region, "🗺")
        info = slot_counts.get(region)
        if info:
            free = info["free"]
            total = info["total"]
            if free <= 0:
                label = f"🔴 {region} (To'lgan)"
                cb = f"reg:region_full:{region}"
            else:
                label = f"{emoji} {region} ({free}/{total})"
                cb = f"reg:region:{region}"
        else:
            label = f"{emoji} {region}"
            cb = f"reg:region:{region}"
        row.append(InlineKeyboardButton(text=label, callback_data=cb))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="reg:back_path")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def alliance_choice_kb(default_alliances: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text=a["name"], callback_data=f"reg:alliance:{a['id']}")]
        for a in default_alliances
    ]
    rows.append([InlineKeyboardButton(text="🏳️ Hozircha betaraf qolish", callback_data="reg:alliance:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def castle_menu_kb(pending_gold: int) -> InlineKeyboardMarkup:
    collect_label = f"💰 Soliq va Oltin Yig'ish (+{pending_gold:,})" if pending_gold > 0 else "💰 Soliq va Oltin Yig'ish"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=collect_label, callback_data="castle:collect")],
            [
                InlineKeyboardButton(text="🏗 Binolarni Rivojlantirish", callback_data="castle:upgrades"),
                InlineKeyboardButton(text="⚔️ Qo'shin Yollash", callback_data="castle:recruit"),
            ],
            [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")],
        ]
    )


def upgrades_kb(user: Dict[str, Any], castle: Dict[str, Any]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for key, cfg in BUILDINGS_CONFIG.items():
        lvl = int(castle.get(cfg["field"], 0) or 0)
        if lvl >= MAX_BUILDING_LEVEL:
            text = f"✅ {cfg['name']} (Max Lvl {lvl})"
            cb = "noop"
        else:
            cost = get_upgrade_cost(key, lvl, user["house_name"])
            text = f"{cfg['name']} Lvl {lvl}→{lvl + 1} ({cost:,}🪙)"
            cb = f"castle:up:{key}"
        rows.append([InlineKeyboardButton(text=text, callback_data=cb)])
    rows.append([
        InlineKeyboardButton(text="🔙 Qal'amga qaytish", callback_data="menu:castle"),
        InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def recruit_kb(user: Dict[str, Any], castle: Dict[str, Any]) -> InlineKeyboardMarkup:
    barracks_lvl = int(castle["barracks_level"])
    rows: List[List[InlineKeyboardButton]] = []
    row: List[InlineKeyboardButton] = []
    for key, pack in RECRUIT_PACKS.items():
        cost = get_recruit_cost(key, barracks_lvl)
        gain = get_recruit_army_gain(key, barracks_lvl, user["house_name"])
        row.append(InlineKeyboardButton(text=f"+{gain:,} ⚔️ ({cost:,}🪙/{pack['energy']}⚡)", callback_data=f"castle:rec:{key}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([
        InlineKeyboardButton(text="🔙 Qal'amga qaytish", callback_data="menu:castle"),
        InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ============================================================
# ASSASINLAR KLAVIATURALARI
# ============================================================
def assassin_locked_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏗 Assasinlar Gildiyasini Qurish (500 🪙)", callback_data="castle:up:assassin_guild")],
            [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")],
        ]
    )


def assassin_menu_kb(counter_intel_level: int) -> InlineKeyboardMarkup:
    ci_cost = get_counter_intel_cost(counter_intel_level)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"🕵️ Josus Yollash ({SPY_HIRE_COST}🪙)", callback_data="ass:hire:spy"),
                InlineKeyboardButton(text=f"🔪 Qotil Yollash ({ASSASSIN_HIRE_COST}🪙)", callback_data="ass:hire:assassin"),
            ],
            [InlineKeyboardButton(text=f"🛡️ Qarshi Razvedka Lvl {counter_intel_level}→{counter_intel_level + 1} ({ci_cost:,}🪙)", callback_data="ass:hire:ci")],
            [
                InlineKeyboardButton(text="👁️ Josuslik (Razvedka)", callback_data="ass:targets:spy:1"),
                InlineKeyboardButton(text="🩸 Suiqasd Yuborish", callback_data="ass:targets:kill:1"),
            ],
            [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")],
        ]
    )


def targets_pagination_kb(
    targets: List[Dict[str, Any]],
    action: str,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for t in targets:
        label = f"👤 Lord {t['lord_name']} [{t['house_name']}]"
        cb = f"ass:do_spy:{t['user_id']}" if action == "spy" else f"ass:pick_kill:{t['user_id']}"
        rows.append([InlineKeyboardButton(text=label, callback_data=cb)])

    nav: List[InlineKeyboardButton] = []
    if page > 1:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"ass:targets:{action}:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"📄 {page}/{total_pages}", callback_data="noop"))
    if page < total_pages:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"ass:targets:{action}:{page + 1}"))
    rows.append(nav)
    rows.append([InlineKeyboardButton(text="🔙 Assasinlar Jamiyati", callback_data="menu:assassins")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kill_mission_kb(target_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💰 Xazinani o'g'irlash (15–25%)", callback_data=f"ass:exec:{target_id}:steal_gold")],
            [InlineKeyboardButton(text="⚔️ Sarkardani yo'q qilish (-15% qo'shin)", callback_data=f"ass:exec:{target_id}:kill_commander")],
            [InlineKeyboardButton(text="🐉 Ajdarho boqchisiga suiqasd (-30% kuch)", callback_data=f"ass:exec:{target_id}:wound_dragon")],
            [InlineKeyboardButton(text="🔙 Nishonlar ro'yxati", callback_data="ass:targets:kill:1")],
        ]
    )


# ============================================================
# ITTIFOQLAR KLAVIATURALARI
# ============================================================
def alliances_kb(user_alliance_id: Optional[int], alliances: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for a in alliances:
        if user_alliance_id == a["id"]:
            rows.append([InlineKeyboardButton(text=f"✅ {a['name']} (A'zosiz)", callback_data="noop")])
        else:
            rows.append([InlineKeyboardButton(text=f"➕ {a['name']}", callback_data=f"alliance:join:{a['id']}")])

    if user_alliance_id:
        rows.append([
            InlineKeyboardButton(text="💰 Ittifoqdoshga Yordam", callback_data="alliance:tribute"),
            InlineKeyboardButton(text="🚪 Chiqish", callback_data="alliance:leave"),
        ])

    rows.append([InlineKeyboardButton(text=f"➕ Yangi Ittifoq Ochish ({CREATE_ALLIANCE_COST:,}🪙)", callback_data="alliance:create")])
    rows.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tribute_members_kb(members: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text=f"👤 Lord {m['lord_name']} [{m['house_name']}]", callback_data=f"alliance:trib_to:{m['user_id']}")]
        for m in members
    ]
    rows.append([InlineKeyboardButton(text="🔙 Ittifoqlar", callback_data="menu:alliances")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tribute_amount_kb(recipient_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="500 🪙", callback_data=f"alliance:trib_send:{recipient_id}:500"),
                InlineKeyboardButton(text="1,000 🪙", callback_data=f"alliance:trib_send:{recipient_id}:1000"),
            ],
            [
                InlineKeyboardButton(text="2,500 🪙", callback_data=f"alliance:trib_send:{recipient_id}:2500"),
                InlineKeyboardButton(text="5,000 🪙", callback_data=f"alliance:trib_send:{recipient_id}:5000"),
            ],
            [InlineKeyboardButton(text="🔙 Bekor qilish", callback_data="menu:alliances")],
        ]
    )


# ============================================================
# AJDARHOLAR VA TO'LOV KLAVIATURALARI
# ============================================================
def dragons_home_kb(dragons: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="🔥 Ajdarholar Bozori", callback_data="dragon:shop")]
    ]
    for d in dragons[:6]:
        if int(d["level"]) < 15:
            cost = get_dragon_level_up_cost(int(d["level"]))
            rows.append([
                InlineKeyboardButton(
                    text=f"⬆️ {d['dragon_name']} Lvl {d['level']}→{d['level'] + 1} ({cost:,}🪙)",
                    callback_data=f"dragon:lvlup:{d['id']}",
                )
            ])
    rows.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def dragon_shop_kb() -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for d in DRAGONS_CATALOG:
        if d["tier"] == "gold":
            rows.append([
                InlineKeyboardButton(
                    text=f"{d['emoji']} {d['name']} (+{d['power']:,}) — {d['price_gold']:,}🪙",
                    callback_data=f"dragon:buy_gold:{d['code']}",
                )
            ])
    for d in DRAGONS_CATALOG:
        if d["tier"] == "premium":
            rows.append([
                InlineKeyboardButton(
                    text=f"💎 {d['emoji']} {d['name']} (+{d['power']:,}) — {d['price_uzs']:,} so'm",
                    callback_data=f"dragon:buy_prem:{d['code']}",
                )
            ])
    rows.append([
        InlineKeyboardButton(text="🔙 Mening Ajdarholarim", callback_data="menu:dragons"),
        InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def payment_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="❌ To'lovni bekor qilish", callback_data="dragon:pay_cancel")]]
    )


def admin_payment_kb(payment_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"approve_pay_{payment_id}"),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=f"reject_pay_{payment_id}"),
            ]
        ]
    )


def throne_menu_kb(is_holder: bool) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    if not is_holder:
        rows.append([InlineKeyboardButton(text="⚔️ Qirollik Bandargohiga Yurish", callback_data="throne:attack")])
    rows.append([
        InlineKeyboardButton(text="🔄 Yangilash", callback_data="menu:throne"),
        InlineKeyboardButton(text="🏆 Sezon Reytingi", callback_data="menu:ranking"),
    ])
    rows.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def ranking_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Yangilash", callback_data="menu:ranking"),
                InlineKeyboardButton(text="👑 Qirollik Bandargohi", callback_data="menu:throne"),
            ],
            [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="menu:main")],
        ]
    )
