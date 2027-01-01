from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from typing import AsyncIterator
import aiosqlite

from config import (
    DB_PATH,
    DEFAULT_ALLIANCES,
    INITIAL_NPC_DEFENSE,
    SEASON_DURATION_DAYS,
)


def utc_now_str() -> str:
    """UTC vaqtni SQLite uchun ISO formatda qaytaradi."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_utc(dt_str: str | None) -> datetime:
    """ISO formatdagi vaqt satrini timezone-aware datetime ga aylantiradi."""
    if not dt_str:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return datetime.now(timezone.utc)


@asynccontextmanager
async def get_db_connection() -> AsyncIterator[aiosqlite.Connection]:
    """aiosqlite ulanishini Row factory bilan ochish."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(str(DB_PATH))
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys = ON;")
    await conn.execute("PRAGMA journal_mode = DELETE;")
    await conn.execute("PRAGMA synchronous = FULL;")
    try:
        yield conn
    finally:
        await conn.close()


async def _ensure_column(
    conn: aiosqlite.Connection,
    table: str,
    column: str,
    definition: str,
) -> None:
    """Jadvalda ustun bo'lmasa, ALTER TABLE orqali xavfsiz qo'shadi."""
    cur = await conn.execute(f"PRAGMA table_info({table});")
    rows = await cur.fetchall()
    existing = {row["name"] for row in rows}
    if column not in existing:
        await conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition};")


async def init_db() -> None:
    """Barcha jadvallarni yaratish, migratsiya qilish va boshlang'ich holatni yuklash."""
    async with get_db_connection() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alliances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                leader_id INTEGER DEFAULT NULL,
                is_default BOOLEAN DEFAULT 0
            );
            """
        )

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                lord_name TEXT NOT NULL,
                house_name TEXT UNIQUE NOT NULL,
                house_type TEXT NOT NULL,
                region TEXT NOT NULL,
                castle_name TEXT NOT NULL,
                gold INTEGER DEFAULT 1000,
                influence INTEGER DEFAULT 100,
                army_power INTEGER DEFAULT 200,
                energy INTEGER DEFAULT 100,
                alliance_id INTEGER DEFAULT NULL,
                is_king BOOLEAN DEFAULT 0,
                assassins_count INTEGER DEFAULT 0,
                spies_count INTEGER DEFAULT 0,
                counter_intel_level INTEGER DEFAULT 1,
                builders_count INTEGER DEFAULT 1,
                last_free_chest TIMESTAMP DEFAULT NULL,
                shield_until TIMESTAMP DEFAULT NULL,
                created_at TIMESTAMP NOT NULL,
                FOREIGN KEY (alliance_id) REFERENCES alliances(id) ON DELETE SET NULL
            );
            """
        )

        # Mavjud bazaga yangi ustunlarni xavfsiz qo'shish
        await _ensure_column(conn, "users", "assassins_count", "INTEGER DEFAULT 0")
        await _ensure_column(conn, "users", "spies_count", "INTEGER DEFAULT 0")
        await _ensure_column(conn, "users", "counter_intel_level", "INTEGER DEFAULT 1")
        await _ensure_column(conn, "users", "builders_count", "INTEGER DEFAULT 1")
        await _ensure_column(conn, "users", "last_free_chest", "TIMESTAMP DEFAULT NULL")
        await _ensure_column(conn, "users", "shield_until", "TIMESTAMP DEFAULT NULL")
        await _ensure_column(conn, "users", "plot_id", "TEXT")
        await conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_plot_id ON users(plot_id) WHERE plot_id IS NOT NULL AND plot_id != '';"
        )

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS castles (
                user_id INTEGER PRIMARY KEY,
                castle_level INTEGER DEFAULT 1,
                mine_level INTEGER DEFAULT 1,
                barracks_level INTEGER DEFAULT 1,
                assassin_guild_level INTEGER DEFAULT 0,
                dragon_pit_level INTEGER DEFAULT 0,
                tower_level INTEGER DEFAULT 0,
                last_collected TIMESTAMP NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )
        await _ensure_column(conn, "castles", "tower_level", "INTEGER DEFAULT 0")

        # Aktiv qurilish taymerlari jadvali
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS active_upgrades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                building_type TEXT NOT NULL,
                target_level INTEGER NOT NULL,
                started_at TIMESTAMP NOT NULL,
                finish_at TIMESTAMP NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )

        # Kunlik topshiriqlar jadvali
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_quests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                quest_date TEXT NOT NULL,
                quest_code TEXT NOT NULL,
                progress INTEGER DEFAULT 0,
                target INTEGER NOT NULL,
                claimed BOOLEAN DEFAULT 0,
                UNIQUE(user_id, quest_date, quest_code),
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS throne_state (
                id INTEGER PRIMARY KEY DEFAULT 1,
                holder_id INTEGER DEFAULT NULL,
                npc_defense INTEGER DEFAULT 5000,
                captured_at TIMESTAMP DEFAULT NULL,
                season_number INTEGER DEFAULT 1,
                season_end_date TIMESTAMP NOT NULL,
                FOREIGN KEY (holder_id) REFERENCES users(user_id) ON DELETE SET NULL
            );
            """
        )

        # 2-4 bosqich: Ajdarholar jadvali
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dragons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                dragon_code TEXT NOT NULL,
                dragon_name TEXT NOT NULL,
                tier TEXT NOT NULL,
                power INTEGER NOT NULL,
                level INTEGER DEFAULT 1,
                is_alive BOOLEAN DEFAULT 1,
                wounded_next_battle BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )
        await _ensure_column(conn, "dragons", "wounded_next_battle", "BOOLEAN DEFAULT 0")
        await _ensure_column(conn, "dragons", "created_at", "TIMESTAMP DEFAULT NULL")

        # 2-4 bosqich: Karta orqali to'lovlar (Donat) jadvali
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                dragon_code TEXT NOT NULL,
                amount_uzs INTEGER NOT NULL,
                receipt_file_id TEXT NOT NULL,
                file_unique_id TEXT UNIQUE,
                payment_type TEXT DEFAULT 'dragon',
                item_payload TEXT DEFAULT '',
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )
        await _ensure_column(conn, "payments", "file_unique_id", "TEXT")
        await _ensure_column(conn, "payments", "payment_type", "TEXT DEFAULT 'dragon'")
        await _ensure_column(conn, "payments", "item_payload", "TEXT DEFAULT ''")
        await conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_payments_file_unique_id ON payments(file_unique_id) WHERE file_unique_id IS NOT NULL AND file_unique_id != '';"
        )

        # 2-4 bosqich: Josuslik va Suiqasd tarixi
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS espionage_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                attacker_id INTEGER NOT NULL,
                target_id INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                success BOOLEAN NOT NULL,
                details TEXT DEFAULT '',
                created_at TIMESTAMP NOT NULL,
                FOREIGN KEY (attacker_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (target_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )

        # Standart Qoralar va Yashillar ittifoqlari
        for alliance_name in DEFAULT_ALLIANCES:
            await conn.execute(
                """
                INSERT OR IGNORE INTO alliances (name, leader_id, is_default)
                VALUES (?, NULL, 1);
                """,
                (alliance_name,),
            )

        # Yagona throne_state qatori
        season_end = (
            datetime.now(timezone.utc) + timedelta(days=SEASON_DURATION_DAYS)
        ).replace(microsecond=0).isoformat()

        await conn.execute(
            """
            INSERT OR IGNORE INTO throne_state
                (id, holder_id, npc_defense, captured_at, season_number, season_end_date)
            VALUES (1, NULL, ?, NULL, 1, ?);
            """,
            (INITIAL_NPC_DEFENSE, season_end),
        )

        await conn.commit()
