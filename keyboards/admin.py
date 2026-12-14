from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

def get_admin_main_keyboard(is_super_admin: bool = False) -> ReplyKeyboardMarkup:
    """Admin boshqaruv menyusi (Super Admin bo'lsa qo'shimcha tugmalar bilan)."""
    keyboard = [
        [
            KeyboardButton(text="📊 Fikrlar statistikasi"),
            KeyboardButton(text="📨 Barcha fikrlar"),
        ],
    ]
    if is_super_admin:
        keyboard.append([
            KeyboardButton(text="👥 Adminlarni boshqarish"),
            KeyboardButton(text="👑 Super Admin Panel"),
        ])

    keyboard.append([
        KeyboardButton(text="◀️ Asosiy menyu"),
    ])
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        persistent=True,
    )

def get_feedback_pagination_keyboard(
    page: int,
    total_pages: int,
    prefix: str = "admin_fb",
) -> InlineKeyboardMarkup:
    """Fikrlar ro'yxati uchun navigatsiya (pagination) klaviaturasi."""
    buttons = []
    nav_row = []

    if page > 1:
        nav_row.append(
            InlineKeyboardButton(
                text="◀️ Oldingi",
                callback_data=f"{prefix}_page_{page - 1}",
            )
        )

    nav_row.append(
        InlineKeyboardButton(
            text=f"📄 {page}/{max(1, total_pages)}",
            callback_data="noop",
        )
    )

    if page < total_pages:
        nav_row.append(
            InlineKeyboardButton(
                text="Keyingi ▶️",
                callback_data=f"{prefix}_page_{page + 1}",
            )
        )

    buttons.append(nav_row)
    buttons.append([
        InlineKeyboardButton(text="❌ Yopish", callback_data="close_feedback_view")
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)
