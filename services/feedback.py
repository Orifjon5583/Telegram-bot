import time
from collections import defaultdict, deque
from typing import Optional, Tuple, Dict
from aiogram import Bot
from config import SUPER_ADMIN_ID
from database.db import save_feedback, is_feedback_active
from services.notifications import notify_admins_new_feedback
from utils.logger import logger

# Fikr yuborish chegaralari (spam va DB to'ldirish hujumlaridan himoya)
MIN_FEEDBACK_LENGTH = 3
MAX_FEEDBACK_LENGTH = 2000
FEEDBACK_COOLDOWN_SECONDS = 20
FEEDBACK_MAX_PER_10_MIN = 5

_user_feedback_times: Dict[int, deque] = defaultdict(deque)

def check_feedback_rate_limit(user_id: int) -> Tuple[bool, str]:
    """Foydalanuvchi spam qilmayotganligini tekshirish."""
    if SUPER_ADMIN_ID and user_id == SUPER_ADMIN_ID:
        return True, ""

    now = time.monotonic()

    # Botnet / ommaviy spam hujumida xotira to'lib qolmasligi uchun eskirgan yozuvlarni tozalash
    if len(_user_feedback_times) > 5000:
        stale_cutoff = now - 600
        stale_ids = [uid for uid, d in _user_feedback_times.items() if not d or d[-1] < stale_cutoff]
        for uid in stale_ids:
            _user_feedback_times.pop(uid, None)

    dq = _user_feedback_times[user_id]
    cutoff = now - 600  # 10 daqiqa
    while dq and dq[0] < cutoff:
        dq.popleft()

    if dq and (now - dq[-1]) < FEEDBACK_COOLDOWN_SECONDS:
        wait_sec = int(FEEDBACK_COOLDOWN_SECONDS - (now - dq[-1])) + 1
        return False, f"Iltimos, yangi fikr yuborishdan oldin {wait_sec} soniya kuting."

    if len(dq) >= FEEDBACK_MAX_PER_10_MIN:
        return False, "Siz oxirgi 10 daqiqa ichida juda ko'p fikr yubordingiz. Iltimos, birozdan keyin urinib ko'ring."

    return True, ""

async def process_feedback_submission(
    bot: Bot,
    user_id: int,
    username: Optional[str],
    full_name: str,
    message_text: str,
    bot_tag: str = "robbit",
    center_name: str = "",
) -> Tuple[bool, Optional[int], str]:
    """
    Foydalanuvchi fikrini tegishli markaz (Robbit yoki Najot Ta'lim) bo'yicha tekshirish,
    spam/uzunlik himoyasidan o'tkazish, saqlash va o'sha markaz adminlariga yuborish servisi.
    """
    active = await is_feedback_active(bot_tag=bot_tag)
    if not active:
        return False, None, f"Hozirda «{center_name}» boti orqali fikrlar qabul qilish vaqtincha to'xtatilgan."

    cleaned_text = message_text.strip()
    if not cleaned_text:
        return False, None, "Fikr matni bo'sh bo'lishi mumkin emas."

    if len(cleaned_text) < MIN_FEEDBACK_LENGTH:
        return False, None, f"Fikr kamida {MIN_FEEDBACK_LENGTH} ta belgidan iborat bo'lishi kerak."

    if len(cleaned_text) > MAX_FEEDBACK_LENGTH:
        return False, None, f"Fikr juda uzun (maksimal {MAX_FEEDBACK_LENGTH} ta belgi). Iltimos, qisqaroq yozing."

    allowed, limit_msg = check_feedback_rate_limit(user_id)
    if not allowed:
        logger.warning(f"Fikr spam-filtri ishladi: user={user_id} [{bot_tag}]")
        return False, None, limit_msg

    try:
        feedback_id = await save_feedback(user_id=user_id, message=cleaned_text, bot_tag=bot_tag)
        _user_feedback_times[user_id].append(time.monotonic())
        logger.info(f"Yangi fikr saqlandi. ID: #{feedback_id} [{center_name}], Foydalanuvchi: {user_id}")

        await notify_admins_new_feedback(
            bot=bot,
            feedback_id=feedback_id,
            message_text=cleaned_text,
            user_id=user_id,
            username=username,
            full_name=full_name,
            bot_tag=bot_tag,
            center_name=center_name,
        )

        return True, feedback_id, "Fikringiz muvaffaqiyatli yuborildi."
    except Exception as e:
        logger.error(f"Fikrni qayta ishlashda xatolik ({bot_tag}): {e}")
        return False, None, "Fikrni yuborishda texnik xatolik yuz berdi. Iltimos, keyinroq qayta urinib ko'ring."
