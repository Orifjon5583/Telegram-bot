import time
from collections import defaultdict, deque
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject, Message
from config import SUPER_ADMIN_ID, get_center_by_bot_id
from database.db import upsert_user, is_admin as db_is_admin
from utils.logger import logger

class RateLimitMiddleware(BaseMiddleware):
    """
    Spam va DDoS/flood hujumlaridan himoya qiluvchi middleware.
    Har bir foydalanuvchi uchun qisqa vaqt oralig'idagi so'rovlar sonini cheklaydi.
    (Super Admin cheklovdan ozod.)
    """
    def __init__(self, max_requests: int = 12, window_seconds: int = 10) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[int, deque] = defaultdict(deque)
        self._last_warn: Dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        from_user = getattr(event, "from_user", None)
        if not from_user or from_user.is_bot:
            return await handler(event, data)

        # Super Admin cheklanmaydi
        if SUPER_ADMIN_ID and from_user.id == SUPER_ADMIN_ID:
            return await handler(event, data)

        now = time.monotonic()

        # OOM / botnet hujumida xotira to'lib qolmasligi uchun eskirgan yozuvlarni tozalash
        if len(self._hits) > 5000:
            stale_cutoff = now - self.window_seconds * 2
            stale_ids = [uid for uid, d in self._hits.items() if not d or d[-1] < stale_cutoff]
            for uid in stale_ids:
                self._hits.pop(uid, None)
                self._last_warn.pop(uid, None)

        dq = self._hits[from_user.id]
        cutoff = now - self.window_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()

        if len(dq) >= self.max_requests:
            # Har 10 soniyada bir marta ogohlantirish (log/xabar flood bo'lmasligi uchun)
            if now - self._last_warn.get(from_user.id, 0) > self.window_seconds:
                self._last_warn[from_user.id] = now
                logger.warning(f"Rate-limit ishga tushdi: foydalanuvchi {from_user.id} juda tez so'rov yubormoqda.")
                if isinstance(event, Message):
                    try:
                        await event.answer("⏳ Juda tez xabar yuboryapsiz. Iltimos, biroz kuting.")
                    except Exception:
                        pass
            return None

        dq.append(now)
        return await handler(event, data)

class AccessMiddleware(BaseMiddleware):
    """
    Foydalanuvchi ma'lumotlarini qaysi botdan kelganiga qarab (Robbit yoki Najot Ta'lim)
    bazaga yozuvchi va tegishli admin huquqlarini aniqlovchi middleware.
    """
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        bot = data.get("bot")
        bot_id = bot.id if bot else None

        # O'quv markazini aniqlash (Robbit yoki Najot Ta'lim)
        center = get_center_by_bot_id(bot_id)
        bot_tag = center.tag
        center_name = center.name

        data["bot_tag"] = bot_tag
        data["center_name"] = center_name

        from_user = getattr(event, "from_user", None)

        if from_user and not from_user.is_bot:
            # Foydalanuvchini tegishli bot bo'yicha bazaga kiritish
            try:
                await upsert_user(
                    telegram_id=from_user.id,
                    username=from_user.username,
                    full_name=from_user.full_name,
                    bot_tag=bot_tag,
                )
            except Exception as e:
                logger.error(f"Foydalanuvchini saqlashda xatolik ({bot_tag}): {e}")

            # Admin va Super Admin huquqlarini aniqlash
            user_is_super_admin = bool(SUPER_ADMIN_ID and from_user.id == SUPER_ADMIN_ID)
            user_is_admin = user_is_super_admin or await db_is_admin(from_user.id, bot_tag=bot_tag)

            data["is_super_admin"] = user_is_super_admin
            data["is_admin"] = user_is_admin

        return await handler(event, data)

class IsSuperAdminFilter(BaseFilter):
    """Faqat Super Admin uchun filtr (ikkala botda ham Super Admin)."""
    async def __call__(self, obj: TelegramObject, is_super_admin: bool = False, **kwargs) -> bool:
        if is_super_admin:
            return True
        from_user = getattr(obj, "from_user", None)
        if from_user and SUPER_ADMIN_ID and from_user.id == SUPER_ADMIN_ID:
            return True
        return False

class IsAdminFilter(BaseFilter):
    """Tegishli bot adminlari uchun filtr (faqat Super Admin ruxsat berganlar)."""
    async def __call__(
        self,
        obj: TelegramObject,
        is_admin: bool = False,
        is_super_admin: bool = False,
        bot_tag: str = "robbit",
        **kwargs,
    ) -> bool:
        if is_admin or is_super_admin:
            return True
        from_user = getattr(obj, "from_user", None)
        if from_user:
            if SUPER_ADMIN_ID and from_user.id == SUPER_ADMIN_ID:
                return True
            return await db_is_admin(from_user.id, bot_tag=bot_tag)
        return False
