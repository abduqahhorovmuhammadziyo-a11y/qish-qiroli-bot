import math
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from config import (
    ASSASSIN_HIRE_COST,
    ASSASSINATION_ENERGY_COST,
    BUILDINGS_CONFIG,
    CASTLE_COORDS,
    CREATE_ALLIANCE_COST,
    DAILY_QUESTS_CONFIG,
    DRAGON_BY_CODE,
    DRAGON_LEVEL_UP_POWER_BONUS,
    ENERGY_REGEN_PER_HOUR,
    FREE_CHEST_COOLDOWN_HOURS,
    MAX_BUILDING_LEVEL,
    MAX_ENERGY,
    MINE_MAX_ACCUMULATION_HOURS,
    PAYMENT_CARD_HOLDER,
    PAYMENT_CARD_NUMBER,
    PLOT_BY_HOUSE,
    PLOT_BY_ID,
    PLOTS_BY_REGION,
    PROVINCE_SLOTS,
    RECRUIT_PACKS,
    REGION_COORDS,
    REGIONS,
    ROYAL_CHEST_COST_GOLD,
    SECOND_BUILDER_COST,
    SPY_ENERGY_COST,
    SPY_HIRE_COST,
    STARTING_ARMY_POWER,
    STARTING_ENERGY,
    STARTING_GOLD,
    STARTING_INFLUENCE,
    THRONE_ATTACK_ENERGY_COST,
    THRONE_CAPTURE_INFLUENCE,
    TROOP_TYPES,
    get_barracks_army_limit,
    get_counter_intel_cost,
    get_dragon_level_up_cost,
    get_house_bonus,
    get_instant_finish_cost,
    get_mine_income_per_hour,
    get_recruit_army_gain,
    get_recruit_cost,
    get_upgrade_cost,
    get_upgrade_time_seconds,
    normalize_building_key,
)
from database.db import get_db_connection, parse_utc, utc_now_str


def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ============================================================
# ACTIVE UPGRADES AUTO-COMPLETE
# ============================================================
async def process_finished_upgrades(user_id: int) -> List[Dict[str, Any]]:
    """Vaqt tugagan barcha qurilishlarni avtomatik yakunlaydi."""
    now_dt = datetime.now(timezone.utc)
    completed: List[Dict[str, Any]] = []

    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT * FROM active_upgrades WHERE user_id = ? ORDER BY finish_at ASC;",
            (user_id,),
        )
        rows = await cur.fetchall()
        for row in rows:
            finish_dt = parse_utc(row["finish_at"])
            if finish_dt <= now_dt:
                bkey = normalize_building_key(row["building_type"])
                cfg = BUILDINGS_CONFIG.get(bkey)
                if cfg:
                    field = cfg["field"]
                    target_lvl = int(row["target_level"])
                    inf_gain = int(cfg["influence_gain"])
                    await conn.execute(
                        f"UPDATE castles SET {field} = MAX({field}, ?) WHERE user_id = ?;",
                        (target_lvl, user_id),
                    )
                    await conn.execute(
                        "UPDATE users SET influence = influence + ? WHERE user_id = ?;",
                        (inf_gain, user_id),
                    )
                    completed.append({
                        "building_type": bkey,
                        "name": cfg["name"],
                        "level": target_lvl,
                        "influence_gain": inf_gain,
                    })
                await conn.execute("DELETE FROM active_upgrades WHERE id = ?;", (row["id"],))
        if rows:
            await conn.commit()
    return completed


async def get_active_upgrades(user_id: int) -> List[Dict[str, Any]]:
    now_dt = datetime.now(timezone.utc)
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT * FROM active_upgrades WHERE user_id = ? ORDER BY finish_at ASC;",
            (user_id,),
        )
        rows = []
        for r in await cur.fetchall():
            d = dict(r)
            finish_dt = parse_utc(d["finish_at"])
            rem = max(0, int((finish_dt - now_dt).total_seconds()))
            d["remaining_seconds"] = rem
            d["instant_cost"] = get_instant_finish_cost(rem)
            rows.append(d)
        return rows


# ============================================================
# DAILY QUESTS HELPERS
# ============================================================
async def _ensure_daily_quests_conn(conn, user_id: int, date_str: str) -> None:
    for code, cfg in DAILY_QUESTS_CONFIG.items():
        await conn.execute(
            """
            INSERT OR IGNORE INTO daily_quests (user_id, quest_date, quest_code, progress, target, claimed)
            VALUES (?, ?, ?, 0, ?, 0);
            """,
            (user_id, date_str, code, int(cfg["target"])),
        )


async def _increment_daily_quest_conn(conn, user_id: int, quest_code: str, amount: int = 1) -> None:
    if quest_code not in DAILY_QUESTS_CONFIG:
        return
    date_str = _today_str()
    await _ensure_daily_quests_conn(conn, user_id, date_str)
    target = int(DAILY_QUESTS_CONFIG[quest_code]["target"])
    await conn.execute(
        """
        UPDATE daily_quests
        SET progress = MIN(?, progress + ?)
        WHERE user_id = ? AND quest_date = ? AND quest_code = ? AND claimed = 0;
        """,
        (target, amount, user_id, date_str, quest_code),
    )


async def get_daily_quests(user_id: int) -> List[Dict[str, Any]]:
    date_str = _today_str()
    async with get_db_connection() as conn:
        await _ensure_daily_quests_conn(conn, user_id, date_str)
        await conn.commit()
        cur = await conn.execute(
            "SELECT * FROM daily_quests WHERE user_id = ? AND quest_date = ? ORDER BY id ASC;",
            (user_id, date_str),
        )
        rows = []
        for r in await cur.fetchall():
            cfg = DAILY_QUESTS_CONFIG.get(r["quest_code"], {})
            rows.append({
                "quest_code": r["quest_code"],
                "title": cfg.get("title", r["quest_code"]),
                "desc": cfg.get("desc", ""),
                "progress": int(r["progress"]),
                "target": int(r["target"]),
                "completed": int(r["progress"]) >= int(r["target"]),
                "claimed": bool(r["claimed"]),
                "reward_gold": int(cfg.get("reward_gold", 0)),
                "reward_energy": int(cfg.get("reward_energy", 0)),
            })
        return rows


async def claim_daily_quest(user_id: int, quest_code: str) -> Tuple[bool, str]:
    cfg = DAILY_QUESTS_CONFIG.get(quest_code)
    if not cfg:
        return False, "Topshiriq topilmadi."
    date_str = _today_str()
    async with get_db_connection() as conn:
        await _ensure_daily_quests_conn(conn, user_id, date_str)
        cur = await conn.execute(
            """
            SELECT * FROM daily_quests
            WHERE user_id = ? AND quest_date = ? AND quest_code = ?;
            """,
            (user_id, date_str, quest_code),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Topshiriq topilmadi."
        if row["claimed"]:
            return False, "Bu mukofot allaqachon olingan!"
        if int(row["progress"]) < int(row["target"]):
            return False, f"Topshiriq hali bajarilmagan ({row['progress']}/{row['target']})."

        reward_gold = int(cfg["reward_gold"])
        reward_energy = int(cfg["reward_energy"])
        await conn.execute("UPDATE daily_quests SET claimed = 1 WHERE id = ?;", (row["id"],))
        await conn.execute(
            "UPDATE users SET gold = gold + ?, energy = MIN(?, energy + ?) WHERE user_id = ?;",
            (reward_gold, MAX_ENERGY, reward_energy, user_id),
        )
        await conn.commit()

        bonus_str = f"+{reward_gold:,} 🪙" + (f" va +{reward_energy} ⚡" if reward_energy > 0 else "")
        return True, f"🎁 {cfg['title']} mukofoti olindi: {bonus_str}!"


# ============================================================
# RESOURCE CHESTS (FREE 6H & ROYAL 1,500 GOLD)
# ============================================================
async def get_chest_status(user_id: int) -> Dict[str, Any]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT last_free_chest, gold FROM users WHERE user_id = ?;", (user_id,))
        row = await cur.fetchone()
        if not row:
            return {"free_ready": False, "free_remaining_seconds": 0, "royal_cost": ROYAL_CHEST_COST_GOLD}

        last_str = row["last_free_chest"]
        if not last_str:
            rem = 0
        else:
            last_dt = parse_utc(last_str)
            next_dt = last_dt + timedelta(hours=FREE_CHEST_COOLDOWN_HOURS)
            rem = max(0, int((next_dt - datetime.now(timezone.utc)).total_seconds()))

        return {
            "free_ready": rem <= 0,
            "free_remaining_seconds": rem,
            "royal_cost": ROYAL_CHEST_COST_GOLD,
        }


async def open_chest(user_id: int, chest_type: str) -> Tuple[bool, str, Dict[str, Any]]:
    now_dt = datetime.now(timezone.utc)
    now_str = utc_now_str()

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, u.energy, u.army_power, u.last_free_chest, c.barracks_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi.", {}

        if chest_type == "free":
            last_str = row["last_free_chest"]
            if last_str:
                next_dt = parse_utc(last_str) + timedelta(hours=FREE_CHEST_COOLDOWN_HOURS)
                rem = int((next_dt - now_dt).total_seconds())
                if rem > 0:
                    mins = max(1, math.ceil(rem / 60))
                    return False, f"⏳ Bepul sandiq hali tayyor emas! Qolgan vaqt: {mins} daqiqa.", {}

            roll = random.randint(1, 100)
            if roll <= 50:
                gold_gain = random.randint(150, 300)
                await conn.execute(
                    "UPDATE users SET gold = gold + ?, last_free_chest = ? WHERE user_id = ?;",
                    (gold_gain, now_str, user_id),
                )
                reward = {"type": "gold", "amount": gold_gain, "label": f"+{gold_gain:,} 🪙 Oltin"}
            elif roll <= 80:
                await conn.execute(
                    "UPDATE users SET energy = MIN(?, energy + 15), last_free_chest = ? WHERE user_id = ?;",
                    (MAX_ENERGY, now_str, user_id),
                )
                reward = {"type": "energy", "amount": 15, "label": "+15 ⚡ Energiya"}
            else:
                await conn.execute(
                    "UPDATE users SET spies_count = spies_count + 1, last_free_chest = ? WHERE user_id = ?;",
                    (now_str, user_id),
                )
                reward = {"type": "spy", "amount": 1, "label": "🕵️ +1 Bepul Josus"}

            await conn.commit()
            return True, f"📦 Yog'och Sandiq ochildi: {reward['label']}!", reward

        elif chest_type == "royal":
            if int(row["gold"]) < ROYAL_CHEST_COST_GOLD:
                return (
                    False,
                    f"Oltin yetarli emas! Kerak: {ROYAL_CHEST_COST_GOLD:,} 🪙, sizda: {int(row['gold']):,} 🪙.",
                    {},
                )

            await conn.execute(
                "UPDATE users SET gold = gold - ? WHERE user_id = ?;",
                (ROYAL_CHEST_COST_GOLD, user_id),
            )
            roll = random.randint(1, 100)
            if roll <= 45:
                gold_gain = random.randint(1000, 2200)
                await conn.execute("UPDATE users SET gold = gold + ? WHERE user_id = ?;", (gold_gain, user_id))
                reward = {"type": "gold", "amount": gold_gain, "label": f"+{gold_gain:,} 🪙 Oltin"}
            elif roll <= 80:
                await conn.execute("UPDATE users SET army_power = army_power + 400 WHERE user_id = ?;", (user_id,))
                reward = {"type": "army", "amount": 400, "label": "⚔️ +400 Qo'shin kuchi"}
            else:
                await conn.execute("UPDATE users SET assassins_count = assassins_count + 1 WHERE user_id = ?;", (user_id,))
                reward = {"type": "assassin", "amount": 1, "label": "🔪 +1 Maxfiy Qotil (Assasin)"}

            await conn.commit()
            return True, f"👑 Qirollik Sandig'i ochildi: {reward['label']}!", reward

        return False, "Noto'g'ri sandiq turi.", {}


# ============================================================
# USERS CRUD
# ============================================================
async def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    await process_finished_upgrades(user_id)
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.*,
                   a.name AS alliance_name,
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragon_power_total,
                   COALESCE((SELECT COUNT(*) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragons_count
            FROM users u
            LEFT JOIN alliances a ON a.id = u.alliance_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return None
        data = dict(row)
        data["builders_count"] = int(data.get("builders_count") or 1)
        data["total_power"] = int(data["army_power"]) + int(data["dragon_power_total"])
        return data


async def get_target_lords(exclude_user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.user_id, u.lord_name, u.house_name, u.region,
                   u.army_power, u.gold, u.influence, u.alliance_id,
                   u.counter_intel_level, a.name AS alliance_name
            FROM users u
            LEFT JOIN alliances a ON a.id = u.alliance_id
            WHERE u.user_id != ?
            ORDER BY u.influence DESC, u.army_power DESC
            LIMIT ?;
            """,
            (exclude_user_id, limit),
        )
        return [dict(r) for r in await cur.fetchall()]


async def is_house_name_taken(house_name: str) -> bool:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT 1 FROM users WHERE LOWER(house_name) = LOWER(?) LIMIT 1;",
            (house_name.strip(),),
        )
        return (await cur.fetchone()) is not None


async def get_taken_house_names() -> set[str]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT house_name FROM users;")
        rows = await cur.fetchall()
        return {row["house_name"] for row in rows}


async def get_taken_plot_ids() -> set[str]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT plot_id FROM users WHERE plot_id IS NOT NULL AND plot_id != '';")
        rows = await cur.fetchall()
        return {row["plot_id"] for row in rows}


async def get_region_slot_counts() -> Dict[str, Dict[str, int]]:
    """Har bir hududdagi jami, band va bo'sh yerlar sonini qaytaradi."""
    taken = await get_taken_plot_ids()
    # Canonical house bilan olingan eski o'yinchilarni ham inobatga olish
    taken_houses = await get_taken_house_names()
    counts: Dict[str, Dict[str, int]] = {}
    for reg in REGIONS:
        slots = PLOTS_BY_REGION.get(reg, [])
        used = sum(
            1 for s in slots
            if s["id"] in taken or (s.get("house") and s["house"] in taken_houses)
        )
        total = len(slots)
        counts[reg] = {"total": total, "taken": used, "free": max(0, total - used)}
    return counts


async def pick_free_plot_in_region(region: str, house_name: str = "") -> Optional[str]:
    """Xonadon uchun capital plot yoki hududdagi keyingi bo'sh plot ID sini qaytaradi."""
    if house_name and house_name in PLOT_BY_HOUSE:
        return PLOT_BY_HOUSE[house_name]["id"]

    taken = await get_taken_plot_ids()
    taken_houses = await get_taken_house_names()
    slots = PLOTS_BY_REGION.get(region, [])
    # Avval oddiy (capital bo'lmagan) bo'sh joylarni berish
    for s in slots:
        if not s.get("is_capital") and s["id"] not in taken:
            return s["id"]
    for s in slots:
        if s["id"] not in taken and not (s.get("house") and s["house"] in taken_houses):
            return s["id"]
    return None


async def create_user_with_castle(
    user_id: int,
    username: Optional[str],
    lord_name: str,
    house_name: str,
    house_type: str,
    region: str,
    castle_name: str,
    alliance_id: Optional[int] = None,
) -> Tuple[bool, str]:
    bonus = get_house_bonus(house_name)
    start_gold = STARTING_GOLD
    start_army = STARTING_ARMY_POWER
    if bonus.get("bonus_key") == "starting_gold":
        start_gold = int(start_gold * (1.0 + bonus["bonus_value"]))
    if bonus.get("bonus_key") == "army_size":
        start_army = int(start_army * (1.0 + bonus["bonus_value"]))

    plot_id = await pick_free_plot_in_region(region, house_name if house_type == "canonical" else "")
    if not plot_id:
        return False, "region_full"

    now_str = utc_now_str()
    try:
        async with get_db_connection() as conn:
            await conn.execute(
                """
                INSERT INTO users (
                    user_id, username, lord_name, house_name, house_type,
                    region, castle_name, gold, influence, army_power,
                    energy, alliance_id, is_king,
                    assassins_count, spies_count, counter_intel_level,
                    builders_count, last_free_chest, shield_until, plot_id, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 1, 1, NULL, NULL, ?, ?);
                """,
                (
                    user_id, username or "", lord_name.strip(), house_name.strip(),
                    house_type, region, castle_name.strip(), start_gold,
                    STARTING_INFLUENCE, start_army, STARTING_ENERGY, alliance_id, plot_id, now_str,
                ),
            )
            await conn.execute(
                """
                INSERT INTO castles (
                    user_id, castle_level, mine_level, barracks_level,
                    assassin_guild_level, dragon_pit_level, tower_level, last_collected
                )
                VALUES (?, 1, 1, 1, 0, 0, 0, ?);
                """,
                (user_id, now_str),
            )
            await conn.commit()
        return True, "ok"
    except sqlite3.IntegrityError:
        return False, "house_or_user_exists"


async def get_all_user_ids() -> List[int]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT user_id FROM users;")
        return [int(row["user_id"]) for row in await cur.fetchall()]


async def regenerate_all_energy() -> int:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "UPDATE users SET energy = MIN(?, energy + ?) WHERE energy < ?;",
            (MAX_ENERGY, ENERGY_REGEN_PER_HOUR, MAX_ENERGY),
        )
        await conn.commit()
        return cur.rowcount or 0


# ============================================================
# ALLIANCES CRUD & TRIBUTE
# ============================================================
async def get_alliances() -> List[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT a.*,
                   COUNT(u.user_id) AS member_count,
                   COALESCE(SUM(u.army_power), 0) AS army_sum,
                   COALESCE((
                       SELECT SUM(d.power)
                       FROM dragons d
                       JOIN users du ON du.user_id = d.user_id
                       WHERE du.alliance_id = a.id AND d.is_alive = 1
                   ), 0) AS dragon_sum,
                   l.lord_name AS leader_name
            FROM alliances a
            LEFT JOIN users u ON u.alliance_id = a.id
            LEFT JOIN users l ON l.user_id = a.leader_id
            GROUP BY a.id
            ORDER BY a.is_default DESC, (army_sum + dragon_sum) DESC, a.id ASC;
            """
        )
        rows = []
        for r in await cur.fetchall():
            d = dict(r)
            d["total_power"] = int(d["army_sum"]) + int(d["dragon_sum"])
            rows.append(d)
        return rows


async def get_default_alliances() -> List[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM alliances WHERE is_default = 1 ORDER BY id ASC;")
        return [dict(r) for r in await cur.fetchall()]


async def get_alliance_by_id(alliance_id: int) -> Optional[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM alliances WHERE id = ?;", (alliance_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def set_user_alliance(user_id: int, alliance_id: Optional[int]) -> bool:
    async with get_db_connection() as conn:
        cur = await conn.execute("UPDATE users SET alliance_id = ? WHERE user_id = ?;", (alliance_id, user_id))
        await conn.commit()
        return (cur.rowcount or 0) > 0


async def is_alliance_name_taken(name: str) -> bool:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT 1 FROM alliances WHERE LOWER(name) = LOWER(?) LIMIT 1;",
            (name.strip(),),
        )
        return (await cur.fetchone()) is not None


async def create_alliance_paid_cash(leader_id: int, name: str) -> Tuple[bool, str, Optional[int]]:
    """Karta orqali to'lov tasdiqlanganda oltin yechmasdan ittifoq yaratish."""
    clean = name.strip()
    if len(clean) < 3 or len(clean) > 40:
        return False, "Ittifoq nomi 3 tadan 40 tagacha belgi bo'lishi kerak.", None
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT 1 FROM alliances WHERE LOWER(name) = LOWER(?) LIMIT 1;",
            (clean,),
        )
        if await cur.fetchone():
            return False, "Bu nomdagi ittifoq allaqachon mavjud!", None
        cur = await conn.execute(
            "INSERT INTO alliances (name, leader_id, is_default) VALUES (?, ?, 0);",
            (clean, leader_id),
        )
        new_id = int(cur.lastrowid)
        await conn.execute(
            "UPDATE users SET alliance_id = ? WHERE user_id = ?;",
            (new_id, leader_id),
        )
        await conn.commit()
        return True, f"🎉 <b>{clean}</b> ittifoqi yaratildi!", new_id


async def create_alliance(leader_id: int, name: str) -> Tuple[bool, str, Optional[int]]:
    clean = name.strip()
    if len(clean) < 3 or len(clean) > 40:
        return False, "Ittifoq nomi 3 tadan 40 tagacha belgi bo'lishi kerak.", None

    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT gold FROM users WHERE user_id = ?;", (leader_id,))
        user = await cur.fetchone()
        if not user:
            return False, "Foydalanuvchi topilmadi.", None
        if int(user["gold"]) < CREATE_ALLIANCE_COST:
            shortfall = CREATE_ALLIANCE_COST - int(user["gold"])
            return (
                False,
                f"Oltin yetarli emas! Kerak: {CREATE_ALLIANCE_COST:,} 🪙, sizda: {int(user['gold']):,} 🪙 (yana {shortfall:,} 🪙 kerak).",
                None,
            )
        cur = await conn.execute("SELECT 1 FROM alliances WHERE LOWER(name) = LOWER(?) LIMIT 1;", (clean,))
        if await cur.fetchone():
            return False, "Bu nomdagi ittifoq allaqachon mavjud!", None

        cur = await conn.execute("INSERT INTO alliances (name, leader_id, is_default) VALUES (?, ?, 0);", (clean, leader_id))
        new_id = cur.lastrowid
        await conn.execute(
            "UPDATE users SET gold = gold - ?, alliance_id = ? WHERE user_id = ?;",
            (CREATE_ALLIANCE_COST, new_id, leader_id),
        )
        await conn.commit()
        return True, f"🎉 <b>{clean}</b> ittifoqi yaratildi! Siz uning Lideriga aylandingiz.", int(new_id)


async def get_alliance_members(alliance_id: int, exclude_user_id: int = 0) -> List[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT user_id, lord_name, house_name, gold, army_power, influence FROM users WHERE alliance_id = ? AND user_id != ? ORDER BY influence DESC;",
            (alliance_id, exclude_user_id),
        )
        return [dict(r) for r in await cur.fetchall()]


async def send_alliance_tribute(sender_id: int, recipient_id: int, amount: int) -> Tuple[bool, str]:
    if amount <= 0:
        return False, "Summa musbat bo'lishi kerak."
    if sender_id == recipient_id:
        return False, "O'zingizga oltin yubora olmaysiz."
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT gold, alliance_id, lord_name FROM users WHERE user_id = ?;", (sender_id,))
        sender = await cur.fetchone()
        cur = await conn.execute("SELECT alliance_id, lord_name FROM users WHERE user_id = ?;", (recipient_id,))
        recipient = await cur.fetchone()
        if not sender or not recipient:
            return False, "O'yinchi topilmadi."
        if not sender["alliance_id"] or sender["alliance_id"] != recipient["alliance_id"]:
            return False, "Faqat bir ittifoqdagi lordga yordam yuborishingiz mumkin!"
        if int(sender["gold"]) < amount:
            return False, f"Oltin yetarli emas! Sizda: {int(sender['gold']):,} 🪙."
        await conn.execute("UPDATE users SET gold = gold - ? WHERE user_id = ?;", (amount, sender_id))
        await conn.execute("UPDATE users SET gold = gold + ? WHERE user_id = ?;", (amount, recipient_id))
        await conn.commit()
        return True, f"✅ Lord {recipient['lord_name']} ga {amount:,} 🪙 yordam yuborildi!"


# ============================================================
# CASTLE, BUILD TIMERS, BUILDERS & TROOP RECRUITMENT
# ============================================================
async def get_castle(user_id: int) -> Optional[Dict[str, Any]]:
    await process_finished_upgrades(user_id)
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM castles WHERE user_id = ?;", (user_id,))
        row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        d["keep_level"] = int(d.get("castle_level") or 1)
        d["assassin_level"] = int(d.get("assassin_guild_level") or 0)
        d["tower_level"] = int(d.get("tower_level") or 0)
        return d


def calculate_pending_gold(
    mine_level: int,
    last_collected_str: str | None,
    house_name: str = "",
) -> Tuple[int, int, int]:
    income_per_hour = get_mine_income_per_hour(mine_level, house_name)
    last_dt = parse_utc(last_collected_str)
    now_dt = datetime.now(timezone.utc)
    elapsed_seconds = max(0.0, (now_dt - last_dt).total_seconds())
    capped_seconds = min(elapsed_seconds, MINE_MAX_ACCUMULATION_HOURS * 3600)
    elapsed_minutes = int(elapsed_seconds // 60)
    pending_gold = int((capped_seconds / 3600.0) * income_per_hour)
    return pending_gold, elapsed_minutes, income_per_hour


async def collect_castle_gold(user_id: int) -> Tuple[bool, int, int, str]:
    await process_finished_upgrades(user_id)
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, u.house_name, c.mine_level, c.last_collected
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, 0, 0, "Foydalanuvchi yoki qal'a topilmadi."

        pending_gold, elapsed_minutes, income_per_hour = calculate_pending_gold(
            row["mine_level"], row["last_collected"], row["house_name"]
        )
        if pending_gold <= 0:
            return (
                False, 0, row["gold"],
                f"Hozircha yig'ish uchun oltin yetarli emas. Soatlik: {income_per_hour} 🪙 ({elapsed_minutes} daq).",
            )

        now_str = utc_now_str()
        await conn.execute("UPDATE users SET gold = gold + ? WHERE user_id = ?;", (pending_gold, user_id))
        await conn.execute("UPDATE castles SET last_collected = ? WHERE user_id = ?;", (now_str, user_id))
        await _increment_daily_quest_conn(conn, user_id, "tax_collector", 1)
        await conn.commit()
        return True, pending_gold, int(row["gold"]) + pending_gold, f"+{pending_gold:,} 🪙 soliq va kon daromadi yig'ildi!"


async def buy_second_builder(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT gold, builders_count FROM users WHERE user_id = ?;", (user_id,))
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi."
        if int(row["builders_count"] or 1) >= 2:
            return False, "Sizda allaqachon 2 ta quruvchi mavjud!"
        if int(row["gold"]) < SECOND_BUILDER_COST:
            return False, f"Oltin yetarli emas! Kerak: {SECOND_BUILDER_COST:,} 🪙, sizda: {int(row['gold']):,} 🪙."

        await conn.execute(
            "UPDATE users SET gold = gold - ?, builders_count = 2 WHERE user_id = ?;",
            (SECOND_BUILDER_COST, user_id),
        )
        await conn.commit()
        return True, f"🔨 2-quruvchi ochildi! Endi bir vaqtda 2 ta bino qura olasiz. (-{SECOND_BUILDER_COST:,} 🪙)"


async def start_building_upgrade(user_id: int, building_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    """Timerli qurilish/upgrade boshlaydi (keep_level va builders_count cheklovlari bilan)."""
    await process_finished_upgrades(user_id)
    bkey = normalize_building_key(building_key)
    if bkey not in BUILDINGS_CONFIG:
        return False, "Noma'lum bino turi.", {}

    cfg = BUILDINGS_CONFIG[bkey]
    field = cfg["field"]

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, u.house_name, u.builders_count, c.*
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Qal'a ma'lumotlari topilmadi.", {}

        current_lvl = int(row[field] or 0)
        keep_lvl = int(row["castle_level"] or 1)
        builders_count = int(row["builders_count"] or 1)

        if current_lvl >= MAX_BUILDING_LEVEL:
            return False, f"{cfg['name']} allaqachon maksimal darajada (Lvl {MAX_BUILDING_LEVEL})!", {}

        target_lvl = current_lvl + 1
        if bkey != "keep" and target_lvl > keep_lvl:
            return False, f"⚠️ Avval Asosiy Qal'ani (Keep) Lvl {target_lvl} ga ko'taring!", {}

        cur_up = await conn.execute("SELECT * FROM active_upgrades WHERE user_id = ?;", (user_id,))
        active = await cur_up.fetchall()
        if any(normalize_building_key(a["building_type"]) == bkey for a in active):
            return False, f"{cfg['name']} allaqachon qurilmoqda!", {}
        if len(active) >= builders_count:
            return False, f"🔨 Barcha quruvchilar band ({len(active)}/{builders_count})! Tezlating yoki 2-quruvchini oching.", {}

        cost = get_upgrade_cost(bkey, current_lvl, row["house_name"])
        if int(row["gold"]) < cost:
            return False, f"Oltin yetarli emas! Kerak: {cost:,} 🪙, sizda: {int(row['gold']):,} 🪙.", {}

        duration = get_upgrade_time_seconds(bkey, current_lvl)
        now_dt = datetime.now(timezone.utc)
        finish_dt = now_dt + timedelta(seconds=duration)

        await conn.execute("UPDATE users SET gold = gold - ? WHERE user_id = ?;", (cost, user_id))
        await conn.execute(
            """
            INSERT INTO active_upgrades (user_id, building_type, target_level, started_at, finish_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (user_id, bkey, target_lvl, now_dt.replace(microsecond=0).isoformat(), finish_dt.replace(microsecond=0).isoformat()),
        )
        await conn.commit()

        return (
            True,
            f"🔨 {cfg['name']} Lvl {target_lvl} qurilishi boshlandi! (-{cost:,} 🪙)",
            {"building_type": bkey, "target_level": target_lvl, "duration_seconds": duration, "cost": cost},
        )


async def finish_upgrade_instant(user_id: int, building_key: str) -> Tuple[bool, str]:
    await process_finished_upgrades(user_id)
    bkey = normalize_building_key(building_key)
    cfg = BUILDINGS_CONFIG.get(bkey)
    if not cfg:
        return False, "Noto'g'ri bino turi."

    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT * FROM active_upgrades WHERE user_id = ? AND building_type = ? LIMIT 1;",
            (user_id, bkey),
        )
        up = await cur.fetchone()
        if not up:
            return False, "Bu bino hozir qurilmayapti."

        cur_u = await conn.execute("SELECT gold FROM users WHERE user_id = ?;", (user_id,))
        u = await cur_u.fetchone()
        if not u:
            return False, "Foydalanuvchi topilmadi."

        rem = max(0.0, (parse_utc(up["finish_at"]) - datetime.now(timezone.utc)).total_seconds())
        cost = get_instant_finish_cost(rem)
        if int(u["gold"]) < cost:
            return False, f"Tezlashtirish uchun oltin yetarli emas! Kerak: {cost:,} 🪙, sizda: {int(u['gold']):,} 🪙."

        target_lvl = int(up["target_level"])
        inf_gain = int(cfg["influence_gain"])
        field = cfg["field"]
        await conn.execute(f"UPDATE castles SET {field} = MAX({field}, ?) WHERE user_id = ?;", (target_lvl, user_id))
        await conn.execute(
            "UPDATE users SET gold = gold - ?, influence = influence + ? WHERE user_id = ?;",
            (cost, inf_gain, user_id),
        )
        await conn.execute("DELETE FROM active_upgrades WHERE id = ?;", (up["id"],))
        await conn.commit()
        return True, f"⚡ {cfg['name']} Lvl {target_lvl} darhol yakunlandi! (-{cost:,} 🪙, +{inf_gain} ⭐)"


async def upgrade_building(user_id: int, building_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    """Telegram bot uchun darhol upgrade (eski interfeys bilan moslik, lekin balans qoidalariga amal qiladi)."""
    ok, msg, meta = await start_building_upgrade(user_id, building_key)
    return ok, msg, meta


async def recruit_troops_manual(user_id: int, troop_type: str, count: int) -> Tuple[bool, str, Dict[str, Any]]:
    """Qo'shinni donalab yollash (aniq narx, energiya va Kazarma limiti bilan)."""
    tpl = TROOP_TYPES.get(troop_type)
    if not tpl:
        return False, "Noto'g'ri qo'shin turi.", {}
    if count <= 0:
        return False, "Askar soni 1 dan katta bo'lishi kerak.", {}

    need_gold = count * int(tpl["gold_cost"])
    power_gain = count * int(tpl["power"])
    need_energy = math.ceil(count / int(tpl["energy_divisor"]))

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, u.energy, u.army_power, c.barracks_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi.", {}

        limit = get_barracks_army_limit(int(row["barracks_level"] or 1))
        cur_army = int(row["army_power"])
        cur_gold = int(row["gold"])
        cur_energy = int(row["energy"])
        remaining_cap = max(0, limit - cur_army)

        errors = []
        if cur_gold < need_gold:
            errors.append(
                f"💰 Oltin yetarli emas: kerak <b>{need_gold:,}</b>, sizda <b>{cur_gold:,}</b> "
                f"(yana <b>{need_gold - cur_gold:,} 🪙</b> kerak)"
            )
        if cur_energy < need_energy:
            errors.append(
                f"⚡ Energiya yetarli emas: kerak <b>{need_energy}</b>, sizda <b>{cur_energy}</b> "
                f"(yana <b>{need_energy - cur_energy} ⚡</b> kerak)"
            )
        if cur_army + power_gain > limit:
            errors.append(
                f"🏰 Kazarmada joy yetarli emas: kerak <b>+{power_gain:,}</b>, bo'sh joy <b>{remaining_cap:,}</b> "
                f"(Jami limit: {limit:,})"
            )

        if errors:
            return False, "❌ <b>Qo'shin yollash imkonsiz:</b>\n" + "\n".join(errors), {}

        new_army = cur_army + power_gain
        await conn.execute(
            "UPDATE users SET gold = gold - ?, energy = energy - ?, army_power = ? WHERE user_id = ?;",
            (need_gold, need_energy, new_army, user_id),
        )
        await _increment_daily_quest_conn(conn, user_id, "commander", count)
        await conn.commit()

        msg = (
            f"✅ <b>{count:,} ta {tpl['name']}</b> muvaffaqiyatli yollandi!\n"
            f"💰 Sarflandi: <b>{need_gold:,} Oltin</b> | ⚡ Sarflandi: <b>{need_energy} Energiya</b>\n"
            f"⚔️ Qo'shilgan kuch: <b>+{power_gain:,}</b> (Jami qo'shin kuchi: {new_army:,}/{limit:,})"
        )
        return True, msg, {"count": count, "gold": need_gold, "energy": need_energy, "power_gain": power_gain, "new_army": new_army}


async def recruit_troops(user_id: int, pack_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    mapping = {
        "small": ("infantry", 100),
        "medium": ("archer", 100),
        "large": ("cavalry", 50),
    }
    troop_type, count = mapping.get(pack_key, ("infantry", 100))
    return await recruit_troops_manual(user_id, troop_type, count)


# ============================================================
# ASSASSINS & ESPIONAGE
# ============================================================
async def hire_spy(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT u.gold, c.assassin_guild_level FROM users u JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
            (user_id,),
        )
        row = await cur.fetchone()
        if not row or int(row["assassin_guild_level"]) < 1:
            return False, "Avval Assasinlar Boshpanasini quring (500 🪙)!"
        if int(row["gold"]) < SPY_HIRE_COST:
            return False, f"Oltin yetarli emas! Kerak: {SPY_HIRE_COST:,} 🪙."
        await conn.execute("UPDATE users SET gold = gold - ?, spies_count = spies_count + 1 WHERE user_id = ?;", (SPY_HIRE_COST, user_id))
        await conn.commit()
        return True, f"🕵️ +1 Josus yollandi! (-{SPY_HIRE_COST:,} 🪙)"


async def hire_assassin(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT u.gold, c.assassin_guild_level FROM users u JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
            (user_id,),
        )
        row = await cur.fetchone()
        if not row or int(row["assassin_guild_level"]) < 1:
            return False, "Avval Assasinlar Boshpanasini quring (500 🪙)!"
        if int(row["gold"]) < ASSASSIN_HIRE_COST:
            return False, f"Oltin yetarli emas! Kerak: {ASSASSIN_HIRE_COST:,} 🪙."
        await conn.execute("UPDATE users SET gold = gold - ?, assassins_count = assassins_count + 1 WHERE user_id = ?;", (ASSASSIN_HIRE_COST, user_id))
        await conn.commit()
        return True, f"🗡️ +1 Maxfiy Qotil (Assasin) yollandi! (-{ASSASSIN_HIRE_COST:,} 🪙)"


async def upgrade_counter_intel(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT gold, counter_intel_level FROM users WHERE user_id = ?;", (user_id,))
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi."
        lvl = int(row["counter_intel_level"] or 1)
        if lvl >= 15:
            return False, "Qarshi razvedka maksimal darajada (Lvl 15)!"
        cost = get_counter_intel_cost(lvl)
        if int(row["gold"]) < cost:
            return False, f"Oltin yetarli emas! Kerak: {cost:,} 🪙, sizda: {int(row['gold']):,} 🪙."
        await conn.execute("UPDATE users SET gold = gold - ?, counter_intel_level = counter_intel_level + 1 WHERE user_id = ?;", (cost, user_id))
        await conn.commit()
        return True, f"🛡️ Qarshi Razvedka Lvl {lvl + 1} ga ko'tarildi! (-{cost:,} 🪙)"


async def perform_spy_mission(attacker_id: int, target_id: int) -> Dict[str, Any]:
    if attacker_id == target_id:
        return {"ok": False, "reason": "O'zingizga josus yubora olmaysiz."}
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT u.*, c.assassin_guild_level FROM users u JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
            (attacker_id,),
        )
        att = await cur.fetchone()
        cur = await conn.execute(
            """
            SELECT u.*, a.name AS alliance_name,
                   COALESCE((SELECT COUNT(*) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragons_count,
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragon_power
            FROM users u LEFT JOIN alliances a ON a.id = u.alliance_id WHERE u.user_id = ?;
            """,
            (target_id,),
        )
        tgt = await cur.fetchone()
        if not att or not tgt:
            return {"ok": False, "reason": "Lord topilmadi."}
        if int(att["assassin_guild_level"]) < 1:
            return {"ok": False, "reason": "Avval Assasinlar Boshpanasini quring!"}
        if int(att["spies_count"] or 0) < 1:
            return {"ok": False, "reason": "Sizda bo'sh josus yo'q! Avval josus yollang (200 🪙)."}
        if int(att["energy"]) < SPY_ENERGY_COST:
            return {"ok": False, "reason": f"Energiya yetarli emas! Kerak: {SPY_ENERGY_COST} ⚡."}

        guild_lvl = int(att["assassin_guild_level"])
        ci_lvl = int(tgt["counter_intel_level"] or 1)
        chance = 50 + (guild_lvl * 8) - (ci_lvl * 7)
        if get_house_bonus(att["house_name"]).get("bonus_key") == "spy_accuracy":
            chance += 15
        if get_house_bonus(tgt["house_name"]).get("bonus_key") == "assassin_defense":
            chance -= 20
        chance = max(10, min(95, chance))
        success = random.randint(1, 100) <= chance
        now_str = utc_now_str()

        if success:
            await conn.execute("UPDATE users SET energy = energy - ? WHERE user_id = ?;", (SPY_ENERGY_COST, attacker_id))
            details = f"gold={tgt['gold']}, army={tgt['army_power']}, dragons={tgt['dragons_count']}"
        else:
            await conn.execute(
                "UPDATE users SET energy = energy - ?, spies_count = MAX(0, spies_count - 1) WHERE user_id = ?;",
                (SPY_ENERGY_COST, attacker_id),
            )
            details = "Josus qo'lga tushdi."

        await _increment_daily_quest_conn(conn, attacker_id, "shadow_hunter", 1)
        await conn.execute(
            "INSERT INTO espionage_logs (attacker_id, target_id, action_type, success, details, created_at) VALUES (?, ?, 'spy', ?, ?, ?);",
            (attacker_id, target_id, 1 if success else 0, details, now_str),
        )
        await conn.commit()
        return {"ok": True, "success": success, "chance": chance, "attacker_house": att["house_name"], "attacker_name": att["lord_name"], "target": dict(tgt)}


async def perform_assassination(attacker_id: int, target_id: int, mission_type: str) -> Dict[str, Any]:
    if mission_type not in ("steal_gold", "kill_commander", "wound_dragon"):
        return {"ok": False, "reason": "Noto'g'ri suiqasd turi."}
    if attacker_id == target_id:
        return {"ok": False, "reason": "O'zingizga suiqasd uyushtira olmaysiz."}

    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT u.*, c.assassin_guild_level FROM users u JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
            (attacker_id,),
        )
        att = await cur.fetchone()
        cur = await conn.execute("SELECT * FROM users WHERE user_id = ?;", (target_id,))
        tgt = await cur.fetchone()
        if not att or not tgt:
            return {"ok": False, "reason": "Lord topilmadi."}
        if int(att["assassin_guild_level"]) < 1:
            return {"ok": False, "reason": "Avval Assasinlar Boshpanasini quring!"}
        if int(att["assassins_count"] or 0) < 1:
            return {"ok": False, "reason": "Sizda bo'sh Assasin yo'q! Avval qotil yollang (500 🪙)."}
        if int(att["energy"]) < ASSASSINATION_ENERGY_COST:
            return {"ok": False, "reason": f"Energiya yetarli emas! Kerak: {ASSASSINATION_ENERGY_COST} ⚡."}

        guild_lvl = int(att["assassin_guild_level"])
        ci_lvl = int(tgt["counter_intel_level"] or 1)
        # Suiqasd bonusi: +4% har bir daraja
        chance = 45 + (guild_lvl * 4) - (ci_lvl * 7)
        if get_house_bonus(tgt["house_name"]).get("bonus_key") == "assassin_defense":
            chance -= 20
        chance = max(10, min(90, chance))
        success = random.randint(1, 100) <= chance
        now_str = utc_now_str()

        await conn.execute(
            "UPDATE users SET assassins_count = MAX(0, assassins_count - 1), energy = energy - ? WHERE user_id = ?;",
            (ASSASSINATION_ENERGY_COST, attacker_id),
        )
        await _increment_daily_quest_conn(conn, attacker_id, "shadow_hunter", 1)

        if success:
            if mission_type == "steal_gold":
                pct = random.uniform(0.15, 0.25)
                stolen = max(0, int(int(tgt["gold"]) * pct))
                await conn.execute("UPDATE users SET gold = MAX(0, gold - ?) WHERE user_id = ?;", (stolen, target_id))
                await conn.execute("UPDATE users SET gold = gold + ? WHERE user_id = ?;", (stolen, attacker_id))
                outcome_text = f"💰 Xazinadan <b>{stolen:,} 🪙</b> ({int(pct * 100)}%) o'g'irlandi!"
            elif mission_type == "kill_commander":
                loss = max(1, int(int(tgt["army_power"]) * 0.15))
                await conn.execute("UPDATE users SET army_power = MAX(50, army_power - ?) WHERE user_id = ?;", (loss, target_id))
                outcome_text = f"⚔️ Raqib sarkardasi yo'q qilindi! Qo'shin kuchi <b>-{loss:,}</b> (-15%) kamaydi."
            else:
                cur_d = await conn.execute(
                    "SELECT id, dragon_name FROM dragons WHERE user_id = ? AND is_alive = 1 ORDER BY power DESC LIMIT 1;",
                    (target_id,),
                )
                d_row = await cur_d.fetchone()
                if d_row:
                    await conn.execute("UPDATE dragons SET wounded_next_battle = 1 WHERE id = ?;", (d_row["id"],))
                    outcome_text = f"🐉 <b>{d_row['dragon_name']}</b> yaralandi (keyingi jangda kuchi -30%)."
                else:
                    outcome_text = "Raqibda hozircha ajdarho yo'q edi."
        else:
            outcome_text = "Assasin qo'lga tushib halok bo'ldi!"

        await conn.execute(
            "INSERT INTO espionage_logs (attacker_id, target_id, action_type, success, details, created_at) VALUES (?, ?, 'assassinate', ?, ?, ?);",
            (attacker_id, target_id, 1 if success else 0, f"{mission_type}: {outcome_text}", now_str),
        )
        await conn.commit()
        return {
            "ok": True, "success": success, "chance": chance, "mission_type": mission_type,
            "outcome_text": outcome_text, "attacker_house": att["house_name"], "attacker_name": att["lord_name"], "target": dict(tgt),
        }


# ============================================================
# DRAGONS & PAYMENTS CRUD
# ============================================================
async def get_user_dragons(user_id: int) -> List[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT * FROM dragons WHERE user_id = ? AND is_alive = 1 ORDER BY power DESC, id ASC;",
            (user_id,),
        )
        return [dict(r) for r in await cur.fetchall()]


async def buy_gold_dragon(user_id: int, dragon_code: str) -> Tuple[bool, str]:
    tpl = DRAGON_BY_CODE.get(dragon_code)
    if not tpl or tpl["tier"] != "gold":
        return False, "Bu ajdarho oltin do'konida sotilmaydi."
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT u.gold, c.dragon_pit_level FROM users u JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi."
        if int(row["dragon_pit_level"]) < 1:
            return False, "Avval qal'angizda Ajdarho Inini quring (1,000 🪙)!"
        price = int(tpl["price_gold"])
        if int(row["gold"]) < price:
            return False, f"Oltin yetarli emas! Kerak: {price:,} 🪙, sizda: {int(row['gold']):,} 🪙."
        now_str = utc_now_str()
        await conn.execute("UPDATE users SET gold = gold - ? WHERE user_id = ?;", (price, user_id))
        await conn.execute(
            "INSERT INTO dragons (user_id, dragon_code, dragon_name, tier, power, level, is_alive, wounded_next_battle, created_at) VALUES (?, ?, ?, 'gold', ?, 1, 1, 0, ?);",
            (user_id, tpl["code"], tpl["name"], tpl["power"], now_str),
        )
        await conn.commit()
        return True, f"🔥 Tabriklaymiz! {tpl['emoji']} {tpl['name']} (+{tpl['power']:,} kuch) endi sizniki!"


async def level_up_dragon(user_id: int, dragon_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM dragons WHERE id = ? AND user_id = ? AND is_alive = 1;", (dragon_id, user_id))
        d = await cur.fetchone()
        if not d:
            return False, "Ajdarho topilmadi."
        cur_u = await conn.execute("SELECT gold FROM users WHERE user_id = ?;", (user_id,))
        u = await cur_u.fetchone()
        if not u:
            return False, "Foydalanuvchi topilmadi."
        lvl = int(d["level"])
        if lvl >= 15:
            return False, f"{d['dragon_name']} maksimal darajada (Lvl 15)!"
        cost = get_dragon_level_up_cost(lvl)
        if int(u["gold"]) < cost:
            return False, f"Oltin yetarli emas! Kerak: {cost:,} 🪙, sizda: {int(u['gold']):,} 🪙."
        power_gain = max(100, int(int(d["power"]) * DRAGON_LEVEL_UP_POWER_BONUS))
        await conn.execute("UPDATE users SET gold = gold - ? WHERE user_id = ?;", (cost, user_id))
        await conn.execute("UPDATE dragons SET level = level + 1, power = power + ? WHERE id = ?;", (power_gain, dragon_id))
        await conn.commit()
        return True, f"🔥 {d['dragon_name']} Lvl {lvl + 1} ga ko'tarildi! (+{power_gain:,} kuch, -{cost:,} 🪙)"


async def is_receipt_duplicate(file_unique_id: str) -> bool:
    if not file_unique_id:
        return False
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT 1 FROM payments WHERE file_unique_id = ? LIMIT 1;",
            (file_unique_id,),
        )
        return (await cur.fetchone()) is not None


async def create_payment(
    user_id: int,
    dragon_code: str,
    amount_uzs: int,
    receipt_file_id: str,
    file_unique_id: str = "",
    payment_type: str = "dragon",
    item_payload: str = "",
) -> Tuple[Optional[int], str]:
    now_str = utc_now_str()
    try:
        async with get_db_connection() as conn:
            cur = await conn.execute(
                """
                INSERT INTO payments (
                    user_id, dragon_code, amount_uzs, receipt_file_id,
                    file_unique_id, payment_type, item_payload, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?);
                """,
                (
                    user_id,
                    dragon_code,
                    amount_uzs,
                    receipt_file_id,
                    file_unique_id or None,
                    payment_type,
                    item_payload or dragon_code,
                    now_str,
                ),
            )
            await conn.commit()
            return int(cur.lastrowid), "ok"
    except sqlite3.IntegrityError:
        return None, "duplicate"


async def resolve_payment(payment_id: int, approve: bool) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM payments WHERE id = ?;", (payment_id,))
        pay = await cur.fetchone()
        if not pay:
            return False, "To'lov topilmadi.", None
        if pay["status"] != "pending":
            return False, f"Bu to'lov allaqachon ko'rib chiqilgan ({pay['status']}).", dict(pay)

        pay_dict = dict(pay)
        p_type = pay_dict.get("payment_type") or "dragon"
        payload = pay_dict.get("item_payload") or pay_dict.get("dragon_code") or ""

        new_status = "approved" if approve else "rejected"
        if approve and p_type == "alliance":
            # Yangi ittifoq yaratish (karta orqali to'langan)
            cur_a = await conn.execute(
                "SELECT 1 FROM alliances WHERE LOWER(name) = LOWER(?) LIMIT 1;",
                (payload.strip(),),
            )
            if await cur_a.fetchone():
                return False, f"«{payload}» nomli ittifoq allaqachon mavjud!", pay_dict
            cur_ins = await conn.execute(
                "INSERT INTO alliances (name, leader_id, is_default) VALUES (?, ?, 0);",
                (payload.strip(), int(pay_dict["user_id"])),
            )
            new_ally_id = int(cur_ins.lastrowid)
            await conn.execute(
                "UPDATE users SET alliance_id = ? WHERE user_id = ?;",
                (new_ally_id, int(pay_dict["user_id"])),
            )
            pay_dict["alliance_id"] = new_ally_id
            pay_dict["alliance_name"] = payload.strip()
        elif approve and p_type == "dragon":
            dragon_tpl = DRAGON_BY_CODE.get(pay_dict["dragon_code"])
            if dragon_tpl:
                now_str = utc_now_str()
                await conn.execute(
                    "INSERT INTO dragons (user_id, dragon_code, dragon_name, tier, power, level, is_alive, wounded_next_battle, created_at) VALUES (?, ?, ?, 'premium', ?, 1, 1, 0, ?);",
                    (pay_dict["user_id"], dragon_tpl["code"], dragon_tpl["name"], dragon_tpl["power"], now_str),
                )
                await conn.execute(
                    "UPDATE castles SET dragon_pit_level = MAX(1, dragon_pit_level) WHERE user_id = ?;",
                    (pay_dict["user_id"],),
                )
                pay_dict["dragon_name"] = dragon_tpl["name"]
            else:
                pay_dict["dragon_name"] = pay_dict["dragon_code"]

        await conn.execute("UPDATE payments SET status = ? WHERE id = ?;", (new_status, payment_id))
        await conn.commit()
        pay_dict["status"] = new_status
        pay_dict["payment_type"] = p_type
        return True, new_status, pay_dict


# ============================================================
# THRONE & BATTLE REPLAY
# ============================================================
async def get_throne_state() -> Dict[str, Any]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT t.*,
                   u.lord_name AS holder_lord_name,
                   u.house_name AS holder_house_name,
                   u.army_power AS holder_army_power,
                   u.region AS holder_region,
                   u.alliance_id AS holder_alliance_id,
                   c.castle_level AS holder_castle_level,
                   c.tower_level AS holder_tower_level,
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = t.holder_id AND d.is_alive = 1), 0) AS holder_dragon_power
            FROM throne_state t
            LEFT JOIN users u ON u.user_id = t.holder_id
            LEFT JOIN castles c ON c.user_id = t.holder_id
            WHERE t.id = 1;
            """
        )
        row = await cur.fetchone()
        return dict(row) if row else {}


async def _calc_dragon_battle_power(conn, user_id: int, house_name: str, pit_level: int = 0, consume_wound: bool = False) -> int:
    cur = await conn.execute("SELECT id, power, wounded_next_battle FROM dragons WHERE user_id = ? AND is_alive = 1;", (user_id,))
    rows = await cur.fetchall()
    total = 0
    wounded_ids = []
    for r in rows:
        p = int(r["power"])
        if r["wounded_next_battle"]:
            p = int(p * 0.70)
            wounded_ids.append(r["id"])
        total += p
    if pit_level > 0:
        total = int(total * (1.0 + pit_level * 0.05))
    bonus = get_house_bonus(house_name)
    if bonus.get("bonus_key") == "dragon_power":
        total = int(total * (1.0 + bonus["bonus_value"]))
    if consume_wound and wounded_ids:
        placeholders = ",".join("?" for _ in wounded_ids)
        await conn.execute(f"UPDATE dragons SET wounded_next_battle = 0 WHERE id IN ({placeholders});", tuple(wounded_ids))
    return total


def compute_effective_defense(total_power: int, castle_level: int, tower_level: int, house_name: str) -> int:
    level_mult = 1.0 + max(0, castle_level - 1) * 0.05
    bonus = get_house_bonus(house_name)
    house_mult = 1.0 + (bonus["bonus_value"] if bonus.get("bonus_key") == "castle_defense" else 0.0)
    tower_flat = max(0, tower_level) * 250
    return max(500, int((total_power + tower_flat) * level_mult * house_mult))


def compute_effective_attack(total_power: int, house_name: str) -> int:
    bonus = get_house_bonus(house_name)
    house_mult = 1.0 + (bonus["bonus_value"] if bonus.get("bonus_key") == "army_attack" else 0.0)
    return max(1, int(total_power * house_mult))


async def attack_throne(attacker_id: int) -> Dict[str, Any]:
    await process_finished_upgrades(attacker_id)
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM throne_state WHERE id = 1;")
        throne = await cur.fetchone()
        if not throne:
            return {"ok": False, "reason": "Taxt holati topilmadi."}

        cur = await conn.execute(
            "SELECT u.*, c.dragon_pit_level FROM users u JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
            (attacker_id,),
        )
        attacker = await cur.fetchone()
        if not attacker:
            return {"ok": False, "reason": "Foydalanuvchi topilmadi."}

        holder_id = throne["holder_id"]
        if holder_id == attacker_id:
            return {"ok": False, "reason": "Temir Taxt allaqachon sizning qo'lingizda, Hazratim!"}
        if int(attacker["energy"]) < THRONE_ATTACK_ENERGY_COST:
            return {"ok": False, "reason": f"Yurish uchun energiya yetarli emas! Kerak: {THRONE_ATTACK_ENERGY_COST} ⚡, sizda: {int(attacker['energy'])} ⚡."}
        att_army = int(attacker["army_power"])
        if att_army < 100:
            return {"ok": False, "reason": "Taxtga yurish uchun kamida 100 qo'shin kuchi kerak!"}

        holder = None
        def_dragon_power = 0
        if holder_id is not None:
            cur = await conn.execute(
                "SELECT u.*, c.castle_level, c.tower_level, c.dragon_pit_level FROM users u LEFT JOIN castles c ON c.user_id = u.user_id WHERE u.user_id = ?;",
                (holder_id,),
            )
            holder = await cur.fetchone()
            if holder and attacker["alliance_id"] and holder["alliance_id"] and int(attacker["alliance_id"]) == int(holder["alliance_id"]):
                return {"ok": False, "reason": "🤝 Siz o'z ittifoqdoshingizga hujum qila olmaysiz!"}

        att_dragon_power = await _calc_dragon_battle_power(
            conn, attacker_id, attacker["house_name"], int(attacker["dragon_pit_level"] or 0), consume_wound=True
        )
        attacker_eff = compute_effective_attack(att_army + att_dragon_power, attacker["house_name"])
        attacker_roll = int(attacker_eff * random.uniform(0.92, 1.08))

        if holder is None:
            defender_label = "Qirollik Gvardiyasi (NPC)"
            defender_eff = int(throne["npc_defense"])
            defender_roll = int(defender_eff * random.uniform(0.95, 1.05))
            holder_id = None
        else:
            def_dragon_power = await _calc_dragon_battle_power(
                conn, holder_id, holder["house_name"], int(holder["dragon_pit_level"] or 0), consume_wound=True
            )
            defender_label = f"Lord {holder['lord_name']} ({holder['house_name']})"
            defender_eff = compute_effective_defense(
                int(holder["army_power"]) + def_dragon_power,
                int(holder["castle_level"] or 1),
                int(holder["tower_level"] or 0),
                holder["house_name"],
            )
            defender_roll = int(defender_eff * random.uniform(0.93, 1.07))

        won = attacker_roll > defender_roll
        if won:
            att_loss = int(att_army * random.uniform(0.10, 0.22))
            def_loss = int((holder["army_power"] if holder else defender_eff) * 0.25)
            now_str = utc_now_str()
            if holder_id is not None:
                await conn.execute("UPDATE users SET is_king = 0, army_power = MAX(50, army_power - ?) WHERE user_id = ?;", (def_loss, holder_id))
            await conn.execute(
                "UPDATE users SET is_king = 1, energy = energy - ?, army_power = MAX(50, army_power - ?), influence = influence + ? WHERE user_id = ?;",
                (THRONE_ATTACK_ENERGY_COST, att_loss, THRONE_CAPTURE_INFLUENCE, attacker_id),
            )
            await conn.execute("UPDATE throne_state SET holder_id = ?, captured_at = ? WHERE id = 1;", (attacker_id, now_str))
        else:
            att_loss = int(att_army * random.uniform(0.20, 0.35))
            def_loss = int(defender_eff * 0.08)
            await conn.execute("UPDATE users SET energy = energy - ?, army_power = MAX(50, army_power - ?) WHERE user_id = ?;", (THRONE_ATTACK_ENERGY_COST, att_loss, attacker_id))
            if holder_id is None:
                new_npc = max(1500, int(throne["npc_defense"]) - def_loss)
                await conn.execute("UPDATE throne_state SET npc_defense = ? WHERE id = 1;", (new_npc,))
            else:
                await conn.execute("UPDATE users SET army_power = MAX(50, army_power - ?) WHERE user_id = ?;", (def_loss, holder_id))

        await conn.commit()

        # 3 raundlik jonli Battle Replay ma'lumotlari
        replay = {
            "attacker_name": f"Lord {attacker['lord_name']}",
            "attacker_house": attacker["house_name"],
            "attacker_has_dragon": att_dragon_power > 0,
            "attacker_dragon_power": att_dragon_power,
            "defender_name": defender_label,
            "defender_has_dragon": def_dragon_power > 0,
            "defender_dragon_power": def_dragon_power,
            "won": won,
            "att_end_hp": 58 if won else 0,
            "def_end_hp": 0 if won else 42,
            "rounds": [
                {"num": 1, "title": "🏹 Kamonchilar Hujumi", "log": "Ikki tomondan olovli o'qlar osmonni yorib o'tdi!"},
                {"num": 2, "title": "⚔️ Piyoda va Otliqlar To'qnashuvi", "log": "Markazda qilichlar jarangi va otliqlar zarbasi boshlandi!"},
                {
                    "num": 3,
                    "title": "🐉 Ajdarholar Olovi",
                    "log": (
                        "Ajdarho soyasi maydon uzra uchib, dushman qatorlarini olovga ko'mdi!"
                        if (att_dragon_power > 0 or def_dragon_power > 0)
                        else "So'nggi hal qiluvchi shiddatli hujum!"
                    ),
                },
            ],
        }

        return {
            "ok": True, "won": won, "attacker_eff": attacker_roll, "defender_eff": defender_roll,
            "attacker_loss": att_loss, "defender_loss": def_loss, "old_holder_id": holder_id,
            "defender_label": defender_label, "attacker_name": attacker["lord_name"],
            "attacker_house": attacker["house_name"],
            "influence_gain": THRONE_CAPTURE_INFLUENCE if won else 0,
            "attacker_dragon_power": att_dragon_power,
            "replay": replay,
        }


async def get_season_ranking(limit: int = 20) -> Dict[str, Any]:
    throne = await get_throne_state()
    holder_id = throne.get("holder_id")
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.user_id, u.lord_name, u.house_name, u.castle_name, u.region,
                   u.influence, u.army_power, u.gold, u.is_king,
                   a.name AS alliance_name,
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragon_power
            FROM users u
            LEFT JOIN alliances a ON a.id = u.alliance_id;
            """
        )
        rows = []
        for r in await cur.fetchall():
            d = dict(r)
            total_power = int(d["army_power"]) + int(d["dragon_power"])
            d["total_power"] = total_power
            d["rating_score"] = total_power + int(d["influence"]) + (int(d["gold"]) // 50)
            rows.append(d)

    # Agar taxt bo'sh bo'lsa: hammasi rating_score bo'yicha saralanadi
    # Agar taxt egallangan bo'lsa: 1-o'rin Taxt egasi, qolganlari rating_score bo'yicha
    if holder_id is None:
        rows.sort(key=lambda x: (x["rating_score"], x["influence"], x["total_power"]), reverse=True)
        first = rows[0] if len(rows) >= 1 else None
        second = rows[1] if len(rows) >= 2 else None
        third = rows[2] if len(rows) >= 3 else None
    else:
        king = next((r for r in rows if r["user_id"] == holder_id), None)
        others = [r for r in rows if r["user_id"] != holder_id]
        others.sort(key=lambda x: (x["rating_score"], x["influence"], x["total_power"]), reverse=True)
        rows = ([king] if king else []) + others
        first = king
        second = others[0] if len(others) >= 1 else None
        third = others[1] if len(others) >= 2 else None

    return {
        "throne": throne,
        "first": first,
        "second": second,
        "third": third,
        "top_list": rows[:limit],
    }


async def get_webapp_state(user_id: int = 0) -> Dict[str, Any]:
    if user_id > 0:
        await process_finished_upgrades(user_id)

    user = await get_user(user_id) if user_id > 0 else None
    castle = await get_castle(user_id) if user_id > 0 and user else None
    my_dragons = await get_user_dragons(user_id) if user_id > 0 and user else []
    active_upgrades = await get_active_upgrades(user_id) if user_id > 0 and user else []
    quests = await get_daily_quests(user_id) if user_id > 0 and user else []
    chests = await get_chest_status(user_id) if user_id > 0 and user else None
    alliances = await get_alliances()
    ranking = await get_season_ranking(limit=20)
    throne = ranking["throne"]

    castle_info = None
    if user and castle:
        pending_gold, elapsed_minutes, income_per_hour = calculate_pending_gold(
            int(castle["mine_level"]), castle["last_collected"], user["house_name"]
        )
        barracks_lvl = int(castle["barracks_level"] or 1)
        castle_info = {
            **castle,
            "pending_gold": pending_gold,
            "elapsed_minutes": elapsed_minutes,
            "income_per_hour": income_per_hour,
            "army_limit": get_barracks_army_limit(barracks_lvl),
            "upgrade_costs": {
                k: get_upgrade_cost(k, int(castle[cfg["field"]] or 0), user["house_name"])
                for k, cfg in BUILDINGS_CONFIG.items()
            },
            "upgrade_times": {
                k: get_upgrade_time_seconds(k, int(castle[cfg["field"]] or 0))
                for k, cfg in BUILDINGS_CONFIG.items()
            },
            "active_upgrades": active_upgrades,
            "builders_count": int(user.get("builders_count") or 1),
            "second_builder_cost": SECOND_BUILDER_COST,
            "counter_intel_cost": get_counter_intel_cost(int(user.get("counter_intel_level") or 1)),
            "troop_types": TROOP_TYPES,
        }

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.user_id, u.lord_name, u.house_name, u.castle_name, u.region,
                   u.army_power, u.influence, u.is_king, u.plot_id,
                   a.name AS alliance_name,
                   COALESCE((SELECT COUNT(*) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragons_count,
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragon_power
            FROM users u
            LEFT JOIN alliances a ON a.id = u.alliance_id
            ORDER BY u.is_king DESC, u.influence DESC
            LIMIT 100;
            """
        )
        raw_players = [dict(r) for r in await cur.fetchall()]

    region_buckets: Dict[str, int] = {}
    castles_list = []
    owner_by_plot: Dict[str, Dict[str, Any]] = {}
    owner_by_house: Dict[str, Dict[str, Any]] = {}
    for p in raw_players:
        reg = p["region"] or "Crownlands"
        cname = p["castle_name"] or ""
        pid = p.get("plot_id") or ""
        if pid and pid in PLOT_BY_ID:
            slot = PLOT_BY_ID[pid]
            x_val, y_val = float(slot["x"]), float(slot["y"])
        elif cname in CASTLE_COORDS:
            base = CASTLE_COORDS[cname]
            x_val, y_val = float(base["x"]), float(base["y"])
        else:
            base = REGION_COORDS.get(reg, {"x": 50, "y": 45})
            idx = region_buckets.get(reg, 0)
            region_buckets[reg] = idx + 1
            x_val = max(8.0, min(92.0, float(base["x"]) + (((idx % 3) - 1) * 4.5 if idx > 0 else 0)))
            y_val = max(8.0, min(92.0, float(base["y"]) + (((idx // 3) % 3) * 4.0 if idx > 0 else 0)))
        c_obj = {
            "user_id": p["user_id"], "lord_name": p["lord_name"], "house_name": p["house_name"],
            "castle_name": cname, "region": reg, "alliance_name": p["alliance_name"] or "Betaraf",
            "total_power": int(p["army_power"]) + int(p["dragon_power"]),
            "dragons_count": int(p["dragons_count"]), "influence": int(p["influence"]),
            "is_king": bool(p["is_king"]), "plot_id": pid, "x": round(x_val, 1), "y": round(y_val, 1),
        }
        castles_list.append(c_obj)
        if pid:
            owner_by_plot[pid] = c_obj
        owner_by_house[p["house_name"]] = c_obj

    provinces = []
    for s in PROVINCE_SLOTS:
        owner = owner_by_plot.get(s["id"]) or (owner_by_house.get(s["house"]) if s.get("house") else None)
        provinces.append({
            "id": s["id"],
            "region": s["region"],
            "name": s["name"],
            "x": s["x"],
            "y": s["y"],
            "is_capital": bool(s.get("is_capital")),
            "house": s.get("house"),
            "is_taken": owner is not None,
            "owner": owner,
        })

    return {
        "user": user,
        "castle": castle_info,
        "my_dragons": my_dragons,
        "daily_quests": quests,
        "chests": chests,
        "alliances": alliances,
        "throne": {
            "holder_id": throne.get("holder_id"),
            "holder_lord_name": throne.get("holder_lord_name"),
            "holder_house_name": throne.get("holder_house_name"),
            "npc_defense": throne.get("npc_defense", 5000),
            "season_number": throne.get("season_number", 1),
            "season_end_date": throne.get("season_end_date"),
        },
        "payment_card": {"number": PAYMENT_CARD_NUMBER, "holder": PAYMENT_CARD_HOLDER},
        "castles": castles_list,
        "provinces": provinces,
        "ranking": {
            "first": ranking["first"], "second": ranking["second"],
            "third": ranking["third"], "top_list": ranking["top_list"],
        },
    }
