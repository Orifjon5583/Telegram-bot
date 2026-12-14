import os
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Optional
from dotenv import load_dotenv

# .env faylini yuklash
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Super admin ID sini butun son sifatida olish
_super_admin_raw = os.getenv("SUPER_ADMIN_ID", "0").strip()
try:
    SUPER_ADMIN_ID: int = int(_super_admin_raw) if _super_admin_raw else 0
except ValueError:
    SUPER_ADMIN_ID = 0

# Ma'lumotlar bazasi yo'li
DB_PATH: str = os.getenv("DB_PATH", "database/anonim_bot.db").strip()

@dataclass
class CenterBotConfig:
    tag: str           # e.g. 'robbit' yoki 'najot'
    name: str          # e.g. 'Robbit' yoki 'Najot Ta\'lim'
    token: str
    bot_id: Optional[int] = None

# 1-o'quv markaz: Robbit (BOT_TOKEN eski sozlamalar uchun fallback)
ROBBIT_TOKEN: str = (os.getenv("ROBBIT_BOT_TOKEN") or os.getenv("BOT_TOKEN") or "").strip()
ROBBIT_NAME: str = os.getenv("ROBBIT_BOT_NAME", "Robbit").strip()

# 2-o'quv markaz: Najot Ta'lim
NAJOT_TOKEN: str = os.getenv("NAJOT_BOT_TOKEN", "").strip()
NAJOT_NAME: str = os.getenv("NAJOT_BOT_NAME", "Najot Ta'lim").strip()

# Ro'yxatdan o'tgan botlar xaritasi: bot_id -> CenterBotConfig
_BOT_ID_MAP: Dict[int, CenterBotConfig] = {}

def register_bot_center(bot_id: int, tag: str, name: str, token: str) -> None:
    """Ishga tushgan botni markazga biriktirish."""
    _BOT_ID_MAP[bot_id] = CenterBotConfig(tag=tag, name=name, token=token, bot_id=bot_id)

def get_center_by_bot_id(bot_id: Optional[int]) -> CenterBotConfig:
    """Bot ID orqali qaysi o'quv markaziga tegishli ekanini aniqlash."""
    if bot_id and bot_id in _BOT_ID_MAP:
        return _BOT_ID_MAP[bot_id]
    # Standart holatda Robbit qaytariladi
    return CenterBotConfig(tag="robbit", name=ROBBIT_NAME, token=ROBBIT_TOKEN, bot_id=bot_id)

def is_super_admin(user_id: int) -> bool:
    """Foydalanuvchi Super Admin ekanligini tekshirish."""
    return bool(SUPER_ADMIN_ID and user_id == SUPER_ADMIN_ID)
