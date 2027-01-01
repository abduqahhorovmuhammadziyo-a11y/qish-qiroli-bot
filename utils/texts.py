import html
from datetime import datetime, timezone
from typing import Any, Dict, List

from config import (
    ASSASSIN_HIRE_COST,
    ASSASSINATION_ENERGY_COST,
    BUILDINGS_CONFIG,
    CREATE_ALLIANCE_COST,
    DRAGONS_CATALOG,
    MAX_BUILDING_LEVEL,
    MAX_ENERGY,
    PAYMENT_CARD_HOLDER,
    PAYMENT_CARD_NUMBER,
    RECRUIT_PACKS,
    SPY_ENERGY_COST,
    SPY_HIRE_COST,
    THRONE_ATTACK_ENERGY_COST,
    THRONE_CAPTURE_INFLUENCE,
    get_counter_intel_cost,
    get_dragon_level_up_cost,
    get_house_bonus,
    get_recruit_army_gain,
    get_recruit_cost,
    get_upgrade_cost,
)
from database.db import parse_utc


def esc(value: Any) -> str:
    return html.escape(str(value or ""))


def format_throne_holder(throne: Dict[str, Any]) -> str:
    if throne and throne.get("holder_id") and throne.get("holder_lord_name"):
        return f"Lord {esc(throne['holder_lord_name'])} [{esc(throne['holder_house_name'])}]"
    npc_def = throne.get("npc_defense", 5000) if throne else 5000
    return f"Qirollik Gvardiyasi (Bo'sh — {npc_def:,} kuch)"


def welcome_new_user_text() -> str:
    return (
        "⚔️ <b>SHADOW OF THE DRAGON: WESTEROS</b>\n"
        "<i>«Soyalar olovdan tug'iladi, taxt esa qon bilan yuviladi.»</i>\n\n"
        "Yetti Qirollikka xush kelibsiz, musofir! Qadimgi sulolalar o'rtasidagi urush, "
        "yashirin Assasinlar jamiyati va afsonaviy ajdarholar davri boshlanmoqda.\n\n"
        "👤 <b>1-qadam:</b> O'z Lord ismingizni yozing "
        "(masalan: <i>Daemon</i>, <i>Aemond</i>, <i>Cregan</i>):"
    )


def choose_path_text(lord_name: str) -> str:
    return (
        f"Salom, <b>Lord {esc(lord_name)}</b>!\n\n"
        "🛡 <b>2-qadam:</b> Taqdir yo'lingizni tanlang:\n"
        "• <b>Mashhur 15 Xonadon</b> — tarixiy qal'asi va maxsus bonusi bilan "
        "(bir xonadon faqat bitta lordga beriladi).\n"
        "• <b>O'z sulolamni yaratish</b> — Vesterosning 9 hududidan birida "
        "yangi sulola va qal'aga asos soling."
    )


def choose_canonical_house_text(
    page: int,
    total_pages: int,
    page_houses: List[Dict[str, Any]],
    taken: set[str],
) -> str:
    lines = [
        f"🏰 <b>MASHHUR 15 XONADON</b> (Sahifa {page}/{total_pages})",
        "<i>Band qilingan xonadonlarni tanlab bo'lmaydi.</i>\n",
    ]
    for h in page_houses:
        status = "🔴 BAND" if h["name"] in taken else "🟢 BO'SH"
        lines.append(
            f"{h['emoji']} <b>{esc(h['name'])}</b> — {esc(h['castle'])} [{status}]\n"
            f"   └ <i>Bonus: {esc(h['bonus_text'])}</i>"
        )
    return "\n".join(lines)


def choose_region_text() -> str:
    return (
        "🗺 <b>VESTEROS HUDUDINI TANLANG</b>\n\n"
        "Yangi sulolangiz va qal'angiz qaysi zaminda qad ko'taradi?"
    )


def enter_custom_house_text(region: str) -> str:
    return (
        f"🗺 Tanlangan hudud: <b>{esc(region)}</b>\n\n"
        "🛡 <b>Sulola (Xonadon) nomini yozing</b> (masalan: <i>House Shadow</i>):\n"
        "<i>3–35 ta belgi, takrorlanmas nom bo'lishi kerak.</i>"
    )


def enter_custom_castle_text(house_name: str) -> str:
    return (
        f"🛡 Sulola: <b>{esc(house_name)}</b>\n\n"
        "🏰 <b>Qal'angiz nomini yozing</b> (masalan: <i>Darkhold</i>):"
    )


def choose_alliance_text(lord_name: str, house_name: str, castle_name: str) -> str:
    return (
        "🤝 <b>SO'NGGI QADAM: ITTIFOQ TANLASH</b>\n\n"
        f"👤 Lord: <b>{esc(lord_name)}</b>\n"
        f"🛡 Sulola: <b>{esc(house_name)}</b>\n"
        f"🏰 Qal'a: <b>{esc(castle_name)}</b>\n\n"
        "Temir Taxt uchun qaysi bayroq ostida kurashasiz?"
    )


def main_dashboard_text(user: Dict[str, Any], throne: Dict[str, Any]) -> str:
    house_bonus = get_house_bonus(user["house_name"])
    alliance_str = esc(user["alliance_name"]) if user.get("alliance_name") else "🏳️ Betaraf"
    king_badge = " 👑" if user.get("is_king") else ""
    dragon_power = int(user.get("dragon_power_total") or 0)
    total_power = int(user.get("army_power") or 0) + dragon_power
    dragons_count = int(user.get("dragons_count") or 0)

    return (
        "⚔️ <b>SHADOW OF THE DRAGON: WESTEROS</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 <b>Qirollik Bandargohi (Temir Taxt):</b>\n"
        f"   └ {format_throne_holder(throne)}\n\n"
        f"👤 <b>Lord:</b> {esc(user['lord_name'])}{king_badge}\n"
        f"🛡 <b>Sulola:</b> {esc(user['house_name'])} ({esc(user['region'])})\n"
        f"   └ <i>{esc(house_bonus['bonus_text'])}</i>\n"
        f"🏰 <b>Qal'a:</b> {esc(user['castle_name'])}\n"
        f"🤝 <b>Ittifoq:</b> {alliance_str}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Oltin:</b> {int(user['gold']):,}  |  ⭐ <b>Obro':</b> {int(user['influence']):,}\n"
        f"⚔️ <b>Qo'shin:</b> {int(user['army_power']):,}  |  🐉 <b>Ajdarho ({dragons_count}):</b> +{dragon_power:,}\n"
        f"🔥 <b>Jami Kuch:</b> <b>{total_power:,}</b>  |  ⚡ <b>Energiya:</b> {int(user['energy'])}/{MAX_ENERGY}"
    )


def castle_overview_text(
    user: Dict[str, Any],
    castle: Dict[str, Any],
    pending_gold: int,
    elapsed_minutes: int,
    income_per_hour: int,
) -> str:
    return (
        f"🏰 <b>{esc(user['castle_name']).upper()}</b>\n"
        f"<i>Lord {esc(user['lord_name'])} — {esc(user['house_name'])}</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Xazina:</b> {int(user['gold']):,} oltin\n"
        f"⛏️ <b>Soatlik daromad:</b> +{income_per_hour:,} oltin/soat\n"
        f"🧾 <b>Yig'ilmagan soliq:</b> <b>{pending_gold:,}</b> oltin <i>({elapsed_minutes} daqiqa o'tdi)</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "<b>Qal'a infratuzilmasi:</b>\n"
        f"• 🏰 Qal'a Devori: <b>Lvl {castle['castle_level']}</b>\n"
        f"• ⛏️ Oltin Koni: <b>Lvl {castle['mine_level']}</b>\n"
        f"• ⚔️ Kazarma: <b>Lvl {castle['barracks_level']}</b>\n"
        f"• 🗡️ Assasinlar Gildiyasi: <b>{'Lvl ' + str(castle['assassin_guild_level']) if castle['assassin_guild_level'] > 0 else 'Ochilmagan'}</b>\n"
        f"• 🐉 Ajdarho Ini: <b>{'Lvl ' + str(castle['dragon_pit_level']) if castle['dragon_pit_level'] > 0 else 'Ochilmagan'}</b>"
    )


def upgrade_menu_text(user: Dict[str, Any], castle: Dict[str, Any]) -> str:
    lines = [
        "🏗 <b>BINOLARNI RIVOJLANTIRISH</b>",
        f"💰 Mavjud oltin: <b>{int(user['gold']):,}</b> 🪙\n",
    ]
    for key, cfg in BUILDINGS_CONFIG.items():
        lvl = int(castle.get(cfg["field"], 0) or 0)
        if lvl >= MAX_BUILDING_LEVEL:
            cost_str = "MAKSIMAL"
        else:
            cost = get_upgrade_cost(key, lvl, user["house_name"])
            cost_str = f"{cost:,} 🪙"
        lines.append(
            f"• {cfg['name']} — <b>Lvl {lvl}</b> → <i>{cost_str}</i>\n"
            f"   └ {esc(cfg['desc'])}"
        )
    return "\n".join(lines)


def recruit_menu_text(user: Dict[str, Any], castle: Dict[str, Any]) -> str:
    barracks_lvl = int(castle["barracks_level"])
    income_bonus = (barracks_lvl - 1) * 5
    discount = min(30, (barracks_lvl - 1) * 2)
    lines = [
        "⚔️ <b>QO'SHIN YOLLASH</b>",
        f"💰 Oltin: <b>{int(user['gold']):,}</b> | ⚡ Energiya: <b>{int(user['energy'])}/{MAX_ENERGY}</b>",
        f"🪖 Joriy qo'shin kuchi: <b>{int(user['army_power']):,}</b>",
        f"🏛 Kazarma Lvl {barracks_lvl}: <i>+{income_bonus}% kuch, -{discount}% narx chegirmasi</i>\n",
    ]
    for key, pack in RECRUIT_PACKS.items():
        cost = get_recruit_cost(key, barracks_lvl)
        gain = get_recruit_army_gain(key, barracks_lvl, user["house_name"])
        lines.append(f"• <b>+{gain:,}</b> kuch — {cost:,} 🪙 | {pack['energy']} ⚡")
    return "\n".join(lines)


# ============================================================
# ASSASINLAR JAMIYATI MATNLARI
# ============================================================
def assassin_locked_text(user: Dict[str, Any]) -> str:
    return (
        "🗡️ <b>MAXFIY ASSASINLAR JAMIYATI</b>\n"
        "<i>«Qorong'ulikda hech qanday qal'a daxlsiz emas...»</i>\n\n"
        "Hozircha qal'angizda <b>Assasinlar Gildiyasi</b> qurilmagan.\n"
        f"💰 Sizning oltiningiz: <b>{int(user['gold']):,}</b> 🪙\n\n"
        "Uni hoziroq <b>500 🪙</b> evaziga qurishingiz mumkin!"
    )


def assassin_menu_text(user: Dict[str, Any], castle: Dict[str, Any]) -> str:
    ci_lvl = int(user.get("counter_intel_level") or 1)
    ci_cost = get_counter_intel_cost(ci_lvl)
    return (
        f"🗡️ <b>MAXFIY ASSASINLAR JAMIYATI (Lvl {castle['assassin_guild_level']})</b>\n"
        "<i>«Soyalar sizning xizmatingizda, Lord.»</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Oltin: <b>{int(user['gold']):,}</b>  |  ⚡ Energiya: <b>{int(user['energy'])}/{MAX_ENERGY}</b>\n"
        f"🕵️ Josuslar: <b>{int(user.get('spies_count') or 0)}</b>  |  🔪 Assasinlar: <b>{int(user.get('assassins_count') or 0)}</b>\n"
        f"🛡️ Qarshi Razvedka: <b>Lvl {ci_lvl}</b> <i>(keyingisi: {ci_cost:,} 🪙)</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"• Josus yollash: <b>{SPY_HIRE_COST:,} 🪙</b>\n"
        f"• Maxfiy Qotil yollash: <b>{ASSASSIN_HIRE_COST:,} 🪙</b>\n"
        f"• Razvedka: <b>{SPY_ENERGY_COST} ⚡</b> | Suiqasd: <b>1 Assasin + {ASSASSINATION_ENERGY_COST} ⚡</b>"
    )


def spy_report_text(result: Dict[str, Any]) -> str:
    t = result["target"]
    if result["success"]:
        alliance = esc(t.get("alliance_name") or "🏳️ Betaraf")
        return (
            "👁️ <b>MAXFIY RAZVEDKA HISOBOTI (MUVAFFAQIYATLI)</b>\n"
            f"<i>Ehtimol: {result['chance']}%</i>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>Lord {esc(t['lord_name'])}</b> [{esc(t['house_name'])}]\n"
            f"🏰 Qal'a: <b>{esc(t['castle_name'])}</b> ({esc(t['region'])})\n"
            f"🤝 Ittifoq: <b>{alliance}</b>\n"
            f"💰 Oltin: <b>{int(t['gold']):,}</b> 🪙\n"
            f"⚔️ Qo'shin kuchi: <b>{int(t['army_power']):,}</b>\n"
            f"🐉 Ajdarholar: <b>{int(t.get('dragons_count') or 0)}</b> (+{int(t.get('dragon_power') or 0):,} kuch)\n"
            f"🛡️ Qarshi razvedka: <b>Lvl {int(t.get('counter_intel_level') or 1)}</b>"
        )
    return (
        "🚨 <b>JOSUS QO'LGA TUSHDI!</b>\n"
        f"<i>Ehtimol: {result['chance']}%</i>\n\n"
        f"<b>Lord {esc(t['lord_name'])}</b> qal'asi soqchilari josusingizni fosh qildi (-1 Josus).\n"
        "Raqib lordga ogohlantirish xabari yuborildi."
    )


def assassination_result_text(result: Dict[str, Any]) -> str:
    t = result["target"]
    if result["success"]:
        return (
            "🩸 <b>SUIQASD MUVAFFAQIYATLI YAKUNLANDI!</b>\n"
            f"<i>Ehtimol: {result['chance']}%</i>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"Nishon: <b>Lord {esc(t['lord_name'])}</b> [{esc(t['house_name'])}]\n"
            f"Natija: {result['outcome_text']}"
        )
    return (
        "❌ <b>SUIQASD BARBOD BO'LDI</b>\n"
        f"<i>Ehtimol: {result['chance']}%</i>\n\n"
        f"Assasiningiz <b>Lord {esc(t['lord_name'])}</b> soqchilari tomonidan yo'q qilindi.\n"
        "Raqibga ogohlantirish yuborildi!"
    )


# ============================================================
# ITTIFOQLAR MATNLARI
# ============================================================
def alliances_overview_text(user: Dict[str, Any], alliances: List[Dict[str, Any]]) -> str:
    current = esc(user["alliance_name"]) if user.get("alliance_name") else "🏳️ Betaraf"
    lines = [
        "🤝 <b>VESTEROS ITTIFOQLARI</b>",
        f"Sizning ittifoqingiz: <b>{current}</b>",
        f"💰 Yangi ittifoq ochish narxi: <b>{CREATE_ALLIANCE_COST:,} 🪙</b>\n",
        "<b>Mavjud ittifoqlar:</b>",
    ]
    for a in alliances:
        leader = f" | Lider: Lord {esc(a['leader_name'])}" if a.get("leader_name") else ""
        lines.append(
            f"• <b>{esc(a['name'])}</b> — {int(a.get('member_count', 0))} a'zo | "
            f"🔥 {int(a.get('total_power', 0)):,} kuch{leader}"
        )
    lines.append("\n<i>Bir ittifoqdagi lordlar bir-biriga hujum qila olmaydi va oltin yordam yubora oladi.</i>")
    return "\n".join(lines)


# ============================================================
# AJDARHOLAR VA TO'LOV (DONAT) MATNLARI
# ============================================================
def my_dragons_text(user: Dict[str, Any], castle: Dict[str, Any], dragons: List[Dict[str, Any]]) -> str:
    pit_lvl = int(castle["dragon_pit_level"])
    total_dp = sum(int(d["power"]) for d in dragons)
    lines = [
        f"🐉 <b>MENING AJDARHOLARIM</b> (In: Lvl {pit_lvl})",
        f"🔥 Jami ajdarho kuchi: <b>+{total_dp:,}</b> | 💰 Oltin: <b>{int(user['gold']):,}</b> 🪙",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    if not dragons:
        lines.append("<i>Hozircha ajdarholaringiz yo'q. «Ajdarholar Bozori» dan xarid qiling!</i>")
    else:
        for d in dragons:
            tier_badge = "💎 PREMIUM" if d["tier"] == "premium" else "🪙 OLTIN"
            wound = " 🩹(Yarador: -30%)" if d.get("wounded_next_battle") else ""
            up_cost = get_dragon_level_up_cost(int(d["level"]))
            lines.append(
                f"• <b>{esc(d['dragon_name'])}</b> [{tier_badge}]{wound}\n"
                f"   └ Lvl <b>{d['level']}</b> | Kuch: <b>+{int(d['power']):,}</b> | Keyingi Lvl: {up_cost:,} 🪙"
            )
    return "\n".join(lines)


def dragon_shop_text(user: Dict[str, Any]) -> str:
    lines = [
        "🔥 <b>AJDARHOLAR BOZORI</b>",
        f"💰 Mavjud oltiningiz: <b>{int(user['gold']):,}</b> 🪙\n",
        "<b>1-toifa: O'yin Oltiniga (Gold)</b>",
    ]
    for d in DRAGONS_CATALOG:
        if d["tier"] == "gold":
            lines.append(
                f"• {d['emoji']} <b>{esc(d['name'])}</b> — +{d['power']:,} kuch | <b>{d['price_gold']:,} 🪙</b>"
            )
    lines.append("\n<b>2-toifa: Afsonaviy Gigantlar (Karta orqali)</b>")
    for d in DRAGONS_CATALOG:
        if d["tier"] == "premium":
            lines.append(
                f"• {d['emoji']} <b>{esc(d['name'])}</b> — +{d['power']:,} kuch | <b>{d['price_uzs']:,} so'm</b>"
            )
    return "\n".join(lines)


def premium_payment_text(dragon: Dict[str, Any]) -> str:
    return (
        f"💎 <b>{dragon['emoji']} {esc(dragon['name'])} — XARID</b>\n"
        f"<i>{esc(dragon['desc'])}</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"⚔️ Jangovar kuch: <b>+{dragon['power']:,}</b>\n"
        f"💰 Summa: <b>{dragon['price_uzs']:,} so'm</b>\n\n"
        f"💳 Karta: <code>{esc(PAYMENT_CARD_NUMBER)}</code>\n"
        f"👤 Karta egasi: <b>{esc(PAYMENT_CARD_HOLDER)}</b>\n\n"
        "📸 <b>To'lovni amalga oshirgach, chek rasmini (skrinshot) yoki PDF faylini shu yerga yuboring!</b>\n"
        "<i>Bekor qilish uchun /cancel yoki pastdagi tugmani bosing.</i>"
    )


def admin_payment_caption(payment_id: int, user: Dict[str, Any], dragon: Dict[str, Any]) -> str:
    return (
        f"💳 <b>YANGI DONAT TO'LOVI #{payment_id}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Lord: <b>{esc(user['lord_name'])}</b> (ID: <code>{user['user_id']}</code>)\n"
        f"🛡 Xonadon: <b>{esc(user['house_name'])}</b>\n"
        f"🐉 Ajdarho: <b>{esc(dragon['name'])}</b> (+{dragon['power']:,} kuch)\n"
        f"💰 Summa: <b>{dragon['price_uzs']:,} so'm</b>"
    )


# ============================================================
# TEMIR TAXT VA SEZON REYTINGI MATNLARI
# ============================================================
def throne_overview_text(user: Dict[str, Any], throne: Dict[str, Any]) -> str:
    season_num = int(throne.get("season_number", 1))
    end_dt = parse_utc(throne.get("season_end_date"))
    remaining = max(0, (end_dt - datetime.now(timezone.utc)).days)

    holder_id = throne.get("holder_id")
    if holder_id and throne.get("holder_lord_name"):
        holder_line = (
            f"👑 <b>Lord {esc(throne['holder_lord_name'])}</b> "
            f"[{esc(throne['holder_house_name'])}]"
        )
        h_total = int(throne.get("holder_army_power") or 0) + int(throne.get("holder_dragon_power") or 0)
        defense_info = (
            f"🛡 Jami kuch: <b>{h_total:,}</b> "
            f"(Qo'shin: {int(throne.get('holder_army_power') or 0):,}, "
            f"Ajdarho: +{int(throne.get('holder_dragon_power') or 0):,}, "
            f"Qal'a Lvl {int(throne.get('holder_castle_level') or 1)})"
        )
    else:
        holder_line = "🛡 <b>Qirollik Gvardiyasi (Bo'sh)</b>"
        defense_info = f"🛡 Mudofaa kuchi: <b>{int(throne.get('npc_defense', 5000)):,}</b>"

    is_me = holder_id == user["user_id"]
    status_note = (
        "\n\n✨ <i>Temir Taxt hozir sizning qo'lingizda, Hazratim! Uni dushmanlardan asrang.</i>"
        if is_me
        else f"\n\n⚔️ Taxtga yurish narxi: <b>{THRONE_ATTACK_ENERGY_COST} ⚡</b>\n"
             f"🏆 G'alaba mukofoti: <b>+{THRONE_CAPTURE_INFLUENCE} ⭐ Obro'</b> va Qirol unvoni!"
    )

    return (
        "👑 <b>QIROLLIK BANDARGOHI — TEMIR TAXT</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🏛 <b>Hukmdor:</b> {holder_line}\n"
        f"{defense_info}\n"
        f"⏳ <b>{season_num}-sezon tugashigacha:</b> {remaining} kun\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📜 <b>Sezon G'olibi Qoidasi:</b>\n"
        "<i>Sezon yakunida Qirollik Bandargohi (Temir Taxt) kimning qo'lida bo'lsa, "
        "o'sha Lord <b>1-o'rin (Sezon Qiroli)</b> bo'ladi! 2- va 3-o'rinlar eng yuqori "
        "Obro' (Influence) ochkosiga ega lordlarga beriladi.</i>"
        f"{status_note}"
    )


def throne_battle_result_text(result: Dict[str, Any]) -> str:
    dragon_line = (
        f"🐉 Ajdarho yordami: <b>+{int(result.get('attacker_dragon_power', 0)):,}</b>\n"
        if result.get("attacker_dragon_power", 0) > 0
        else ""
    )
    if result["won"]:
        return (
            "🔥👑 <b>TEMIR TAXT EGALLANDI!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"Raqib: <b>{esc(result['defender_label'])}</b>\n"
            f"{dragon_line}"
            f"⚔️ Sizning zarbangiz: <b>{result['attacker_eff']:,}</b>\n"
            f"🛡 Raqib mudofaasi: <b>{result['defender_eff']:,}</b>\n"
            f"💀 Yo'qotishlaringiz: -{result['attacker_loss']:,} qo'shin kuchi\n"
            f"⭐ Mukofot: <b>+{result['influence_gain']} Obro'</b>\n\n"
            "<i>Butun Vesteros bo'ylab qarg'alar uchirildi: yangi Qirol taxtga o'tirdi!</i>"
        )
    return (
        "💔 <b>YURISH MAG'LUBIYAT BILAN YAKUNLANDI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Raqib: <b>{esc(result['defender_label'])}</b>\n"
        f"{dragon_line}"
        f"⚔️ Sizning zarbangiz: <b>{result['attacker_eff']:,}</b>\n"
        f"🛡 Raqib mudofaasi: <b>{result['defender_eff']:,}</b>\n"
        f"💀 Yo'qotishlaringiz: -{result['attacker_loss']:,} qo'shin kuchi\n"
        f"🔥 Dushman talofati: -{result['defender_loss']:,} mudofaa kuchi\n\n"
        "<i>Qo'shin yoki ajdarholaringizni kuchaytirib, yana bir bor qaytib keling!</i>"
    )


def throne_announcement_text(result: Dict[str, Any]) -> str:
    return (
        "📣 <b>VESTEROSDA YANGI QIROL!</b>\n\n"
        f"👑 <b>Lord {esc(result['attacker_name'])}</b> "
        f"[{esc(result['attacker_house'])}] "
        f"Qirollik Bandargohidagi <b>{esc(result['defender_label'])}</b> kuchlarini tor-mor etib, "
        "<b>Temir Taxtni</b> egalladi!"
    )


def season_ranking_text(ranking: Dict[str, Any]) -> str:
    throne = ranking["throne"]
    first = ranking["first"]
    second = ranking["second"]
    third = ranking["third"]
    top_list = ranking["top_list"]

    lines = [
        f"🏆 <b>{int(throne.get('season_number', 1))}-SEZON REYTINGI</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    if first:
        lines.append(
            f"👑 <b>1-o'rin (Taxt Egasi):</b> Lord {esc(first['lord_name'])} "
            f"[{esc(first['house_name'])}] — {int(first['influence']):,} ⭐"
        )
    else:
        lines.append("👑 <b>1-o'rin (Taxt Egasi):</b> <i>Hali egallanmagan (NPC Gvardiya)</i>")

    if second:
        lines.append(
            f"🥈 <b>2-o'rin (Obro'):</b> Lord {esc(second['lord_name'])} "
            f"[{esc(second['house_name'])}] — {int(second['influence']):,} ⭐"
        )
    if third:
        lines.append(
            f"🥉 <b>3-o'rin (Obro'):</b> Lord {esc(third['lord_name'])} "
            f"[{esc(third['house_name'])}] — {int(third['influence']):,} ⭐"
        )

    lines.append("━━━━━━━━━━━━━━━━━━━━\n<b>Top-20 Lordlar:</b>")
    if not top_list:
        lines.append("<i>Hozircha ro'yxatda lordlar yo'q.</i>")
    else:
        for idx, p in enumerate(top_list[:20], start=1):
            crown = " 👑" if p.get("is_king") else ""
            score = int(p.get("rating_score", p.get("total_power", 0)))
            lines.append(
                f"{idx}. <b>Lord {esc(p['lord_name'])}</b>{crown} "
                f"({esc(p['house_name'])}) — 📊 <b>{score:,}</b> | ⭐ {int(p['influence']):,}"
            )
    return "\n".join(lines)
