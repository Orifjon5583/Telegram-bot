import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Log papkasi va faylini sozlash
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "bot.log"

logger = logging.getLogger("AnonimBot")

def setup_logger(level: int = logging.INFO) -> logging.Logger:
    """Bot uchun konsol va faylga yozuvchi markaziy log tizimini ishga tushirish."""
    logger.setLevel(level)

    # Agar handlerlar avval qo'shilgan bo'lsa, qayta qo'shmaslik
    if logger.hasHandlers():
        return logger

    # Format
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | [%(name)s] (%(filename)s:%(lineno)d) : %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Konsolga chiqarish handleri
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Faylga yozish handleri (Rotating, 5 MB gacha, 5 ta zaxira nusxa)
    try:
        file_handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        logger.warning(f"Faylga log yozish handleri yaratilmadi: {e}")

    return logger
