from dataclasses import dataclass
from typing import Optional

@dataclass
class User:
    id: int
    telegram_id: int
    username: Optional[str]
    full_name: str
    bot_tag: str
    created_at: str

@dataclass
class Admin:
    id: int
    telegram_id: int
    bot_tag: str
    added_at: str
    added_by: Optional[int]

@dataclass
class AdminRequest:
    id: int
    telegram_id: int
    username: Optional[str]
    full_name: str
    bot_tag: str
    status: str  # 'pending', 'approved', 'rejected'
    created_at: str
    reviewed_at: Optional[str] = None
    reviewed_by: Optional[int] = None

@dataclass
class Feedback:
    id: int
    user_id: int
    message: str
    bot_tag: str
    created_at: str
    username: Optional[str] = None
    full_name: Optional[str] = None

@dataclass
class BotSetting:
    id: int
    setting_key: str
    setting_value: str
    bot_tag: str
