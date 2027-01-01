from handlers.start import router as start_router
from handlers.castle import router as castle_router
from handlers.throne import router as throne_router
from handlers.assassins import router as assassins_router
from handlers.alliances import router as alliances_router
from handlers.dragons import router as dragons_router
from handlers.quests import router as quests_router

__all__ = [
    "start_router",
    "castle_router",
    "throne_router",
    "assassins_router",
    "alliances_router",
    "dragons_router",
    "quests_router",
]
