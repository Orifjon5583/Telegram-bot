import asyncio
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, BotCommandScopeDefault, BotCommandScopeChat

from config import (
    SUPER_ADMIN_ID,
    ROBBIT_TOKEN,
    ROBBIT_NAME,
    NAJOT_TOKEN,
    NAJOT_NAME,
    register_bot_center,
)
from database.db import init_db
from middlewares.access import AccessMiddleware, RateLimitMiddleware
from handlers.user import router as user_router
from handlers.admin import router as admin_router
from handlers.super_admin import router as super_admin_router
from handlers.chat_id import router as chat_id_router
from services.reports import start_weekly_report_scheduler
from utils.logger import setup_logger, logger

async def set_bot_commands(bot: Bot) -> None:
    """Telegram menyusidagi buyruqlarni rolga moslab o'rnatish."""
    # Barcha oddiy foydalanuvchilar uchun faqat foydalanuvchi buyruqlari ko'rinadi
    default_commands = [
        BotCommand(command="start", description="Botni ishga tushirish"),
        BotCommand(command="feedback", description="Anonim fikr bildirish"),
        BotCommand(command="about", description="Bot haqida ma'lumot"),
        BotCommand(command="id", description="Joriy chat yoki xabar ID sini olish"),
    ]
    try:
        await bot.set_my_commands(default_commands, scope=BotCommandScopeDefault())
    except Exception as e:
        logger.warning(f"Bot standart buyruqlarini o'rnatishda xatolik ({bot.id}): {e}")

    # Super Admin buyruqlari FAQAT SUPER_ADMIN_ID (bitta user) uchun ko'rinadi
    if SUPER_ADMIN_ID:
        super_admin_commands = [
            BotCommand(command="start", description="Botni ishga tushirish"),
            BotCommand(command="superadmin", description="👑 Super Admin paneli"),
            BotCommand(command="addadmin", description="➕ Yangi admin qo‘shish"),
            BotCommand(command="report", description="📊 Haftalik Excel hisobot"),
            BotCommand(command="feedback", description="Anonim fikr bildirish"),
            BotCommand(command="about", description="Bot haqida ma'lumot"),
            BotCommand(command="id", description="Joriy chat yoki xabar ID sini olish"),
        ]
        try:
            await bot.set_my_commands(
                super_admin_commands,
                scope=BotCommandScopeChat(chat_id=SUPER_ADMIN_ID),
            )
        except Exception as e:
            logger.debug(f"Super Admin ({SUPER_ADMIN_ID}) uchun buyruqlar hali o'rnatilmadi (botga /start bosilgach ishlaydi): {e}")

async def main() -> None:
    """Asosiy ko'p-botli (Multi-bot) ishga tushirish funksiyasi."""
    setup_logger()
    logger.info("Bot tizimi ishga tushmoqda...")

    # Super Admin ID tekshiruvi
    if not SUPER_ADMIN_ID or SUPER_ADMIN_ID == 123456789:
        logger.warning(
            "OGOHLANTIRISH: SUPER_ADMIN_ID to'g'ri o'rnatilmagan. "
            ".env faylida o'zingizning haqiqiy Telegram ID raqamingizni belgilang."
        )

    # 1. Ma'lumotlar bazasini initsializatsiya qilish
    try:
        await init_db()
    except Exception as e:
        logger.critical(f"Baza yuklanishida xatolik yuz berdi: {e}")
        return

    # 2. Faol botlarni aniqlash va ishga tushirish
    active_bots: list[Bot] = []

    # 1-Bot: Robbit
    if ROBBIT_TOKEN and ROBBIT_TOKEN != "YOUR_ROBBIT_BOT_TOKEN_HERE":
        bot_robbit = Bot(
            token=ROBBIT_TOKEN,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        try:
            bot_info = await bot_robbit.get_me()
            register_bot_center(bot_id=bot_info.id, tag="robbit", name=ROBBIT_NAME, token=ROBBIT_TOKEN)
            active_bots.append(bot_robbit)
            logger.info(f"1-Bot (@{bot_info.username}) muvaffaqiyatli ulandi. Markaz: {ROBBIT_NAME}")
            print(f">>> 1-Bot faol: @{bot_info.username} [{ROBBIT_NAME}] <<<")
        except Exception as e:
            logger.error(f"1-Bot ({ROBBIT_NAME}) ulanishida xatolik: {e}")

    # 2-Bot: Najot Ta'lim
    if NAJOT_TOKEN and NAJOT_TOKEN != "YOUR_NAJOT_BOT_TOKEN_HERE":
        bot_najot = Bot(
            token=NAJOT_TOKEN,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        try:
            bot_info = await bot_najot.get_me()
            register_bot_center(bot_id=bot_info.id, tag="najot", name=NAJOT_NAME, token=NAJOT_TOKEN)
            active_bots.append(bot_najot)
            logger.info(f"2-Bot (@{bot_info.username}) muvaffaqiyatli ulandi. Markaz: {NAJOT_NAME}")
            print(f">>> 2-Bot faol: @{bot_info.username} [{NAJOT_NAME}] <<<")
        except Exception as e:
            logger.error(f"2-Bot ({NAJOT_NAME}) ulanishida xatolik: {e}")
    else:
        print("💡 Eslatma: Najot Ta'lim boti uchun NAJOT_BOT_TOKEN kiritilmagan. Hozircha faqat 1-bot ishlaydi.")
        print("   Keyinchalik .env faylida NAJOT_BOT_TOKEN ni kiritsangiz, ikkala bot bir vaqtda ishlaydi.\n")

    if not active_bots:
        logger.critical("Hech qanday faol bot topilmadi! .env faylida bot tokenlarini tekshiring.")
        print("\n[DIQQAT] Hech qanday bot tokeni aniqlanmadi! .env faylini to'ldiring.\n")
        return

    # 3. Dispatcher yaratish
    dp = Dispatcher()

    # 4. Middleware larni ulash (Rate-limit eng birinchi, keyin AccessMiddleware)
    dp.message.outer_middleware(RateLimitMiddleware(max_requests=12, window_seconds=10))
    dp.callback_query.outer_middleware(RateLimitMiddleware(max_requests=15, window_seconds=10))
    dp.message.outer_middleware(AccessMiddleware())
    dp.callback_query.outer_middleware(AccessMiddleware())

    # 5. Handler routerlarini ro'yxatdan o'tkazish
    dp.include_router(super_admin_router)
    dp.include_router(admin_router)
    dp.include_router(chat_id_router)
    dp.include_router(user_router)

    # 6. Barcha faol botlar uchun buyruqlarni o'rnatish va eski update larni tozalash
    for b in active_bots:
        await set_bot_commands(b)
        await b.delete_webhook(drop_pending_updates=True)

    # 7. Avtomatik haftalik Excel hisobot jadvalini ishga tushirish
    scheduler = None
    try:
        scheduler = start_weekly_report_scheduler(active_bots)
    except Exception as e:
        logger.error(f"Haftalik hisobot jadvalini ishga tushirishda xatolik: {e}")

    # 8. Multi-bot Pollingni boshlash (Barcha botlar bitta siklda parallel ishlaydi)
    logger.info(f"Barcha botlar ({len(active_bots)} ta) parallel ravishda ishga tushmoqda...")
    try:
        await dp.start_polling(*active_bots)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Botlar to'xtatildi (KeyboardInterrupt).")
    except Exception as e:
        logger.error(f"Polling xatoligi: {e}")
    finally:
        if scheduler:
            scheduler.shutdown(wait=False)
        for b in active_bots:
            await b.session.close()
        logger.info("Barcha bot sessiyalari yopildi.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("\nBot to'xtatildi.")
