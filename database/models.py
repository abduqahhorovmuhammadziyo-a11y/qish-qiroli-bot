from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import random
import sqlite3

from config import (
    ASSASSIN_HIRE_COST,
    ASSASSINATION_ENERGY_COST,
    BUILDINGS_CONFIG,
    CASTLE_COORDS,
    CREATE_ALLIANCE_COST,
    DRAGON_BY_CODE,
    DRAGON_LEVEL_UP_POWER_BONUS,
    ENERGY_REGEN_PER_HOUR,
    MAX_BUILDING_LEVEL,
    MAX_ENERGY,
    PAYMENT_CARD_HOLDER,
    PAYMENT_CARD_NUMBER,
    RECRUIT_PACKS,
    REGION_COORDS,
    SPY_ENERGY_COST,
    SPY_HIRE_COST,
    STARTING_ARMY_POWER,
    STARTING_ENERGY,
    STARTING_GOLD,
    STARTING_INFLUENCE,
    THRONE_ATTACK_ENERGY_COST,
    THRONE_CAPTURE_INFLUENCE,
    get_counter_intel_cost,
    get_dragon_level_up_cost,
    get_house_bonus,
    get_mine_income_per_hour,
    get_recruit_army_gain,
    get_recruit_cost,
    get_upgrade_cost,
)
from database.db import get_db_connection, parse_utc, utc_now_str


# ============================================================
# USERS CRUD
# ============================================================
async def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    """Foydalanuvchini ittifoq nomi va ajdarholar kuchi bilan birga olish."""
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
        data["total_power"] = int(data["army_power"]) + int(data["dragon_power_total"])
        return data


async def get_target_lords(exclude_user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
    """Josuslik/suiqasd/yordam uchun boshqa lordlar ro'yxati."""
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
                    shield_until, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 1, NULL, ?);
                """,
                (
                    user_id,
                    username or "",
                    lord_name.strip(),
                    house_name.strip(),
                    house_type,
                    region,
                    castle_name.strip(),
                    start_gold,
                    STARTING_INFLUENCE,
                    start_army,
                    STARTING_ENERGY,
                    alliance_id,
                    now_str,
                ),
            )
            await conn.execute(
                """
                INSERT INTO castles (
                    user_id, castle_level, mine_level, barracks_level,
                    assassin_guild_level, dragon_pit_level, last_collected
                )
                VALUES (?, 1, 1, 1, 0, 0, ?);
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
        rows = await cur.fetchall()
        return [int(row["user_id"]) for row in rows]


async def regenerate_all_energy() -> int:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            UPDATE users
            SET energy = MIN(?, energy + ?)
            WHERE energy < ?;
            """,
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
        cur = await conn.execute(
            "SELECT * FROM alliances WHERE is_default = 1 ORDER BY id ASC;"
        )
        return [dict(r) for r in await cur.fetchall()]


async def get_alliance_by_id(alliance_id: int) -> Optional[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM alliances WHERE id = ?;", (alliance_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def set_user_alliance(user_id: int, alliance_id: Optional[int]) -> bool:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "UPDATE users SET alliance_id = ? WHERE user_id = ?;",
            (alliance_id, user_id),
        )
        await conn.commit()
        return (cur.rowcount or 0) > 0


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
            return (
                False,
                f"Oltin yetarli emas! Kerak: {CREATE_ALLIANCE_COST:,} 🪙, sizda: {int(user['gold']):,} 🪙.",
                None,
            )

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
            """
            SELECT user_id, lord_name, house_name, gold, army_power, influence
            FROM users
            WHERE alliance_id = ? AND user_id != ?
            ORDER BY influence DESC;
            """,
            (alliance_id, exclude_user_id),
        )
        return [dict(r) for r in await cur.fetchall()]


async def send_alliance_tribute(sender_id: int, recipient_id: int, amount: int) -> Tuple[bool, str]:
    if amount <= 0:
        return False, "Summa musbat bo'lishi kerak."
    if sender_id == recipient_id:
        return False, "O'zingizga oltin yubora olmaysiz."

    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT gold, alliance_id, lord_name FROM users WHERE user_id = ?;",
            (sender_id,),
        )
        sender = await cur.fetchone()
        cur = await conn.execute(
            "SELECT alliance_id, lord_name FROM users WHERE user_id = ?;",
            (recipient_id,),
        )
        recipient = await cur.fetchone()

        if not sender or not recipient:
            return False, "O'yinchi topilmadi."
        if not sender["alliance_id"] or sender["alliance_id"] != recipient["alliance_id"]:
            return False, "Faqat bir ittifoqdagi lordga yordam yuborishingiz mumkin!"
        if int(sender["gold"]) < amount:
            return False, f"Oltin yetarli emas! Sizda: {int(sender['gold']):,} 🪙."

        await conn.execute(
            "UPDATE users SET gold = gold - ? WHERE user_id = ?;",
            (amount, sender_id),
        )
        await conn.execute(
            "UPDATE users SET gold = gold + ? WHERE user_id = ?;",
            (amount, recipient_id),
        )
        await conn.commit()
        return True, f"✅ Lord {recipient['lord_name']} ga {amount:,} 🪙 yordam yuborildi!"


# ============================================================
# CASTLE CRUD & MECHANICS
# ============================================================
async def get_castle(user_id: int) -> Optional[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM castles WHERE user_id = ?;", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


def calculate_pending_gold(
    mine_level: int,
    last_collected_str: str | None,
    house_name: str = "",
) -> Tuple[int, int, int]:
    income_per_hour = get_mine_income_per_hour(mine_level, house_name)
    last_dt = parse_utc(last_collected_str)
    now_dt = datetime.now(timezone.utc)
    elapsed_seconds = max(0.0, (now_dt - last_dt).total_seconds())
    capped_seconds = min(elapsed_seconds, 24 * 3600)
    elapsed_minutes = int(elapsed_seconds // 60)
    pending_gold = int((capped_seconds / 3600.0) * income_per_hour)
    return pending_gold, elapsed_minutes, income_per_hour


async def collect_castle_gold(user_id: int) -> Tuple[bool, int, int, str]:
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
                False,
                0,
                row["gold"],
                f"Hozircha yig'ish uchun oltin yetarli emas. Soatlik daromad: {income_per_hour} 🪙 "
                f"(o'tgan vaqt: {elapsed_minutes} daqiqa).",
            )

        now_str = utc_now_str()
        await conn.execute("UPDATE users SET gold = gold + ? WHERE user_id = ?;", (pending_gold, user_id))
        await conn.execute("UPDATE castles SET last_collected = ? WHERE user_id = ?;", (now_str, user_id))
        await conn.commit()
        return True, pending_gold, int(row["gold"]) + pending_gold, f"+{pending_gold} 🪙 soliq va kon daromadi yig'ildi!"


async def upgrade_building(user_id: int, building_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    if building_key not in BUILDINGS_CONFIG:
        return False, "Noma'lum bino turi.", {}

    cfg = BUILDINGS_CONFIG[building_key]
    field_name = cfg["field"]
    allowed_fields = {
        "castle_level",
        "mine_level",
        "barracks_level",
        "assassin_guild_level",
        "dragon_pit_level",
    }
    if field_name not in allowed_fields:
        return False, "Noto'g'ri maydon nomi.", {}

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, u.influence, u.house_name, c.*
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Qal'a ma'lumotlari topilmadi.", {}

        current_level = int(row[field_name])
        if current_level >= MAX_BUILDING_LEVEL:
            return False, f"{cfg['name']} allaqachon maksimal darajada (Lvl {MAX_BUILDING_LEVEL})!", {}

        cost = get_upgrade_cost(building_key, current_level, row["house_name"])
        if int(row["gold"]) < cost:
            return False, f"Oltin yetarli emas! Kerak: {cost:,} 🪙, sizda: {int(row['gold']):,} 🪙.", {}

        new_level = current_level + 1
        inf_gain = int(cfg["influence_gain"])

        await conn.execute(f"UPDATE castles SET {field_name} = ? WHERE user_id = ?;", (new_level, user_id))
        await conn.execute(
            "UPDATE users SET gold = gold - ?, influence = influence + ? WHERE user_id = ?;",
            (cost, inf_gain, user_id),
        )
        await conn.commit()
        return (
            True,
            f"{cfg['name']} Lvl {new_level} darajasiga ko'tarildi! (-{cost:,} 🪙, +{inf_gain} ⭐ obro')",
            {"new_level": new_level, "cost": cost, "influence_gain": inf_gain},
        )


async def recruit_troops(user_id: int, pack_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    if pack_key not in RECRUIT_PACKS:
        return False, "Noto'g'ri qo'shin paketi.", {}

    pack = RECRUIT_PACKS[pack_key]
    energy_cost = int(pack["energy"])

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, u.energy, u.army_power, u.house_name, c.barracks_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi.", {}

        cost_gold = get_recruit_cost(pack_key, int(row["barracks_level"]))
        army_gain = get_recruit_army_gain(pack_key, int(row["barracks_level"]), row["house_name"])

        if int(row["gold"]) < cost_gold:
            return False, f"Oltin yetarli emas! Kerak: {cost_gold:,} 🪙, sizda: {int(row['gold']):,} 🪙.", {}
        if int(row["energy"]) < energy_cost:
            return False, f"Energiya yetarli emas! Kerak: {energy_cost} ⚡, sizda: {int(row['energy'])} ⚡.", {}

        await conn.execute(
            """
            UPDATE users
            SET gold = gold - ?, energy = energy - ?, army_power = army_power + ?
            WHERE user_id = ?;
            """,
            (cost_gold, energy_cost, army_gain, user_id),
        )
        await conn.commit()
        return (
            True,
            f"⚔️ +{army_gain:,} qo'shin kuchi yollandi! (-{cost_gold:,} 🪙, -{energy_cost} ⚡)",
            {"army_gain": army_gain, "cost_gold": cost_gold},
        )


# ============================================================
# ASSASSINS & ESPIONAGE
# ============================================================
async def hire_spy(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, c.assassin_guild_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row or int(row["assassin_guild_level"]) < 1:
            return False, "Avval Assasinlar Gildiyasini quring (500 🪙)!"
        if int(row["gold"]) < SPY_HIRE_COST:
            return False, f"Oltin yetarli emas! Kerak: {SPY_HIRE_COST:,} 🪙."

        await conn.execute(
            "UPDATE users SET gold = gold - ?, spies_count = spies_count + 1 WHERE user_id = ?;",
            (SPY_HIRE_COST, user_id),
        )
        await conn.commit()
        return True, f"🕵️ +1 Josus yollandi! (-{SPY_HIRE_COST:,} 🪙)"


async def hire_assassin(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, c.assassin_guild_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row or int(row["assassin_guild_level"]) < 1:
            return False, "Avval Assasinlar Gildiyasini quring (500 🪙)!"
        if int(row["gold"]) < ASSASSIN_HIRE_COST:
            return False, f"Oltin yetarli emas! Kerak: {ASSASSIN_HIRE_COST:,} 🪙."

        await conn.execute(
            "UPDATE users SET gold = gold - ?, assassins_count = assassins_count + 1 WHERE user_id = ?;",
            (ASSASSIN_HIRE_COST, user_id),
        )
        await conn.commit()
        return True, f"🗡️ +1 Maxfiy Qotil (Assasin) yollandi! (-{ASSASSIN_HIRE_COST:,} 🪙)"


async def upgrade_counter_intel(user_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT gold, counter_intel_level FROM users WHERE user_id = ?;",
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi."

        lvl = int(row["counter_intel_level"] or 1)
        if lvl >= 15:
            return False, "Qarshi razvedka maksimal darajada (Lvl 15)!"

        cost = get_counter_intel_cost(lvl)
        if int(row["gold"]) < cost:
            return False, f"Oltin yetarli emas! Kerak: {cost:,} 🪙, sizda: {int(row['gold']):,} 🪙."

        await conn.execute(
            "UPDATE users SET gold = gold - ?, counter_intel_level = counter_intel_level + 1 WHERE user_id = ?;",
            (cost, user_id),
        )
        await conn.commit()
        return True, f"🛡️ Qarshi Razvedka Lvl {lvl + 1} ga ko'tarildi! (-{cost:,} 🪙)"


async def perform_spy_mission(attacker_id: int, target_id: int) -> Dict[str, Any]:
    if attacker_id == target_id:
        return {"ok": False, "reason": "O'zingizga josus yubora olmaysiz."}

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.*, c.assassin_guild_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (attacker_id,),
        )
        att = await cur.fetchone()

        cur = await conn.execute(
            """
            SELECT u.*, a.name AS alliance_name,
                   COALESCE((SELECT COUNT(*) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragons_count,
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = u.user_id AND d.is_alive = 1), 0) AS dragon_power
            FROM users u
            LEFT JOIN alliances a ON a.id = u.alliance_id
            WHERE u.user_id = ?;
            """,
            (target_id,),
        )
        tgt = await cur.fetchone()

        if not att or not tgt:
            return {"ok": False, "reason": "Lord topilmadi."}
        if int(att["assassin_guild_level"]) < 1:
            return {"ok": False, "reason": "Avval Assasinlar Gildiyasini quring!"}
        if int(att["spies_count"] or 0) < 1:
            return {"ok": False, "reason": "Sizda bo'sh josus yo'q! Avval josus yollang (200 🪙)."}
        if int(att["energy"]) < SPY_ENERGY_COST:
            return {"ok": False, "reason": f"Energiya yetarli emas! Kerak: {SPY_ENERGY_COST} ⚡."}

        guild_lvl = int(att["assassin_guild_level"])
        ci_lvl = int(tgt["counter_intel_level"] or 1)
        chance = 50 + (guild_lvl * 8) - (ci_lvl * 7)

        att_bonus = get_house_bonus(att["house_name"])
        if att_bonus.get("bonus_key") == "spy_accuracy":
            chance += 15
        tgt_bonus = get_house_bonus(tgt["house_name"])
        if tgt_bonus.get("bonus_key") == "assassin_defense":
            chance -= 20

        chance = max(10, min(95, chance))
        roll = random.randint(1, 100)
        success = roll <= chance
        now_str = utc_now_str()

        if success:
            await conn.execute(
                "UPDATE users SET energy = energy - ? WHERE user_id = ?;",
                (SPY_ENERGY_COST, attacker_id),
            )
            details = (
                f"gold={tgt['gold']}, army={tgt['army_power']}, "
                f"dragons={tgt['dragons_count']}, alliance={tgt['alliance_name'] or 'Betaraf'}"
            )
        else:
            await conn.execute(
                "UPDATE users SET energy = energy - ?, spies_count = MAX(0, spies_count - 1) WHERE user_id = ?;",
                (SPY_ENERGY_COST, attacker_id),
            )
            details = "Josus qo'lga tushdi."

        await conn.execute(
            """
            INSERT INTO espionage_logs (attacker_id, target_id, action_type, success, details, created_at)
            VALUES (?, ?, 'spy', ?, ?, ?);
            """,
            (attacker_id, target_id, 1 if success else 0, details, now_str),
        )
        await conn.commit()

        return {
            "ok": True,
            "success": success,
            "chance": chance,
            "attacker_house": att["house_name"],
            "attacker_name": att["lord_name"],
            "target": dict(tgt),
        }


async def perform_assassination(
    attacker_id: int,
    target_id: int,
    mission_type: str,
) -> Dict[str, Any]:
    """
    mission_type: 'steal_gold' | 'kill_commander' | 'wound_dragon'
    """
    if mission_type not in ("steal_gold", "kill_commander", "wound_dragon"):
        return {"ok": False, "reason": "Noto'g'ri suiqasd turi."}
    if attacker_id == target_id:
        return {"ok": False, "reason": "O'zingizga suiqasd uyushtira olmaysiz."}

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.*, c.assassin_guild_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (attacker_id,),
        )
        att = await cur.fetchone()
        cur = await conn.execute("SELECT * FROM users WHERE user_id = ?;", (target_id,))
        tgt = await cur.fetchone()

        if not att or not tgt:
            return {"ok": False, "reason": "Lord topilmadi."}
        if int(att["assassin_guild_level"]) < 1:
            return {"ok": False, "reason": "Avval Assasinlar Gildiyasini quring!"}
        if int(att["assassins_count"] or 0) < 1:
            return {"ok": False, "reason": "Sizda bo'sh Assasin yo'q! Avval qotil yollang (500 🪙)."}
        if int(att["energy"]) < ASSASSINATION_ENERGY_COST:
            return {"ok": False, "reason": f"Energiya yetarli emas! Kerak: {ASSASSINATION_ENERGY_COST} ⚡."}

        guild_lvl = int(att["assassin_guild_level"])
        ci_lvl = int(tgt["counter_intel_level"] or 1)
        chance = 45 + (guild_lvl * 8) - (ci_lvl * 7)

        tgt_bonus = get_house_bonus(tgt["house_name"])
        if tgt_bonus.get("bonus_key") == "assassin_defense":
            chance -= 20

        chance = max(10, min(90, chance))
        success = random.randint(1, 100) <= chance
        now_str = utc_now_str()

        # Har qanday holatda 1 ta Assasin va 30 Energiya sarflanadi
        await conn.execute(
            """
            UPDATE users
            SET assassins_count = MAX(0, assassins_count - 1),
                energy = energy - ?
            WHERE user_id = ?;
            """,
            (ASSASSINATION_ENERGY_COST, attacker_id),
        )

        outcome_text = ""
        if success:
            if mission_type == "steal_gold":
                pct = random.uniform(0.15, 0.25)
                stolen = max(0, int(int(tgt["gold"]) * pct))
                await conn.execute("UPDATE users SET gold = MAX(0, gold - ?) WHERE user_id = ?;", (stolen, target_id))
                await conn.execute("UPDATE users SET gold = gold + ? WHERE user_id = ?;", (stolen, attacker_id))
                outcome_text = f"💰 Xazinadan <b>{stolen:,} 🪙</b> ({int(pct * 100)}%) o'g'irlandi!"
            elif mission_type == "kill_commander":
                loss = max(1, int(int(tgt["army_power"]) * 0.15))
                await conn.execute(
                    "UPDATE users SET army_power = MAX(50, army_power - ?) WHERE user_id = ?;",
                    (loss, target_id),
                )
                outcome_text = f"⚔️ Raqib sarkardasi yo'q qilindi! Qo'shin kuchi <b>-{loss:,}</b> (-15%) kamaydi."
            elif mission_type == "wound_dragon":
                cur_d = await conn.execute(
                    "SELECT id, dragon_name FROM dragons WHERE user_id = ? AND is_alive = 1 ORDER BY power DESC LIMIT 1;",
                    (target_id,),
                )
                d_row = await cur_d.fetchone()
                if d_row:
                    await conn.execute(
                        "UPDATE dragons SET wounded_next_battle = 1 WHERE id = ?;",
                        (d_row["id"],),
                    )
                    outcome_text = (
                        f"🐉 Ajdarho boqchisiga suiqasd muvaffaqiyatli! "
                        f"<b>{d_row['dragon_name']}</b> yaralandi (keyingi jangda kuchi -30%)."
                    )
                else:
                    outcome_text = "Raqibda hozircha ajdarho yo'q edi, ammo g'aznaga zarar yetkazildi."
        else:
            outcome_text = "Assasin qo'lga tushib halok bo'ldi!"

        await conn.execute(
            """
            INSERT INTO espionage_logs (attacker_id, target_id, action_type, success, details, created_at)
            VALUES (?, ?, 'assassinate', ?, ?, ?);
            """,
            (attacker_id, target_id, 1 if success else 0, f"{mission_type}: {outcome_text}", now_str),
        )
        await conn.commit()

        return {
            "ok": True,
            "success": success,
            "chance": chance,
            "mission_type": mission_type,
            "outcome_text": outcome_text,
            "attacker_house": att["house_name"],
            "attacker_name": att["lord_name"],
            "target": dict(tgt),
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


async def add_dragon_to_user(user_id: int, dragon_code: str) -> Optional[Dict[str, Any]]:
    tpl = DRAGON_BY_CODE.get(dragon_code)
    if not tpl:
        return None
    now_str = utc_now_str()
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            INSERT INTO dragons (user_id, dragon_code, dragon_name, tier, power, level, is_alive, wounded_next_battle, created_at)
            VALUES (?, ?, ?, ?, ?, 1, 1, 0, ?);
            """,
            (user_id, tpl["code"], tpl["name"], tpl["tier"], tpl["power"], now_str),
        )
        new_id = cur.lastrowid
        await conn.commit()
        cur = await conn.execute("SELECT * FROM dragons WHERE id = ?;", (new_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def buy_gold_dragon(user_id: int, dragon_code: str) -> Tuple[bool, str]:
    tpl = DRAGON_BY_CODE.get(dragon_code)
    if not tpl or tpl["tier"] != "gold":
        return False, "Bu ajdarho oltin do'konida sotilmaydi."

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.gold, c.dragon_pit_level
            FROM users u
            JOIN castles c ON c.user_id = u.user_id
            WHERE u.user_id = ?;
            """,
            (user_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False, "Foydalanuvchi topilmadi."
        if int(row["dragon_pit_level"]) < 1:
            return False, "Avval qal'angizda Ajdarho Inini quring (800 🪙)!"

        price = int(tpl["price_gold"])
        if int(row["gold"]) < price:
            return False, f"Oltin yetarli emas! Kerak: {price:,} 🪙, sizda: {int(row['gold']):,} 🪙."

        now_str = utc_now_str()
        await conn.execute("UPDATE users SET gold = gold - ? WHERE user_id = ?;", (price, user_id))
        await conn.execute(
            """
            INSERT INTO dragons (user_id, dragon_code, dragon_name, tier, power, level, is_alive, wounded_next_battle, created_at)
            VALUES (?, ?, ?, 'gold', ?, 1, 1, 0, ?);
            """,
            (user_id, tpl["code"], tpl["name"], tpl["power"], now_str),
        )
        await conn.commit()
        return True, f"🔥 Tabriklaymiz! {tpl['emoji']} {tpl['name']} (+{tpl['power']:,} kuch) endi sizniki!"


async def level_up_dragon(user_id: int, dragon_id: int) -> Tuple[bool, str]:
    async with get_db_connection() as conn:
        cur = await conn.execute(
            "SELECT * FROM dragons WHERE id = ? AND user_id = ? AND is_alive = 1;",
            (dragon_id, user_id),
        )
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
        await conn.execute(
            "UPDATE dragons SET level = level + 1, power = power + ? WHERE id = ?;",
            (power_gain, dragon_id),
        )
        await conn.commit()
        return True, f"🔥 {d['dragon_name']} Lvl {lvl + 1} ga ko'tarildi! (+{power_gain:,} kuch, -{cost:,} 🪙)"


async def create_payment(
    user_id: int,
    dragon_code: str,
    amount_uzs: int,
    receipt_file_id: str,
) -> int:
    now_str = utc_now_str()
    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            INSERT INTO payments (user_id, dragon_code, amount_uzs, receipt_file_id, status, created_at)
            VALUES (?, ?, ?, ?, 'pending', ?);
            """,
            (user_id, dragon_code, amount_uzs, receipt_file_id, now_str),
        )
        await conn.commit()
        return int(cur.lastrowid)


async def get_payment(payment_id: int) -> Optional[Dict[str, Any]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM payments WHERE id = ?;", (payment_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def resolve_payment(payment_id: int, approve: bool) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM payments WHERE id = ?;", (payment_id,))
        pay = await cur.fetchone()
        if not pay:
            return False, "To'lov topilmadi.", None
        if pay["status"] != "pending":
            return False, f"Bu to'lov allaqachon ko'rib chiqilgan ({pay['status']}).", dict(pay)

        new_status = "approved" if approve else "rejected"
        await conn.execute("UPDATE payments SET status = ? WHERE id = ?;", (new_status, payment_id))

        dragon_tpl = DRAGON_BY_CODE.get(pay["dragon_code"])
        if approve and dragon_tpl:
            now_str = utc_now_str()
            await conn.execute(
                """
                INSERT INTO dragons (user_id, dragon_code, dragon_name, tier, power, level, is_alive, wounded_next_battle, created_at)
                VALUES (?, ?, ?, 'premium', ?, 1, 1, 0, ?);
                """,
                (pay["user_id"], dragon_tpl["code"], dragon_tpl["name"], dragon_tpl["power"], now_str),
            )
            # Agar foydalanuvchida Ajdarho Ini hali ochilmagan bo'lsa, sovg'a sifatida 1-daraja ochib beriladi
            await conn.execute(
                "UPDATE castles SET dragon_pit_level = MAX(1, dragon_pit_level) WHERE user_id = ?;",
                (pay["user_id"],),
            )
        await conn.commit()
        result_pay = dict(pay)
        result_pay["status"] = new_status
        result_pay["dragon_name"] = dragon_tpl["name"] if dragon_tpl else pay["dragon_code"]
        return True, new_status, result_pay


# ============================================================
# THRONE & SEASON RANKING CRUD (DRAGON POWER + ALLY CHECK)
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
                   COALESCE((SELECT SUM(d.power) FROM dragons d WHERE d.user_id = t.holder_id AND d.is_alive = 1), 0) AS holder_dragon_power
            FROM throne_state t
            LEFT JOIN users u ON u.user_id = t.holder_id
            LEFT JOIN castles c ON c.user_id = t.holder_id
            WHERE t.id = 1;
            """
        )
        row = await cur.fetchone()
        return dict(row) if row else {}


async def _calc_dragon_battle_power(conn, user_id: int, house_name: str, consume_wound: bool = False) -> int:
    cur = await conn.execute(
        "SELECT id, power, wounded_next_battle FROM dragons WHERE user_id = ? AND is_alive = 1;",
        (user_id,),
    )
    rows = await cur.fetchall()
    total = 0
    wounded_ids = []
    for r in rows:
        p = int(r["power"])
        if r["wounded_next_battle"]:
            p = int(p * 0.70)
            wounded_ids.append(r["id"])
        total += p

    bonus = get_house_bonus(house_name)
    if bonus.get("bonus_key") == "dragon_power":
        total = int(total * (1.0 + bonus["bonus_value"]))

    if consume_wound and wounded_ids:
        placeholders = ",".join("?" for _ in wounded_ids)
        await conn.execute(
            f"UPDATE dragons SET wounded_next_battle = 0 WHERE id IN ({placeholders});",
            tuple(wounded_ids),
        )
    return total


def compute_effective_defense(total_power: int, castle_level: int, house_name: str) -> int:
    level_mult = 1.0 + max(0, castle_level - 1) * 0.05
    bonus = get_house_bonus(house_name)
    house_mult = 1.0 + (bonus["bonus_value"] if bonus.get("bonus_key") == "castle_defense" else 0.0)
    return max(500, int(total_power * level_mult * house_mult))


def compute_effective_attack(total_power: int, house_name: str) -> int:
    bonus = get_house_bonus(house_name)
    house_mult = 1.0 + (bonus["bonus_value"] if bonus.get("bonus_key") == "army_attack" else 0.0)
    return max(1, int(total_power * house_mult))


async def attack_throne(attacker_id: int) -> Dict[str, Any]:
    async with get_db_connection() as conn:
        cur = await conn.execute("SELECT * FROM throne_state WHERE id = 1;")
        throne = await cur.fetchone()
        if not throne:
            return {"ok": False, "reason": "Taxt holati topilmadi."}

        cur = await conn.execute("SELECT * FROM users WHERE user_id = ?;", (attacker_id,))
        attacker = await cur.fetchone()
        if not attacker:
            return {"ok": False, "reason": "Foydalanuvchi topilmadi."}

        holder_id = throne["holder_id"]
        if holder_id == attacker_id:
            return {"ok": False, "reason": "Temir Taxt allaqachon sizning qo'lingizda, Hazratim!"}

        if int(attacker["energy"]) < THRONE_ATTACK_ENERGY_COST:
            return {
                "ok": False,
                "reason": (
                    f"Yurish uchun energiya yetarli emas! "
                    f"Kerak: {THRONE_ATTACK_ENERGY_COST} ⚡, sizda: {int(attacker['energy'])} ⚡."
                ),
            }

        att_army = int(attacker["army_power"])
        if att_army < 100:
            return {"ok": False, "reason": "Taxtga yurish uchun kamida 100 qo'shin kuchi kerak!"}

        holder = None
        if holder_id is not None:
            cur = await conn.execute(
                """
                SELECT u.*, c.castle_level
                FROM users u
                LEFT JOIN castles c ON c.user_id = u.user_id
                WHERE u.user_id = ?;
                """,
                (holder_id,),
            )
            holder = await cur.fetchone()
            # Ittifoqdoshingizga hujum qilib bo'lmaydi!
            if (
                holder
                and attacker["alliance_id"]
                and holder["alliance_id"]
                and int(attacker["alliance_id"]) == int(holder["alliance_id"])
            ):
                return {
                    "ok": False,
                    "reason": "🤝 Siz o'z ittifoqdoshingizga hujum qila olmaysiz!",
                }

        att_dragon_power = await _calc_dragon_battle_power(
            conn, attacker_id, attacker["house_name"], consume_wound=True
        )
        attacker_total = att_army + att_dragon_power
        attacker_eff = compute_effective_attack(attacker_total, attacker["house_name"])
        attacker_roll = int(attacker_eff * random.uniform(0.92, 1.08))

        if holder is None:
            defender_label = "Qirollik Gvardiyasi (NPC)"
            defender_eff = int(throne["npc_defense"])
            defender_roll = int(defender_eff * random.uniform(0.95, 1.05))
            holder_id = None
        else:
            def_dragon_power = await _calc_dragon_battle_power(
                conn, holder_id, holder["house_name"], consume_wound=True
            )
            defender_total = int(holder["army_power"]) + def_dragon_power
            defender_label = f"Lord {holder['lord_name']} ({holder['house_name']})"
            defender_eff = compute_effective_defense(
                defender_total,
                int(holder["castle_level"] or 1),
                holder["house_name"],
            )
            defender_roll = int(defender_eff * random.uniform(0.93, 1.07))

        won = attacker_roll > defender_roll

        if won:
            att_loss = int(att_army * random.uniform(0.10, 0.22))
            def_loss = int((holder["army_power"] if holder else defender_eff) * 0.25)
            now_str = utc_now_str()

            if holder_id is not None:
                await conn.execute(
                    "UPDATE users SET is_king = 0, army_power = MAX(50, army_power - ?) WHERE user_id = ?;",
                    (def_loss, holder_id),
                )

            await conn.execute(
                """
                UPDATE users
                SET is_king = 1,
                    energy = energy - ?,
                    army_power = MAX(50, army_power - ?),
                    influence = influence + ?
                WHERE user_id = ?;
                """,
                (THRONE_ATTACK_ENERGY_COST, att_loss, THRONE_CAPTURE_INFLUENCE, attacker_id),
            )
            await conn.execute(
                "UPDATE throne_state SET holder_id = ?, captured_at = ? WHERE id = 1;",
                (attacker_id, now_str),
            )
        else:
            att_loss = int(att_army * random.uniform(0.20, 0.35))
            def_loss = int(defender_eff * 0.08)

            await conn.execute(
                "UPDATE users SET energy = energy - ?, army_power = MAX(50, army_power - ?) WHERE user_id = ?;",
                (THRONE_ATTACK_ENERGY_COST, att_loss, attacker_id),
            )

            if holder_id is None:
                new_npc = max(1500, int(throne["npc_defense"]) - def_loss)
                await conn.execute("UPDATE throne_state SET npc_defense = ? WHERE id = 1;", (new_npc,))
            else:
                await conn.execute(
                    "UPDATE users SET army_power = MAX(50, army_power - ?) WHERE user_id = ?;",
                    (def_loss, holder_id),
                )

        await conn.commit()

        return {
            "ok": True,
            "won": won,
            "attacker_eff": attacker_roll,
            "defender_eff": defender_roll,
            "attacker_loss": att_loss,
            "defender_loss": def_loss,
            "old_holder_id": holder_id,
            "defender_label": defender_label,
            "attacker_name": attacker["lord_name"],
            "attacker_house": attacker["house_name"],
            "influence_gain": THRONE_CAPTURE_INFLUENCE if won else 0,
            "attacker_dragon_power": att_dragon_power,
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
            LEFT JOIN alliances a ON a.id = u.alliance_id
            ORDER BY u.is_king DESC, u.influence DESC, (u.army_power + dragon_power) DESC
            LIMIT ?;
            """,
            (limit,),
        )
        rows = []
        for r in await cur.fetchall():
            d = dict(r)
            d["total_power"] = int(d["army_power"]) + int(d["dragon_power"])
            rows.append(d)

    king = next((r for r in rows if r["user_id"] == holder_id), None)
    others = [r for r in rows if r["user_id"] != holder_id]
    second = others[0] if len(others) >= 1 else None
    third = others[1] if len(others) >= 2 else None

    return {
        "throne": throne,
        "first": king,
        "second": second,
        "third": third,
        "top_list": rows,
    }


async def get_webapp_state(user_id: int = 0) -> Dict[str, Any]:
    """FastAPI /api/state uchun barcha ma'lumotlarni JSON-tayyor holda qaytarish."""
    user = await get_user(user_id) if user_id > 0 else None
    castle = await get_castle(user_id) if user_id > 0 and user else None
    my_dragons = await get_user_dragons(user_id) if user_id > 0 and user else []
    alliances = await get_alliances()
    ranking = await get_season_ranking(limit=20)
    throne = ranking["throne"]

    castle_info = None
    if user and castle:
        pending_gold, elapsed_minutes, income_per_hour = calculate_pending_gold(
            int(castle["mine_level"]),
            castle["last_collected"],
            user["house_name"],
        )
        castle_info = {
            **castle,
            "pending_gold": pending_gold,
            "elapsed_minutes": elapsed_minutes,
            "income_per_hour": income_per_hour,
            "upgrade_costs": {
                k: get_upgrade_cost(k, int(castle[cfg["field"]]), user["house_name"])
                for k, cfg in BUILDINGS_CONFIG.items()
            },
            "counter_intel_cost": get_counter_intel_cost(int(user.get("counter_intel_level") or 1)),
            "recruit_packs": {
                k: {
                    "gold": get_recruit_cost(k, int(castle["barracks_level"])),
                    "army": get_recruit_army_gain(k, int(castle["barracks_level"]), user["house_name"]),
                    "energy": int(v["energy"]),
                }
                for k, v in RECRUIT_PACKS.items()
            },
        }

    async with get_db_connection() as conn:
        cur = await conn.execute(
            """
            SELECT u.user_id, u.lord_name, u.house_name, u.castle_name, u.region,
                   u.army_power, u.influence, u.is_king,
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
    castles = []
    for p in raw_players:
        reg = p["region"] or "Crownlands"
        cname = p["castle_name"] or ""
        if cname in CASTLE_COORDS:
            base = CASTLE_COORDS[cname]
            x_val, y_val = float(base["x"]), float(base["y"])
        else:
            base = REGION_COORDS.get(reg, {"x": 50, "y": 45})
            idx = region_buckets.get(reg, 0)
            region_buckets[reg] = idx + 1
            offset_x = ((idx % 3) - 1) * 4.5 if idx > 0 else 0
            offset_y = ((idx // 3) % 3) * 4.0 if idx > 0 else 0
            x_val = max(8.0, min(92.0, float(base["x"]) + offset_x))
            y_val = max(8.0, min(92.0, float(base["y"]) + offset_y))

        castles.append(
            {
                "user_id": p["user_id"],
                "lord_name": p["lord_name"],
                "house_name": p["house_name"],
                "castle_name": cname,
                "region": reg,
                "alliance_name": p["alliance_name"] or "Betaraf",
                "total_power": int(p["army_power"]) + int(p["dragon_power"]),
                "dragons_count": int(p["dragons_count"]),
                "influence": int(p["influence"]),
                "is_king": bool(p["is_king"]),
                "x": round(x_val, 1),
                "y": round(y_val, 1),
            }
        )

    return {
        "user": user,
        "castle": castle_info,
        "my_dragons": my_dragons,
        "alliances": alliances,
        "throne": {
            "holder_id": throne.get("holder_id"),
            "holder_lord_name": throne.get("holder_lord_name"),
            "holder_house_name": throne.get("holder_house_name"),
            "npc_defense": throne.get("npc_defense", 5000),
            "season_number": throne.get("season_number", 1),
            "season_end_date": throne.get("season_end_date"),
        },
        "payment_card": {
            "number": PAYMENT_CARD_NUMBER,
            "holder": PAYMENT_CARD_HOLDER,
        },
        "castles": castles,
        "ranking": {
            "first": ranking["first"],
            "second": ranking["second"],
            "third": ranking["third"],
            "top_list": ranking["top_list"],
        },
    }
