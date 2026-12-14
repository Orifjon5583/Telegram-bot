from typing import Optional
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from config import SUPER_ADMIN_ID
from database.db import get_all_admins
from utils.formatting import format_feedback_admin, format_feedback_super_admin
from utils.logger import logger

async def notify_admins_new_feedback(
    bot: Bot,
    feedback_id: int,
    message_text: str,
    user_id: int,
    username: Optional[str],
    full_name: str,
    bot_tag: str = "robbit",
    center_name: str = "",
) -> None:
    """
    Yangi fikr kelganda Super Adminga hamda tegishli markazning (Robbit yoki Najot Ta'lim)
    tasdiqlangan barcha adminlariga yuboruvchi (@username yoki Chat ID) bilan birga yuborish.
    """
    # 1. Super Adminga yuborish
    if SUPER_ADMIN_ID:
        super_admin_msg = format_feedback_super_admin(
            feedback_id=feedback_id,
            message=message_text,
            user_id=user_id,
            username=username,
            full_name=full_name,
            center_name=center_name,
        )
        try:
            await bot.send_message(
                chat_id=SUPER_ADMIN_ID,
                text=super_admin_msg,
            )
            logger.info(f"Fikr #{feedback_id} [{center_name}] Super Adminga muvaffaqiyatli yetkazildi.")
        except TelegramAPIError as e:
            logger.error(f"Super Adminga xabar yuborishda Telegram xatoligi ({SUPER_ADMIN_ID}): {e}")
        except Exception as e:
            logger.error(f"Super Adminga xabar yuborishda noma'lum xatolik ({SUPER_ADMIN_ID}): {e}")

    # 2. Ushbu markazning barcha tasdiqlangan adminlariga yuborish
    admin_msg = format_feedback_admin(
        feedback_id=feedback_id,
        message=message_text,
        center_name=center_name,
        user_id=user_id,
        username=username,
        full_name=full_name,
    )

    try:
        admins = await get_all_admins(bot_tag=bot_tag)
    except Exception as e:
        logger.error(f"Adminlar ro'yxatini olishda xatolik ({bot_tag}): {e}")
        return

    for admin in admins:
        admin_id = admin.get("telegram_id")
        if not admin_id or admin_id == SUPER_ADMIN_ID:
            continue

        try:
            await bot.send_message(
                chat_id=admin_id,
                text=admin_msg,
            )
            logger.info(f"Fikr #{feedback_id} [{center_name}] Adminga ({admin_id}) yetkazildi.")
        except TelegramAPIError as e:
            logger.warning(f"Adminga ({admin_id}) xabar yetkazilmadi: {e}")
        except Exception as e:
            logger.error(f"Adminga ({admin_id}) yuborishda noma'lum xatolik: {e}")
