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
DEBUG: bool = os.getenv("DEBUG", "0").strip() in ("1", "true", "True", "yes")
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
CREATE_ALLIANCE_COST: int = 15000
CREATE_ALLIANCE_PRICE_UZS: int = 5000
DRAGON_LEVEL_UP_BASE_COST: int = 1000
DRAGON_LEVEL_UP_POWER_BONUS: float = 0.15  # har level +15% kuch

# ============================================================
# 2.5D QAL'A IQTISODIYOTI VA FORMULALAR (MAX LVL 10)
# ============================================================
MINE_BASE_INCOME_PER_HOUR: int = 150
MINE_MAX_ACCUMULATION_HOURS: int = 6
MAX_BUILDING_LEVEL: int = 10
SECOND_BUILDER_COST: int = 2500
INSTANT_FINISH_GOLD_PER_MINUTE: int = 5
INSTANT_FINISH_MIN_GOLD: int = 5

BUILDINGS_CONFIG: Dict[str, Dict[str, Any]] = {
    "keep": {
        "field": "castle_level",
        "alias": "keep_level",
        "name": "🏰 Asosiy Qal'a (Keep)",
        "base_cost": 500,
        "cost_mult": 1.80,
        "base_time": 300,
        "time_mult": 1.70,
        "influence_gain": 50,
        "desc": "Boshqa binolar darajasi Asosiy Qal'adan oshmasligi kerak.",
    },
    "mine": {
        "field": "mine_level",
        "alias": "mine_level",
        "name": "⛏️ Oltin Koni",
        "base_cost": 200,
        "cost_mult": 1.65,
        "base_time": 60,
        "time_mult": 1.60,
        "influence_gain": 20,
        "desc": "Soatlik daromad: Lvl × 150 oltin/soat (maks. 6 soat to'planadi).",
    },
    "barracks": {
        "field": "barracks_level",
        "alias": "barracks_level",
        "name": "⚔️ Kazarma",
        "base_cost": 300,
        "cost_mult": 1.70,
        "base_time": 120,
        "time_mult": 1.60,
        "influence_gain": 25,
        "desc": "Qo'shin limiti: Lvl × 1,000 (army_power limitdan oshmaydi).",
    },
    "assassin": {
        "field": "assassin_guild_level",
        "alias": "assassin_level",
        "name": "🗡️ Assasinlar Boshpanasi",
        "base_cost": 500,
        "cost_mult": 1.75,
        "base_time": 300,
        "time_mult": 1.65,
        "influence_gain": 40,
        "desc": "Suiqasd muvaffaqiyatiga +4% bonus har bir daraja uchun.",
    },
    "dragon_pit": {
        "field": "dragon_pit_level",
        "alias": "dragon_pit_level",
        "name": "🐉 Ajdarho Ini",
        "base_cost": 1000,
        "cost_mult": 1.80,
        "base_time": 600,
        "time_mult": 1.70,
        "influence_gain": 60,
        "desc": "Ajdarho jangovar kuchiga +5% bonus har bir daraja uchun.",
    },
    "tower": {
        "field": "tower_level",
        "alias": "tower_level",
        "name": "🗼 Mudofaa Minorasi",
        "base_cost": 400,
        "cost_mult": 1.70,
        "base_time": 180,
        "time_mult": 1.60,
        "influence_gain": 30,
        "desc": "Qal'a himoya kuchiga +250 har bir daraja uchun.",
    },
}

# Bino kaliti aliaslari (eski 'castle' va 'assassin_guild' bilan moslik)
BUILDING_KEY_ALIASES: Dict[str, str] = {
    "castle": "keep",
    "keep": "keep",
    "mine": "mine",
    "barracks": "barracks",
    "assassin_guild": "assassin",
    "assassin": "assassin",
    "dragon_pit": "dragon_pit",
    "tower": "tower",
}

# Qo'lda donalab qo'shin yollash turlari
TROOP_TYPES: Dict[str, Dict[str, Any]] = {
    "infantry": {
        "code": "infantry",
        "name": "Piyoda askar",
        "emoji": "🛡️",
        "gold_cost": 1,
        "power": 1,
        "energy_divisor": 10,  # math.ceil(soni / 10)
    },
    "archer": {
        "code": "archer",
        "name": "Kamonchi",
        "emoji": "🏹",
        "gold_cost": 2,
        "power": 2,
        "energy_divisor": 8,   # math.ceil(soni / 8)
    },
    "cavalry": {
        "code": "cavalry",
        "name": "Og'ir Otliq",
        "emoji": "🐎",
        "gold_cost": 5,
        "power": 6,
        "energy_divisor": 5,   # math.ceil(soni / 5)
    },
}

# Tezkor qo'shin paketlari
RECRUIT_PACKS: Dict[str, Dict[str, Any]] = {
    "small": {"label": "🛡️ +100 Piyoda (100🪙)", "army": 100, "gold": 100, "energy": 10},
    "medium": {"label": "🏹 +100 Kamonchi (200🪙)", "army": 200, "gold": 200, "energy": 13},
    "large": {"label": "🐎 +50 Otliq (250🪙)", "army": 300, "gold": 250, "energy": 10},
}

# Kunlik topshiriqlar
DAILY_QUESTS_CONFIG: Dict[str, Dict[str, Any]] = {
    "tax_collector": {
        "code": "tax_collector",
        "title": "💰 Soliq Yig'uvchi",
        "desc": "Qal'adan 1 marta oltin yig'ish",
        "target": 1,
        "reward_gold": 150,
        "reward_energy": 0,
    },
    "commander": {
        "code": "commander",
        "title": "⚔️ Sarkarda",
        "desc": "Kamida 50 ta askar yollash",
        "target": 50,
        "reward_gold": 200,
        "reward_energy": 0,
    },
    "shadow_hunter": {
        "code": "shadow_hunter",
        "title": "🗡️ Soyalar Ovchisi",
        "desc": "1 marta josuslik yoki suiqasd yuborish",
        "target": 1,
        "reward_gold": 250,
        "reward_energy": 15,
    },
}

# Resurs sandiqlari
FREE_CHEST_COOLDOWN_HOURS: int = 6
ROYAL_CHEST_COST_GOLD: int = 1500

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
    # 2-toifa: Karta orqali haqiqiy pulga (tier='premium') — maksimal 40,000 so'm
    {
        "code": "caraxes",
        "name": "Caraxes (Qonli Ilon)",
        "title": "Daemonning Qonli Iloni",
        "tier": "premium",
        "power": 8000,
        "price_gold": 0,
        "price_uzs": 10000,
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
        "price_uzs": 20000,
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
        "price_uzs": 30000,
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
        "price_uzs": 40000,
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
    "Winterfell": {"x": 49, "y": 74},
    "The Eyrie": {"x": 62, "y": 51},
    "Runestone": {"x": 68, "y": 50},
    "Pyke": {"x": 29, "y": 48},
    "Riverrun": {"x": 44, "y": 45},
    "Raventree Hall": {"x": 47, "y": 48},
    "Stone Hedge": {"x": 49, "y": 46},
    "Harrenhal": {"x": 52, "y": 40},
    "Casterly Rock": {"x": 34, "y": 35},
    "Dragonstone": {"x": 74, "y": 39},
    "Driftmark": {"x": 70, "y": 38},
    "King's Landing": {"x": 61, "y": 38},
    "Storm's End": {"x": 66, "y": 27},
    "Highgarden": {"x": 41, "y": 22},
    "Oldtown": {"x": 34, "y": 14},
    "Sunspear": {"x": 63, "y": 11},
}

REGION_COORDS: Dict[str, Dict[str, float]] = {
    "The North": {"x": 49, "y": 74},
    "Iron Islands": {"x": 29, "y": 48},
    "Riverlands": {"x": 48, "y": 44},
    "The Vale": {"x": 61, "y": 51},
    "Westerlands": {"x": 35, "y": 36},
    "Crownlands": {"x": 62, "y": 38},
    "The Reach": {"x": 42, "y": 22},
    "Stormlands": {"x": 65, "y": 27},
    "Dorne": {"x": 53, "y": 10},
}

# ============================================================
# VESTEROS HUDUD BO'LINMALARI (PROVINCE PLOTS — 81 TA)
# Shimolda 15 ta hudud; asosiy 15 qasr alohida (is_capital=True)
# ============================================================
PROVINCE_SLOTS: List[Dict[str, Any]] = [
    # --- THE NORTH (15 ta hudud) ---
    {"id": "n_winterfell", "region": "The North", "name": "Winterfell", "x": 49, "y": 74, "is_capital": True, "house": "House Stark"},
    {"id": "n_dreadfort", "region": "The North", "name": "Dreadfort", "x": 57, "y": 76, "is_capital": False},
    {"id": "n_karhold", "region": "The North", "name": "Karhold", "x": 64, "y": 78, "is_capital": False},
    {"id": "n_last_hearth", "region": "The North", "name": "Last Hearth", "x": 55, "y": 83, "is_capital": False},
    {"id": "n_bear_island", "region": "The North", "name": "Bear Island", "x": 35, "y": 81, "is_capital": False},
    {"id": "n_deepwood", "region": "The North", "name": "Deepwood Motte", "x": 39, "y": 75, "is_capital": False},
    {"id": "n_torrhen", "region": "The North", "name": "Torrhen's Square", "x": 42, "y": 69, "is_capital": False},
    {"id": "n_white_harbor", "region": "The North", "name": "White Harbor", "x": 56, "y": 65, "is_capital": False},
    {"id": "n_hornwood", "region": "The North", "name": "Hornwood", "x": 60, "y": 70, "is_capital": False},
    {"id": "n_barrowton", "region": "The North", "name": "Barrowton", "x": 38, "y": 63, "is_capital": False},
    {"id": "n_moat_cailin", "region": "The North", "name": "Moat Cailin", "x": 49, "y": 60, "is_capital": False},
    {"id": "n_cerwyn", "region": "The North", "name": "Castle Cerwyn", "x": 52, "y": 70, "is_capital": False},
    {"id": "n_rills", "region": "The North", "name": "The Rills", "x": 33, "y": 68, "is_capital": False},
    {"id": "n_widows_watch", "region": "The North", "name": "Widow's Watch", "x": 63, "y": 64, "is_capital": False},
    {"id": "n_flint", "region": "The North", "name": "Flint's Finger", "x": 33, "y": 58, "is_capital": False},

    # --- RIVERLANDS (10 ta hudud) ---
    {"id": "r_harrenhal", "region": "Riverlands", "name": "Harrenhal", "x": 52, "y": 40, "is_capital": True, "house": "House Strong"},
    {"id": "r_riverrun", "region": "Riverlands", "name": "Riverrun", "x": 44, "y": 45, "is_capital": True, "house": "House Tully"},
    {"id": "r_raventree", "region": "Riverlands", "name": "Raventree Hall", "x": 47, "y": 49, "is_capital": True, "house": "House Blackwood"},
    {"id": "r_stone_hedge", "region": "Riverlands", "name": "Stone Hedge", "x": 50, "y": 46, "is_capital": True, "house": "House Bracken"},
    {"id": "r_twins", "region": "Riverlands", "name": "The Twins", "x": 44, "y": 53, "is_capital": False},
    {"id": "r_seagard", "region": "Riverlands", "name": "Seagard", "x": 39, "y": 52, "is_capital": False},
    {"id": "r_maidenpool", "region": "Riverlands", "name": "Maidenpool", "x": 57, "y": 44, "is_capital": False},
    {"id": "r_pinkmaiden", "region": "Riverlands", "name": "Pinkmaiden", "x": 41, "y": 41, "is_capital": False},
    {"id": "r_stoney_sept", "region": "Riverlands", "name": "Stoney Sept", "x": 46, "y": 38, "is_capital": False},
    {"id": "r_darry", "region": "Riverlands", "name": "Castle Darry", "x": 54, "y": 46, "is_capital": False},

    # --- THE VALE (8 ta hudud) ---
    {"id": "v_eyrie", "region": "The Vale", "name": "The Eyrie", "x": 62, "y": 51, "is_capital": True, "house": "House Arryn"},
    {"id": "v_runestone", "region": "The Vale", "name": "Runestone", "x": 68, "y": 50, "is_capital": True, "house": "House Royce"},
    {"id": "v_gulltown", "region": "The Vale", "name": "Gulltown", "x": 67, "y": 46, "is_capital": False},
    {"id": "v_heartshome", "region": "The Vale", "name": "Heart's Home", "x": 59, "y": 55, "is_capital": False},
    {"id": "v_strongsong", "region": "The Vale", "name": "Strongsong", "x": 56, "y": 53, "is_capital": False},
    {"id": "v_redfort", "region": "The Vale", "name": "Redfort", "x": 65, "y": 54, "is_capital": False},
    {"id": "v_ironoaks", "region": "The Vale", "name": "Ironoaks", "x": 62, "y": 48, "is_capital": False},
    {"id": "v_wickenden", "region": "The Vale", "name": "Wickenden", "x": 59, "y": 47, "is_capital": False},

    # --- WESTERLANDS (8 ta hudud) ---
    {"id": "w_casterly", "region": "Westerlands", "name": "Casterly Rock", "x": 34, "y": 35, "is_capital": True, "house": "House Lannister"},
    {"id": "w_lannisport", "region": "Westerlands", "name": "Lannisport", "x": 35, "y": 32, "is_capital": False},
    {"id": "w_crag", "region": "Westerlands", "name": "The Crag", "x": 33, "y": 41, "is_capital": False},
    {"id": "w_golden_tooth", "region": "Westerlands", "name": "Golden Tooth", "x": 39, "y": 38, "is_capital": False},
    {"id": "w_deep_den", "region": "Westerlands", "name": "Deep Den", "x": 42, "y": 34, "is_capital": False},
    {"id": "w_silverhill", "region": "Westerlands", "name": "Silverhill", "x": 39, "y": 30, "is_capital": False},
    {"id": "w_crakehall", "region": "Westerlands", "name": "Crakehall", "x": 33, "y": 27, "is_capital": False},
    {"id": "w_ashemark", "region": "Westerlands", "name": "Ashemark", "x": 37, "y": 42, "is_capital": False},

    # --- CROWNLANDS (8 ta hudud) ---
    {"id": "c_dragonstone", "region": "Crownlands", "name": "Dragonstone", "x": 74, "y": 39, "is_capital": True, "house": "House Targaryen"},
    {"id": "c_driftmark", "region": "Crownlands", "name": "Driftmark", "x": 70, "y": 38, "is_capital": True, "house": "House Velaryon"},
    {"id": "c_rooks_rest", "region": "Crownlands", "name": "Rook's Rest", "x": 65, "y": 42, "is_capital": False},
    {"id": "c_duskendale", "region": "Crownlands", "name": "Duskendale", "x": 61, "y": 42, "is_capital": False},
    {"id": "c_rosby", "region": "Crownlands", "name": "Rosby", "x": 62, "y": 40, "is_capital": False},
    {"id": "c_stokeworth", "region": "Crownlands", "name": "Stokeworth", "x": 58, "y": 40, "is_capital": False},
    {"id": "c_crackclaw", "region": "Crownlands", "name": "Crackclaw Point", "x": 68, "y": 43, "is_capital": False},
    {"id": "c_sharp_point", "region": "Crownlands", "name": "Sharp Point", "x": 71, "y": 34, "is_capital": False},

    # --- THE REACH (10 ta hudud) ---
    {"id": "re_highgarden", "region": "The Reach", "name": "Highgarden", "x": 41, "y": 22, "is_capital": True, "house": "House Tyrell"},
    {"id": "re_oldtown", "region": "The Reach", "name": "Oldtown", "x": 34, "y": 14, "is_capital": True, "house": "House Hightower"},
    {"id": "re_tumbleton", "region": "The Reach", "name": "Tumbleton", "x": 50, "y": 30, "is_capital": False},
    {"id": "re_bitterbridge", "region": "The Reach", "name": "Bitterbridge", "x": 48, "y": 26, "is_capital": False},
    {"id": "re_horn_hill", "region": "The Reach", "name": "Horn Hill", "x": 41, "y": 16, "is_capital": False},
    {"id": "re_brightwater", "region": "The Reach", "name": "Brightwater Keep", "x": 35, "y": 19, "is_capital": False},
    {"id": "re_goldengrove", "region": "The Reach", "name": "Goldengrove", "x": 41, "y": 27, "is_capital": False},
    {"id": "re_ashford", "region": "The Reach", "name": "Ashford", "x": 47, "y": 21, "is_capital": False},
    {"id": "re_blackcrown", "region": "The Reach", "name": "Blackcrown", "x": 32, "y": 11, "is_capital": False},
    {"id": "re_shield", "region": "The Reach", "name": "Shield Islands", "x": 30, "y": 23, "is_capital": False},

    # --- STORMLANDS (8 ta hudud) ---
    {"id": "s_storms_end", "region": "Stormlands", "name": "Storm's End", "x": 66, "y": 27, "is_capital": True, "house": "House Baratheon"},
    {"id": "s_summerhall", "region": "Stormlands", "name": "Summerhall", "x": 56, "y": 25, "is_capital": False},
    {"id": "s_nightsong", "region": "Stormlands", "name": "Nightsong", "x": 52, "y": 19, "is_capital": False},
    {"id": "s_blackhaven", "region": "Stormlands", "name": "Blackhaven", "x": 55, "y": 20, "is_capital": False},
    {"id": "s_griffins", "region": "Stormlands", "name": "Griffin's Roost", "x": 63, "y": 23, "is_capital": False},
    {"id": "s_stonehelm", "region": "Stormlands", "name": "Stonehelm", "x": 62, "y": 19, "is_capital": False},
    {"id": "s_bronzegate", "region": "Stormlands", "name": "Bronzegate", "x": 61, "y": 31, "is_capital": False},
    {"id": "s_evenfall", "region": "Stormlands", "name": "Evenfall Hall", "x": 72, "y": 27, "is_capital": False},

    # --- DORNE (8 ta hudud) ---
    {"id": "d_sunspear", "region": "Dorne", "name": "Sunspear", "x": 63, "y": 11, "is_capital": True, "house": "House Martell"},
    {"id": "d_starfall", "region": "Dorne", "name": "Starfall", "x": 42, "y": 11, "is_capital": False},
    {"id": "d_yronwood", "region": "Dorne", "name": "Yronwood", "x": 53, "y": 14, "is_capital": False},
    {"id": "d_hellholt", "region": "Dorne", "name": "Hellholt", "x": 51, "y": 8, "is_capital": False},
    {"id": "d_sandstone", "region": "Dorne", "name": "Sandstone", "x": 46, "y": 8, "is_capital": False},
    {"id": "d_lemonwood", "region": "Dorne", "name": "Lemonwood", "x": 60, "y": 9, "is_capital": False},
    {"id": "d_ghost_hill", "region": "Dorne", "name": "Ghost Hill", "x": 60, "y": 13, "is_capital": False},
    {"id": "d_godsgrace", "region": "Dorne", "name": "Godsgrace", "x": 57, "y": 11, "is_capital": False},

    # --- IRON ISLANDS (6 ta hudud) ---
    {"id": "i_pyke", "region": "Iron Islands", "name": "Pyke", "x": 29, "y": 48, "is_capital": True, "house": "House Greyjoy"},
    {"id": "i_harlaw", "region": "Iron Islands", "name": "Harlaw", "x": 31, "y": 50, "is_capital": False},
    {"id": "i_great_wyk", "region": "Iron Islands", "name": "Great Wyk", "x": 25, "y": 46, "is_capital": False},
    {"id": "i_old_wyk", "region": "Iron Islands", "name": "Old Wyk", "x": 27, "y": 44, "is_capital": False},
    {"id": "i_orkmont", "region": "Iron Islands", "name": "Orkmont", "x": 32, "y": 46, "is_capital": False},
    {"id": "i_blacktyde", "region": "Iron Islands", "name": "Blacktyde", "x": 27, "y": 51, "is_capital": False},
]

PLOT_BY_ID: Dict[str, Dict[str, Any]] = {p["id"]: p for p in PROVINCE_SLOTS}
PLOT_BY_HOUSE: Dict[str, Dict[str, Any]] = {
    p["house"]: p for p in PROVINCE_SLOTS if p.get("house")
}
PLOTS_BY_REGION: Dict[str, List[Dict[str, Any]]] = {}
for _slot in PROVINCE_SLOTS:
    PLOTS_BY_REGION.setdefault(_slot["region"], []).append(_slot)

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


def normalize_building_key(building_key: str) -> str:
    return BUILDING_KEY_ALIASES.get(building_key, building_key)


def get_upgrade_cost(building_key: str, current_level: int, house_name: str = "") -> int:
    key = normalize_building_key(building_key)
    cfg = BUILDINGS_CONFIG[key]
    exponent = max(0, current_level - 1)
    raw_cost = int(cfg["base_cost"] * (cfg["cost_mult"] ** exponent))
    bonus = get_house_bonus(house_name)
    if bonus.get("bonus_key") == "build_discount":
        raw_cost = int(raw_cost * (1.0 - bonus["bonus_value"]))
    return max(100, raw_cost)


def get_upgrade_time_seconds(building_key: str, current_level: int) -> int:
    key = normalize_building_key(building_key)
    cfg = BUILDINGS_CONFIG[key]
    exponent = max(0, current_level - 1)
    return max(10, int(cfg["base_time"] * (cfg["time_mult"] ** exponent)))


def get_barracks_army_limit(barracks_level: int) -> int:
    return max(1, barracks_level) * 1000


def get_instant_finish_cost(remaining_seconds: float) -> int:
    import math
    minutes = max(1, math.ceil(max(0.0, remaining_seconds) / 60.0))
    return max(INSTANT_FINISH_MIN_GOLD, minutes * INSTANT_FINISH_GOLD_PER_MINUTE)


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
