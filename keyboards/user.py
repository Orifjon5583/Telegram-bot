from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def get_user_main_keyboard(is_admin: bool = False, is_super_admin: bool = False) -> ReplyKeyboardMarkup:
    """
    Foydalanuvchi asosiy menyu klaviaturasi.
    - Oddiy foydalanuvchilar va oddiy adminlar faqat: Fikr bildirish, Bot haqida, Chat ID olish ko'radi.
    - Admin paneli hech kimga chiqmaydi.
    - Super Admin paneli FAQAT SUPER_ADMIN_ID ga chiqadi.
    """
    keyboard = [
        [
            KeyboardButton(text="✍️ Fikr bildirish"),
            KeyboardButton(text="ℹ️ Bot haqida"),
        ],
        [
            KeyboardButton(text="🆔 Chat ID olish"),
        ],
    ]

    # Super Admin paneli faqat bitta belgilangan Super Adminga ko'rinadi
    if is_super_admin:
        keyboard.append([KeyboardButton(text="👑 Super Admin Panel")])

    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        persistent=True,
    )

def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Jarayonni bekor qilish tugmasi."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Bekor qilish")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
