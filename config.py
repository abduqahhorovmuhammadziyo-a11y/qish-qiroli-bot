import os
from pathlib import Path
from typing import Dict, List, Any
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ============================================================
# ASOSIY SOZLAMALAR
# ============================================================
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

# ADMIN_ID va ADMIN_IDS ikkalasini ham qo'llab-quvvatlash
_admin_raw = os.getenv("ADMIN_IDS", "") or os.getenv("ADMIN_ID", "")
ADMIN_IDS: List[int] = [
    int(x.strip())
    for x in _admin_raw.split(",")
    if x.strip().isdigit()
]
ADMIN_ID: int = ADMIN_IDS[0] if ADMIN_IDS else 0

ANNOUNCE_CHAT_ID: str = os.getenv("ANNOUNCE_CHAT_ID", "")
PLOT_CHANNEL_ID: str = os.getenv("PLOT_CHANNEL_ID", "") or os.getenv("ANNOUNCE_CHAT_ID", "")
PLOT_CHANNEL_URL: str = os.getenv("PLOT_CHANNEL_URL", "").strip()
CHAT_GROUP_ID: str = os.getenv("CHAT_GROUP_ID", "").strip()
CHAT_GROUP_URL: str = os.getenv("CHAT_GROUP_URL", "").strip()
BOT_USERNAME: str = os.getenv("BOT_USERNAME", "").strip().lstrip("@")
_env_db_path = os.getenv("DB_PATH", "").strip()
_volume_dir = (
    Path("/data")
    if Path("/data").is_dir()
    else (Path("/var/data") if Path("/var/data").is_dir() else None)
)
if _env_db_path:
    _candidate = Path(_env_db_path)
    # Agar nisbiy yo'l berilgan bo'lsa va Volume (/data) mavjud bo'lsa — Volume ichiga saqlaymiz
    if not _candidate.is_absolute() and _volume_dir is not None:
        DB_PATH: Path = _volume_dir / _candidate.name
    else:
        DB_PATH: Path = _candidate
elif _volume_dir is not None:
    DB_PATH = _volume_dir / "shadow_of_the_dragon.db"
else:
    DB_PATH = BASE_DIR / "shadow_of_the_dragon.db"

# Karta orqali to'lov (Donat) sozlamalari
PAYMENT_CARD_NUMBER: str = os.getenv("PAYMENT_CARD_NUMBER", "8600000000000000")
PAYMENT_CARD_HOLDER: str = os.getenv("PAYMENT_CARD_HOLDER", "LORD TARGARYEN")

# Telegram Mini App / FastAPI sozlamalari
_raw_webapp = (
    os.getenv("WEBAPP_URL", "").strip()
    or os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
    or os.getenv("RAILWAY_STATIC_URL", "").strip()
)
if _raw_webapp and not _raw_webapp.startswith(("http://", "https://")):
    _raw_webapp = f"https://{_raw_webapp}"
WEBAPP_URL: str = _raw_webapp.rstrip("/")
API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
API_PORT: int = int(os.getenv("PORT") or os.getenv("API_PORT") or "8000")

# ============================================================
# BOSHLANG'ICH BALANSLAR
# ============================================================
STARTING_GOLD: int = 1000
STARTING_INFLUENCE: int = 100
STARTING_ARMY_POWER: int = 200
STARTING_ENERGY: int = 100
MAX_ENERGY: int = 100
ENERGY_REGEN_PER_HOUR: int = 10

# Qirollik Bandargohi (Temir Taxt)
INITIAL_NPC_DEFENSE: int = 5000
THRONE_CAPTURE_INFLUENCE: int = 500
THRONE_ATTACK_ENERGY_COST: int = 25
SEASON_DURATION_DAYS: int = 30

# ============================================================
# ASSASINLAR, JOSUSLIK VA ITTIFOQLAR BALANSI
# ============================================================
SPY_HIRE_COST: int = 200
ASSASSIN_HIRE_COST: int = 500
COUNTER_INTEL_BASE_COST: int = 350
COUNTER_INTEL_COST_MULT: float = 1.55
ASSASSINATION_ENERGY_COST: int = 30
SPY_ENERGY_COST: int = 10
CREATE_ALLIANCE_COST: int = 5000
DRAGON_LEVEL_UP_BASE_COST: int = 1000
DRAGON_LEVEL_UP_POWER_BONUS: float = 0.15  # har level +15% kuch

# ============================================================
# BINOLAR VA NARXLAR (BASE BALANS)
# ============================================================
MINE_BASE_INCOME_PER_HOUR: int = 100
MAX_BUILDING_LEVEL: int = 20

BUILDINGS_CONFIG: Dict[str, Dict[str, Any]] = {
    "castle": {
        "field": "castle_level",
        "name": "🏰 Qal'a Devori",
        "base_cost": 400,
        "cost_mult": 1.65,
        "influence_gain": 35,
        "desc": "Mudofaa quvvatini va obro'ni oshiradi (+5% taxt/qal'a himoyasi har daraja).",
    },
    "mine": {
        "field": "mine_level",
        "name": "⛏️ Oltin Koni",
        "base_cost": 350,
        "cost_mult": 1.60,
        "influence_gain": 20,
        "desc": f"Soatlik oltin daromadini oshiradi (+{MINE_BASE_INCOME_PER_HOUR} oltin/soat har daraja).",
    },
    "barracks": {
        "field": "barracks_level",
        "name": "⚔️ Kazarma",
        "base_cost": 380,
        "cost_mult": 1.60,
        "influence_gain": 25,
        "desc": "Qo'shin yollash samaradorligini oshiradi va arzonlashtiradi.",
    },
    "assassin_guild": {
        "field": "assassin_guild_level",
        "name": "🗡️ Assasinlar Gildiyasi",
        "base_cost": 500,
        "cost_mult": 1.75,
        "influence_gain": 40,
        "desc": "Maxfiy Assasinlar Jamiyatini ochadi (1-darajadan boshlab).",
    },
    "dragon_pit": {
        "field": "dragon_pit_level",
        "name": "🐉 Ajdarho Ini",
        "base_cost": 800,
        "cost_mult": 1.80,
        "influence_gain": 60,
        "desc": "Ajdarholarni saqlash va parvarish qilish uchun in (1-darajadan boshlab).",
    },
}

RECRUIT_PACKS: Dict[str, Dict[str, Any]] = {
    "small": {"label": "🛡️ +50 Kuch (150🪙)", "army": 50, "gold": 150, "energy": 5},
    "medium": {"label": "⚔️ +200 Kuch (550🪙)", "army": 200, "gold": 550, "energy": 10},
    "large": {"label": "🐎 +500 Kuch (1250🪙)", "army": 500, "gold": 1250, "energy": 15},
    "elite": {"label": "🔥 +1200 Kuch (2800🪙)", "army": 1200, "gold": 2800, "energy": 20},
}

# ============================================================
# AJDARHOLAR KATALOGI (GOLD VA PREMIUM)
# ============================================================
DRAGONS_CATALOG: List[Dict[str, Any]] = [
    # 1-toifa: O'yin oltiniga (tier='gold')
    {
        "code": "arrax",
        "name": "Arrax",
        "title": "Yosh Oq Ajdar",
        "tier": "gold",
        "power": 800,
        "price_gold": 3000,
        "price_uzs": 0,
        "emoji": "🤍",
        "gradient": "linear-gradient(135deg, #2d3748, #63b3ed)",
        "desc": "Chaqqon va yosh ajdarho. Dastlabki osmon janglari uchun a'lo tanlov.",
    },
    {
        "code": "moondancer",
        "name": "Moondancer",
        "title": "Oy Raqqosi",
        "tier": "gold",
        "power": 1500,
        "price_gold": 7000,
        "price_uzs": 0,
        "emoji": "🌙",
        "gradient": "linear-gradient(135deg, #1a365d, #38b2ac)",
        "desc": "Tezkor va yashil-oltin qanotli ajdarho. Dushman qatorlariga tez zarba beradi.",
    },
    {
        "code": "vermax",
        "name": "Vermax",
        "title": "Zümrad Olov",
        "tier": "gold",
        "power": 2500,
        "price_gold": 12000,
        "price_uzs": 0,
        "emoji": "💚",
        "gradient": "linear-gradient(135deg, #22543d, #68d391)",
        "desc": "Qudratli va sodiq jangovar ajdarho. Temir Taxt yurishlari uchun mustahkam kuch.",
    },
    {
        "code": "syrax",
        "name": "Syrax",
        "title": "Oltin Malika",
        "tier": "gold",
        "power": 4000,
        "price_gold": 20000,
        "price_uzs": 0,
        "emoji": "💛",
        "gradient": "linear-gradient(135deg, #744210, #ecc94b)",
        "desc": "Oltin tangachali, ulug'vor va xavfli qirollik ajdarhosi.",
    },
    # 2-toifa: Karta orqali haqiqiy pulga (tier='premium')
    {
        "code": "caraxes",
        "name": "Caraxes (Qonli Ilon)",
        "title": "Daemonning Qonli Iloni",
        "tier": "premium",
        "power": 8000,
        "price_gold": 0,
        "price_uzs": 49000,
        "emoji": "🩸",
        "gradient": "linear-gradient(135deg, #4a0404, #e53e3e)",
        "desc": "Eng shafqatsiz va tezkor qizil ajdarho. Qonli alangasi dushman qal'alarini eritadi.",
    },
    {
        "code": "vermithor",
        "name": "Vermithor (Bronza G'azab)",
        "title": "Bronza Qahr",
        "tier": "premium",
        "power": 15000,
        "price_gold": 0,
        "price_uzs": 99000,
        "emoji": "🟤",
        "gradient": "linear-gradient(135deg, #3c2208, #d69e2e)",
        "desc": "Qadimgi bronza tangachali bahaybat ajdarho. Ulkan quvvat va chidamlilik sohibi.",
    },
    {
        "code": "cannibal",
        "name": "Cannibal (Yovvoyi Yirtqich)",
        "title": "Dragonstone Dahshati",
        "tier": "premium",
        "power": 25000,
        "price_gold": 0,
        "price_uzs": 149000,
        "emoji": "🖤",
        "gradient": "linear-gradient(135deg, #0d0d0d, #553c9a)",
        "desc": "Boshqa ajdarholarni ham yeydigan eng vahshiy yovvoyi qora yirtqich.",
    },
    {
        "code": "vhagar",
        "name": "Vhagar (Afsonaviy Qirolicha)",
        "title": "Qadimgi Urushlar Malikasi",
        "tier": "premium",
        "power": 45000,
        "price_gold": 0,
        "price_uzs": 249000,
        "emoji": "👑",
        "gradient": "linear-gradient(135deg, #1b2d1f, #d4af37)",
        "desc": "Vesteros osmonidagi eng ulkan va eng kuchli afsonaviy ajdarho. Taxt taqdirini hal qiladi!",
    },
]

DRAGON_BY_CODE: Dict[str, Dict[str, Any]] = {d["code"]: d for d in DRAGONS_CATALOG}

# ============================================================
# VESTEROSNING 9 TA HUDUDI VA XARITA KOORDINATALARI (0..100%)
# ============================================================
REGIONS: List[str] = [
    "The North",
    "The Vale",
    "Riverlands",
    "Westerlands",
    "The Reach",
    "Stormlands",
    "Dorne",
    "Iron Islands",
    "Crownlands",
]

REGION_EMOJIS: Dict[str, str] = {
    "The North": "❄️",
    "The Vale": "🦅",
    "Riverlands": "🌊",
    "Westerlands": "🦁",
    "The Reach": "🌹",
    "Stormlands": "⚡",
    "Dorne": "☀️",
    "Iron Islands": "⚓",
    "Crownlands": "👑",
}

CASTLE_COORDS: Dict[str, Dict[str, float]] = {
    # Leaflet CRS.Simple koordinatalari: lat=y (0 janub .. 100 shimol), lng=x (0 g'arb .. 100 sharq)
    "Winterfell": {"x": 45, "y": 78},
    "The Eyrie": {"x": 65, "y": 58},
    "Runestone": {"x": 72, "y": 56},
    "Pyke": {"x": 18, "y": 52},
    "Riverrun": {"x": 38, "y": 49},
    "Raventree Hall": {"x": 42, "y": 53},
    "Stone Hedge": {"x": 45, "y": 51},
    "Harrenhal": {"x": 51, "y": 48},
    "Casterly Rock": {"x": 21, "y": 39},
    "Dragonstone": {"x": 73, "y": 42},
    "Driftmark": {"x": 70, "y": 40},
    "King's Landing": {"x": 59, "y": 38},
    "Storm's End": {"x": 66, "y": 27},
    "Highgarden": {"x": 30, "y": 24},
    "Oldtown": {"x": 23, "y": 14},
    "Sunspear": {"x": 72, "y": 12},
}

REGION_COORDS: Dict[str, Dict[str, float]] = {
    "The North": {"x": 47, "y": 76},
    "Iron Islands": {"x": 18, "y": 52},
    "Riverlands": {"x": 45, "y": 49},
    "The Vale": {"x": 67, "y": 57},
    "Westerlands": {"x": 23, "y": 39},
    "Crownlands": {"x": 63, "y": 41},
    "The Reach": {"x": 31, "y": 23},
    "Stormlands": {"x": 64, "y": 27},
    "Dorne": {"x": 56, "y": 13},
}

DEFAULT_ALLIANCES: List[str] = [
    "🖤 Qoralar (Blacks)",
    "💚 Yashillar (Greens)",
]

# ============================================================
# 15 TA MASHHUR XONADON (CANONICAL HOUSES)
# ============================================================
CANONICAL_HOUSES: List[Dict[str, Any]] = [
    {"code": "targaryen", "name": "House Targaryen", "castle": "Dragonstone", "region": "Crownlands", "emoji": "🐉", "bonus_key": "dragon_power", "bonus_value": 0.15, "bonus_text": "+15% Ajdarho kuchi"},
    {"code": "hightower", "name": "House Hightower", "castle": "Oldtown", "region": "The Reach", "emoji": "🗼", "bonus_key": "gold_income", "bonus_value": 0.20, "bonus_text": "+20% Oltin daromadi"},
    {"code": "velaryon", "name": "House Velaryon", "castle": "Driftmark", "region": "Crownlands", "emoji": "⚓", "bonus_key": "gold_income", "bonus_value": 0.15, "bonus_text": "+15% Savdo va dengiz oltini"},
    {"code": "stark", "name": "House Stark", "castle": "Winterfell", "region": "The North", "emoji": "🐺", "bonus_key": "castle_defense", "bonus_value": 0.20, "bonus_text": "+20% Qal'a mudofaasi"},
    {"code": "lannister", "name": "House Lannister", "castle": "Casterly Rock", "region": "Westerlands", "emoji": "🦁", "bonus_key": "starting_gold", "bonus_value": 0.25, "bonus_text": "+25% Boshlang'ich oltin"},
    {"code": "baratheon", "name": "House Baratheon", "castle": "Storm's End", "region": "Stormlands", "emoji": "🦌", "bonus_key": "army_attack", "bonus_value": 0.15, "bonus_text": "+15% Qo'shin hujumi"},
    {"code": "arryn", "name": "House Arryn", "castle": "The Eyrie", "region": "The Vale", "emoji": "🦅", "bonus_key": "castle_defense", "bonus_value": 0.20, "bonus_text": "+20% Qal'a himoyasi"},
    {"code": "tully", "name": "House Tully", "castle": "Riverrun", "region": "Riverlands", "emoji": "🐟", "bonus_key": "build_discount", "bonus_value": 0.15, "bonus_text": "+15% Tezkor qurilish"},
    {"code": "tyrell", "name": "House Tyrell", "castle": "Highgarden", "region": "The Reach", "emoji": "🌹", "bonus_key": "gold_income", "bonus_value": 0.20, "bonus_text": "+20% Oltin va resurs"},
    {"code": "greyjoy", "name": "House Greyjoy", "castle": "Pyke", "region": "Iron Islands", "emoji": "🐙", "bonus_key": "loot_bonus", "bonus_value": 0.15, "bonus_text": "+15% Talonchilik bonusi"},
    {"code": "martell", "name": "House Martell", "castle": "Sunspear", "region": "Dorne", "emoji": "☀️", "bonus_key": "assassin_defense", "bonus_value": 0.20, "bonus_text": "+20% Assasinlardan himoya"},
    {"code": "strong", "name": "House Strong", "castle": "Harrenhal", "region": "Riverlands", "emoji": "🦇", "bonus_key": "army_size", "bonus_value": 0.15, "bonus_text": "+15% Qo'shin soni"},
    {"code": "royce", "name": "House Royce", "castle": "Runestone", "region": "The Vale", "emoji": "🛡️", "bonus_key": "castle_defense", "bonus_value": 0.15, "bonus_text": "+15% Qal'a mustahkamligi"},
    {"code": "blackwood", "name": "House Blackwood", "castle": "Raventree Hall", "region": "Riverlands", "emoji": "🐦", "bonus_key": "spy_accuracy", "bonus_value": 0.15, "bonus_text": "+15% Josuslik aniqligi"},
    {"code": "bracken", "name": "House Bracken", "castle": "Stone Hedge", "region": "Riverlands", "emoji": "🐎", "bonus_key": "cavalry_bonus", "bonus_value": 0.15, "bonus_text": "+15% Otliq qo'shin"},
]

HOUSE_BY_NAME: Dict[str, Dict[str, Any]] = {h["name"]: h for h in CANONICAL_HOUSES}
HOUSE_BY_CODE: Dict[str, Dict[str, Any]] = {h["code"]: h for h in CANONICAL_HOUSES}


def get_house_bonus(house_name: str) -> Dict[str, Any]:
    house = HOUSE_BY_NAME.get(house_name)
    if house:
        return house
    return {
        "bonus_key": "custom",
        "bonus_value": 0.0,
        "bonus_text": "Mustaqil sulola (o'z yo'lini yaratadi)",
        "emoji": "⚔️",
    }


def get_upgrade_cost(building_key: str, current_level: int, house_name: str = "") -> int:
    cfg = BUILDINGS_CONFIG[building_key]
    raw_cost = int(cfg["base_cost"] * (cfg["cost_mult"] ** current_level))
    bonus = get_house_bonus(house_name)
    if bonus.get("bonus_key") == "build_discount":
        raw_cost = int(raw_cost * (1.0 - bonus["bonus_value"]))
    return max(100, raw_cost)


def get_counter_intel_cost(current_level: int) -> int:
    return int(COUNTER_INTEL_BASE_COST * (COUNTER_INTEL_COST_MULT ** max(0, current_level - 1)))


def get_dragon_level_up_cost(current_level: int) -> int:
    return int(DRAGON_LEVEL_UP_BASE_COST * (1.6 ** max(0, current_level - 1)))


def get_mine_income_per_hour(mine_level: int, house_name: str = "") -> int:
    base = max(1, mine_level) * MINE_BASE_INCOME_PER_HOUR
    bonus = get_house_bonus(house_name)
    if bonus.get("bonus_key") == "gold_income":
        base = int(base * (1.0 + bonus["bonus_value"]))
    return base


def get_recruit_cost(pack_key: str, barracks_level: int) -> int:
    base_gold = RECRUIT_PACKS[pack_key]["gold"]
    discount = min(0.30, max(0, barracks_level - 1) * 0.02)
    return max(50, int(base_gold * (1.0 - discount)))


def get_recruit_army_gain(pack_key: str, barracks_level: int, house_name: str = "") -> int:
    base_army = RECRUIT_PACKS[pack_key]["army"]
    barracks_mult = 1.0 + max(0, barracks_level - 1) * 0.05
    bonus = get_house_bonus(house_name)
    house_mult = 1.0 + (bonus["bonus_value"] if bonus.get("bonus_key") in ("army_size", "cavalry_bonus") else 0.0)
    return int(base_army * barracks_mult * house_mult)
