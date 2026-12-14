import aiosqlite
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from config import DB_PATH, SUPER_ADMIN_ID
from utils.logger import logger

def get_db_path() -> Path:
    """Ma'lumotlar bazasi fayli yo'lini to'g'ri qaytarish va papkasini yaratish."""
    path = Path(DB_PATH)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path

async def init_db() -> None:
    """Ma'lumotlar bazasi jadvallarini yaratish va boshlang'ich sozlamalarni kiritish."""
    db_file = get_db_path()
    logger.info(f"Ma'lumotlar bazasi initsializatsiya qilinmoqda: {db_file}")

    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")

        # 1. users jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT NOT NULL,
                bot_tag TEXT DEFAULT 'robbit',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(telegram_id, bot_tag)
            );
        """)

        # 2. admins jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                bot_tag TEXT DEFAULT 'robbit',
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                added_by INTEGER,
                UNIQUE(telegram_id, bot_tag)
            );
        """)

        # 3. admin_requests jadvali (Dostup so'rovlari)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS admin_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT NOT NULL,
                bot_tag TEXT DEFAULT 'robbit',
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TIMESTAMP,
                reviewed_by INTEGER
            );
        """)

        # 4. feedback jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                bot_tag TEXT DEFAULT 'robbit',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 5. bot_settings jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                setting_key TEXT NOT NULL,
                setting_value TEXT NOT NULL,
                bot_tag TEXT DEFAULT 'robbit',
                UNIQUE(setting_key, bot_tag)
            );
        """)

        # Mavjud jadvallarni bot_tag ustuni bo'yicha migratsiya qilish (agar avval yaratilgan bo'lsa)
        for tbl in ["users", "admins", "feedback", "bot_settings"]:
            try:
                await db.execute(f"ALTER TABLE {tbl} ADD COLUMN bot_tag TEXT DEFAULT 'robbit';")
            except aiosqlite.OperationalError:
                pass

        # Eski bitta-botli UNIQUE cheklovlarni (telegram_id, bot_tag) ko'p-botli UNIQUE ga xavfsiz o'tkazish
        async with db.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND name IN ('users', 'admins', 'bot_settings');"
        ) as cursor:
            schemas = {row["name"]: (row["sql"] or "") for row in await cursor.fetchall()}

        if "UNIQUE(telegram_id, bot_tag)" not in schemas.get("users", ""):
            await db.execute("""
                CREATE TABLE users_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    bot_tag TEXT DEFAULT 'robbit',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(telegram_id, bot_tag)
                );
            """)
            await db.execute("""
                INSERT OR IGNORE INTO users_new (id, telegram_id, username, full_name, bot_tag, created_at)
                SELECT id, telegram_id, username, full_name, COALESCE(bot_tag, 'robbit'), created_at FROM users;
            """)
            await db.execute("DROP TABLE users;")
            await db.execute("ALTER TABLE users_new RENAME TO users;")
            logger.info("users jadvali multi-bot UNIQUE(telegram_id, bot_tag) ga migratsiya qilindi.")

        if "UNIQUE(telegram_id, bot_tag)" not in schemas.get("admins", ""):
            await db.execute("""
                CREATE TABLE admins_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    bot_tag TEXT DEFAULT 'robbit',
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    added_by INTEGER,
                    UNIQUE(telegram_id, bot_tag)
                );
            """)
            await db.execute("""
                INSERT OR IGNORE INTO admins_new (id, telegram_id, bot_tag, added_at, added_by)
                SELECT id, telegram_id, COALESCE(bot_tag, 'robbit'), added_at, added_by FROM admins;
            """)
            await db.execute("DROP TABLE admins;")
            await db.execute("ALTER TABLE admins_new RENAME TO admins;")
            logger.info("admins jadvali multi-bot UNIQUE(telegram_id, bot_tag) ga migratsiya qilindi.")

        if "UNIQUE(setting_key, bot_tag)" not in schemas.get("bot_settings", ""):
            await db.execute("""
                CREATE TABLE bot_settings_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setting_key TEXT NOT NULL,
                    setting_value TEXT NOT NULL,
                    bot_tag TEXT DEFAULT 'robbit',
                    UNIQUE(setting_key, bot_tag)
                );
            """)
            await db.execute("""
                INSERT OR IGNORE INTO bot_settings_new (id, setting_key, setting_value, bot_tag)
                SELECT id, setting_key, setting_value, COALESCE(bot_tag, 'robbit') FROM bot_settings;
            """)
            await db.execute("DROP TABLE bot_settings;")
            await db.execute("ALTER TABLE bot_settings_new RENAME TO bot_settings;")
            logger.info("bot_settings jadvali multi-bot UNIQUE(setting_key, bot_tag) ga migratsiya qilindi.")

        # Standart sozlamalarni kiritish (har ikki markaz uchun)
        for tag in ["robbit", "najot"]:
            await db.execute("""
                INSERT OR IGNORE INTO bot_settings (setting_key, setting_value, bot_tag)
                VALUES ('feedback_active', 'true', ?);
            """, (tag,))

            # Super Adminni ikkala markaz adminlariga ham qo'shish
            if SUPER_ADMIN_ID:
                await db.execute("""
                    INSERT OR IGNORE INTO admins (telegram_id, added_by, bot_tag)
                    VALUES (?, 0, ?);
                """, (SUPER_ADMIN_ID, tag))

        await db.commit()
    logger.info("Ma'lumotlar bazasi muvaffaqiyatli ishga tushirildi (Multi-bot + Dostup tizimi faol).")

# ==================== FOYDALANUVCHILAR (USERS) ====================

async def upsert_user(telegram_id: int, username: Optional[str], full_name: str, bot_tag: str = "robbit") -> None:
    """Foydalanuvchini tegishli bot bo'yicha bazaga qo'shish yoki yangilash."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        await db.execute("""
            INSERT INTO users (telegram_id, username, full_name, bot_tag)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(telegram_id, bot_tag) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name;
        """, (telegram_id, username, full_name, bot_tag))
        await db.commit()

async def get_user(telegram_id: int, bot_tag: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Telegram ID bo'yicha foydalanuvchini olish (bot_tag bo'yicha yoki umumiy)."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        if bot_tag:
            async with db.execute(
                "SELECT * FROM users WHERE telegram_id = ? AND bot_tag = ?;", (telegram_id, bot_tag)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return dict(row)

        async with db.execute(
            "SELECT * FROM users WHERE telegram_id = ? ORDER BY id DESC LIMIT 1;", (telegram_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_total_users(bot_tag: str = "robbit") -> int:
    """Tegishli bot bo'yicha jami foydalanuvchilar soni."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute("SELECT COUNT(*) FROM users WHERE bot_tag = ?;", (bot_tag,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

# ==================== ADMINLAR (ADMINS) ====================

async def is_admin(telegram_id: int, bot_tag: str = "robbit") -> bool:
    """Foydalanuvchi ushbu bot uchun Admin yoki Super Admin ekanligini tekshirish."""
    if SUPER_ADMIN_ID and telegram_id == SUPER_ADMIN_ID:
        return True

    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute(
            "SELECT id FROM admins WHERE telegram_id = ? AND bot_tag = ?;", (telegram_id, bot_tag)
        ) as cursor:
            row = await cursor.fetchone()
            return row is not None

async def add_admin(telegram_id: int, added_by: int, bot_tag: str = "robbit") -> bool:
    """Tegishli bot uchun yangi admin qo'shish."""
    db_file = get_db_path()
    try:
        async with aiosqlite.connect(db_file) as db:
            await db.execute("""
                INSERT INTO admins (telegram_id, added_by, bot_tag)
                VALUES (?, ?, ?);
            """, (telegram_id, added_by, bot_tag))
            await db.commit()
            return True
    except aiosqlite.IntegrityError:
        return False
    except Exception as e:
        logger.error(f"Admin qo'shishda xatolik ({telegram_id}, {bot_tag}): {e}")
        return False

async def remove_admin(telegram_id: int, bot_tag: str = "robbit") -> bool:
    """Tegishli botdan adminni o'chirish (Super Admin o'chirilmaydi)."""
    if SUPER_ADMIN_ID and telegram_id == SUPER_ADMIN_ID:
        return False

    db_file = get_db_path()
    try:
        async with aiosqlite.connect(db_file) as db:
            cursor = await db.execute(
                "DELETE FROM admins WHERE telegram_id = ? AND bot_tag = ?;", (telegram_id, bot_tag)
            )
            await db.commit()
            return cursor.rowcount > 0
    except Exception as e:
        logger.error(f"Adminni o'chirishda xatolik ({telegram_id}, {bot_tag}): {e}")
        return False

async def get_all_admins(bot_tag: str = "robbit") -> List[Dict[str, Any]]:
    """Tegishli bot adminlari ro'yxatini foydalanuvchi ma'lumotlari bilan olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        async with db.execute("""
            SELECT a.id, a.telegram_id,
                   DATETIME(a.added_at, 'localtime') AS added_at,
                   a.added_by, a.bot_tag,
                   u.username, u.full_name
            FROM admins a
            LEFT JOIN users u ON a.telegram_id = u.telegram_id
            WHERE a.bot_tag = ?
            GROUP BY a.telegram_id
            ORDER BY a.id ASC;
        """, (bot_tag,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

async def get_admins_count(bot_tag: str = "robbit") -> int:
    """Tegishli bot adminlar soni."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute("SELECT COUNT(*) FROM admins WHERE bot_tag = ?;", (bot_tag,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

# ==================== DOSTUP SO'ROVLARI (ADMIN_REQUESTS) ====================

async def create_admin_request(
    telegram_id: int,
    username: Optional[str],
    full_name: str,
    bot_tag: str = "robbit",
) -> Tuple[bool, int, str]:
    """
    Yangi adminlik (dostup) so'rovini yaratish.
    Qaytaradi: (yaratildimi, request_id, holat_kodi)
    holat_kodi: 'created' | 'already_admin' | 'already_pending'
    """
    if await is_admin(telegram_id, bot_tag=bot_tag):
        return False, 0, "already_admin"

    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        # Kutilayotgan (pending) so'rov bormi?
        async with db.execute(
            """
            SELECT id FROM admin_requests
            WHERE telegram_id = ? AND bot_tag = ? AND status = 'pending'
            ORDER BY id DESC LIMIT 1;
            """,
            (telegram_id, bot_tag),
        ) as cursor:
            existing = await cursor.fetchone()
            if existing:
                return False, existing["id"], "already_pending"

        cursor = await db.execute(
            """
            INSERT INTO admin_requests (telegram_id, username, full_name, bot_tag, status)
            VALUES (?, ?, ?, ?, 'pending');
            """,
            (telegram_id, username, full_name, bot_tag),
        )
        await db.commit()
        return True, cursor.lastrowid, "created"

async def get_admin_request(request_id: int) -> Optional[Dict[str, Any]]:
    """So'rovni ID bo'yicha olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        async with db.execute(
            "SELECT * FROM admin_requests WHERE id = ?;", (request_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_pending_admin_requests(bot_tag: str = "robbit") -> List[Dict[str, Any]]:
    """Tegishli bot uchun tasdiqlashni kutayotgan so'rovlar ro'yxati."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        async with db.execute(
            """
            SELECT * FROM admin_requests
            WHERE bot_tag = ? AND status = 'pending'
            ORDER BY id ASC;
            """,
            (bot_tag,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

async def get_pending_requests_count(bot_tag: str = "robbit") -> int:
    """Tegishli bot uchun kutilayotgan so'rovlar soni."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM admin_requests WHERE bot_tag = ? AND status = 'pending';",
            (bot_tag,),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def approve_admin_request(
    request_id: int,
    reviewed_by: int,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Dostup so'rovini tasdiqlash va foydalanuvchini adminlar ro'yxatiga qo'shish.
    Qaytaradi: (muvaffaqiyat, request_dict, status_code)
    """
    req = await get_admin_request(request_id)
    if not req:
        return False, None, "not_found"

    if req["status"] != "pending":
        return False, req, f"already_{req['status']}"

    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        await db.execute(
            """
            INSERT OR IGNORE INTO admins (telegram_id, added_by, bot_tag)
            VALUES (?, ?, ?);
            """,
            (req["telegram_id"], reviewed_by, req["bot_tag"]),
        )
        await db.execute(
            """
            UPDATE admin_requests
            SET status = 'approved',
                reviewed_at = CURRENT_TIMESTAMP,
                reviewed_by = ?
            WHERE id = ?;
            """,
            (reviewed_by, request_id),
        )
        await db.commit()

    req["status"] = "approved"
    return True, req, "approved"

async def reject_admin_request(
    request_id: int,
    reviewed_by: int,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Dostup so'rovini rad etish.
    Qaytaradi: (muvaffaqiyat, request_dict, status_code)
    """
    req = await get_admin_request(request_id)
    if not req:
        return False, None, "not_found"

    if req["status"] != "pending":
        return False, req, f"already_{req['status']}"

    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        await db.execute(
            """
            UPDATE admin_requests
            SET status = 'rejected',
                reviewed_at = CURRENT_TIMESTAMP,
                reviewed_by = ?
            WHERE id = ?;
            """,
            (reviewed_by, request_id),
        )
        await db.commit()

    req["status"] = "rejected"
    return True, req, "rejected"

# ==================== FIKRLAR (FEEDBACK) ====================

async def save_feedback(user_id: int, message: str, bot_tag: str = "robbit") -> int:
    """Fikrni tegishli bot bo'yicha bazaga saqlash va yangi ID sini qaytarish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        cursor = await db.execute("""
            INSERT INTO feedback (user_id, message, bot_tag)
            VALUES (?, ?, ?);
        """, (user_id, message, bot_tag))
        await db.commit()
        return cursor.lastrowid

async def get_feedback_by_id(feedback_id: int, include_user_info: bool = True) -> Optional[Dict[str, Any]]:
    """Alohida fikrni ID bo'yicha olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        if include_user_info:
            query = """
                SELECT f.id, f.user_id, f.message, f.bot_tag, f.created_at,
                       u.username, u.full_name
                FROM feedback f
                LEFT JOIN users u ON f.user_id = u.telegram_id AND f.bot_tag = u.bot_tag
                WHERE f.id = ?;
            """
        else:
            query = "SELECT id, message, bot_tag, created_at FROM feedback WHERE id = ?;"

        async with db.execute(query, (feedback_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_all_feedback(
    limit: int = 10,
    offset: int = 0,
    include_user_info: bool = True,
    bot_tag: str = "robbit",
) -> List[Dict[str, Any]]:
    """Tegishli bot fikrlar ro'yxatini foydalanuvchi ma'lumotlari bilan pagination orqali olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        if include_user_info:
            query = """
                SELECT f.id, f.user_id, f.message, f.bot_tag,
                       DATETIME(f.created_at, 'localtime') AS created_at,
                       u.username, u.full_name
                FROM feedback f
                LEFT JOIN users u ON f.user_id = u.telegram_id AND f.bot_tag = u.bot_tag
                WHERE f.bot_tag = ?
                ORDER BY f.id DESC
                LIMIT ? OFFSET ?;
            """
        else:
            query = """
                SELECT id, message, bot_tag,
                       DATETIME(created_at, 'localtime') AS created_at
                FROM feedback
                WHERE bot_tag = ?
                ORDER BY id DESC
                LIMIT ? OFFSET ?;
            """

        async with db.execute(query, (bot_tag, limit, offset)) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

async def get_total_feedback_count(bot_tag: str = "robbit") -> int:
    """Tegishli bot uchun jami yuborilgan fikrlar soni."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute("SELECT COUNT(*) FROM feedback WHERE bot_tag = ?;", (bot_tag,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def get_today_feedback_count(bot_tag: str = "robbit") -> int:
    """Bugun yuborilgan fikrlar soni."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute("""
            SELECT COUNT(*) FROM feedback
            WHERE bot_tag = ? AND DATE(created_at, 'localtime') = DATE('now', 'localtime');
        """, (bot_tag,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def get_last_7_days_feedback_count(bot_tag: str = "robbit") -> int:
    """Oxirgi 7 kunlik fikrlar soni."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute("""
            SELECT COUNT(*) FROM feedback
            WHERE bot_tag = ? AND DATE(created_at, 'localtime') >= DATE('now', '-7 days', 'localtime');
        """, (bot_tag,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def get_feedback_stats(bot_tag: str = "robbit") -> Dict[str, int]:
    """Tegishli bot uchun statistik ko'rsatkichlarni birgalikda olish."""
    total_users = await get_total_users(bot_tag=bot_tag)
    admins_count = await get_admins_count(bot_tag=bot_tag)
    total_feedback = await get_total_feedback_count(bot_tag=bot_tag)
    today_feedback = await get_today_feedback_count(bot_tag=bot_tag)
    last_7_days_feedback = await get_last_7_days_feedback_count(bot_tag=bot_tag)
    pending_requests = await get_pending_requests_count(bot_tag=bot_tag)

    return {
        "total_users": total_users,
        "admins_count": admins_count,
        "total_feedback": total_feedback,
        "today_feedback": today_feedback,
        "last_7_days_feedback": last_7_days_feedback,
        "pending_requests": pending_requests,
    }

async def get_weekly_feedback(bot_tag: str = "robbit", days: int = 7) -> List[Dict[str, Any]]:
    """Oxirgi N kunlik (standart 7 kun) barcha fikrlarni muallif ma'lumotlari bilan olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        async with db.execute(
            """
            SELECT f.id, f.user_id, f.message, f.bot_tag,
                   DATETIME(f.created_at, 'localtime') AS local_created_at,
                   f.created_at,
                   u.username, u.full_name
            FROM feedback f
            LEFT JOIN users u ON f.user_id = u.telegram_id AND f.bot_tag = u.bot_tag
            WHERE f.bot_tag = ?
              AND DATETIME(f.created_at, 'localtime') >= DATETIME('now', ? || ' days', 'localtime')
            ORDER BY f.id ASC;
            """,
            (bot_tag, f"-{days}"),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

async def get_all_feedback_for_export(bot_tag: str = "robbit") -> List[Dict[str, Any]]:
    """Tegishli bot bo'yicha barcha vaqtdagi fikrlarni Excel eksporti uchun olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        async with db.execute(
            """
            SELECT f.id, f.user_id, f.message, f.bot_tag,
                   DATETIME(f.created_at, 'localtime') AS local_created_at,
                   f.created_at,
                   u.username, u.full_name
            FROM feedback f
            LEFT JOIN users u ON f.user_id = u.telegram_id AND f.bot_tag = u.bot_tag
            WHERE f.bot_tag = ?
            ORDER BY f.id ASC;
            """,
            (bot_tag,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

async def get_weekly_report_summary(bot_tag: str = "robbit", days: int = 7) -> Dict[str, Any]:
    """Haftalik hisobot uchun to'liq statistik ma'lumotlar va kunlik taqsimot."""
    db_file = get_db_path()
    offset_expr = f"-{days}"

    async with aiosqlite.connect(db_file) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")

        async with db.execute(
            """
            SELECT COUNT(*) AS cnt, COUNT(DISTINCT user_id) AS uniq_senders
            FROM feedback
            WHERE bot_tag = ?
              AND DATETIME(created_at, 'localtime') >= DATETIME('now', ? || ' days', 'localtime');
            """,
            (bot_tag, offset_expr),
        ) as cursor:
            fb_row = await cursor.fetchone()
            weekly_feedback_count = fb_row["cnt"] if fb_row else 0
            weekly_unique_senders = fb_row["uniq_senders"] if fb_row else 0

        async with db.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM users
            WHERE bot_tag = ?
              AND DATETIME(created_at, 'localtime') >= DATETIME('now', ? || ' days', 'localtime');
            """,
            (bot_tag, offset_expr),
        ) as cursor:
            u_row = await cursor.fetchone()
            weekly_new_users = u_row["cnt"] if u_row else 0

        async with db.execute(
            """
            SELECT DATE(created_at, 'localtime') AS day_date, COUNT(*) AS cnt
            FROM feedback
            WHERE bot_tag = ?
              AND DATETIME(created_at, 'localtime') >= DATETIME('now', ? || ' days', 'localtime')
            GROUP BY DATE(created_at, 'localtime')
            ORDER BY day_date ASC;
            """,
            (bot_tag, offset_expr),
        ) as cursor:
            daily_rows = await cursor.fetchall()
            daily_breakdown = [(row["day_date"], row["cnt"]) for row in daily_rows]

    total_users = await get_total_users(bot_tag=bot_tag)
    total_feedback = await get_total_feedback_count(bot_tag=bot_tag)
    admins_count = await get_admins_count(bot_tag=bot_tag)

    return {
        "days": days,
        "weekly_feedback_count": weekly_feedback_count,
        "weekly_unique_senders": weekly_unique_senders,
        "weekly_new_users": weekly_new_users,
        "daily_breakdown": daily_breakdown,
        "total_users": total_users,
        "total_feedback": total_feedback,
        "admins_count": admins_count,
    }

# ==================== BOT SOZLAMALARI (BOT_SETTINGS) ====================

async def get_setting(key: str, default: str = "", bot_tag: str = "robbit") -> str:
    """Sozlama qiymatini olish."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        async with db.execute(
            "SELECT setting_value FROM bot_settings WHERE setting_key = ? AND bot_tag = ?;", (key, bot_tag)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else default

async def set_setting(key: str, value: str, bot_tag: str = "robbit") -> None:
    """Sozlamani o'rnatish yoki yangilash."""
    db_file = get_db_path()
    async with aiosqlite.connect(db_file) as db:
        await db.execute("""
            INSERT INTO bot_settings (setting_key, setting_value, bot_tag)
            VALUES (?, ?, ?)
            ON CONFLICT(setting_key, bot_tag) DO UPDATE SET setting_value = excluded.setting_value;
        """, (key, value, bot_tag))
        await db.commit()

async def is_feedback_active(bot_tag: str = "robbit") -> bool:
    """Fikr qabul qilish yoqilganmi?"""
    val = await get_setting("feedback_active", "true", bot_tag=bot_tag)
    return val.strip().lower() in ("true", "1", "yes", "on")

async def toggle_feedback_active(bot_tag: str = "robbit") -> bool:
    """Fikr qabul qilish holatini o'zgartirish (Yoqish/O'chirish)."""
    current = await is_feedback_active(bot_tag=bot_tag)
    new_state = not current
    await set_setting("feedback_active", "true" if new_state else "false", bot_tag=bot_tag)
    return new_state
