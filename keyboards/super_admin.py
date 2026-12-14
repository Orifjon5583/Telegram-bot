from typing import List, Dict, Any
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CopyTextButton,
)

def get_super_admin_main_keyboard() -> ReplyKeyboardMarkup:
    """Super Admin asosiy boshqaruv menyusi (faqat SUPER_ADMIN_ID uchun)."""
    keyboard = [
        [
            KeyboardButton(text="➕ Admin qo‘shish"),
            KeyboardButton(text="👥 Adminlarni boshqarish"),
        ],
        [
            KeyboardButton(text="📊 Haftalik hisobot (Excel)"),
            KeyboardButton(text="📨 Barcha fikrlar"),
        ],
        [
            KeyboardButton(text="📊 Statistika"),
            KeyboardButton(text="🆔 Chat ID olish"),
        ],
        [
            KeyboardButton(text="⚙️ Bot sozlamalari"),
            KeyboardButton(text="◀️ Asosiy menyu"),
        ],
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        persistent=True,
    )

def get_admin_management_keyboard() -> InlineKeyboardMarkup:
    """Adminlarni boshqarish menyusi (Inline)."""
    buttons = [
        [
            InlineKeyboardButton(text="➕ Admin qo‘shish", callback_data="admin_add"),
            InlineKeyboardButton(text="➖ Adminni o‘chirish", callback_data="admin_delete_list"),
        ],
        [
            InlineKeyboardButton(text="🔄 Ro‘yxatni yangilash", callback_data="admin_management_menu"),
        ],
        [
            InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin_back_to_menu"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_confirm_add_admin_keyboard(target_id: int) -> InlineKeyboardMarkup:
    """Yangi admin qo'shishni tasdiqlash / bekor qilish tugmalari."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Tasdiqlash (Admin qilish)",
                callback_data=f"confirm_add_admin_{target_id}",
            ),
        ],
        [
            InlineKeyboardButton(
                text="❌ Bekor qilish",
                callback_data="cancel_add_admin",
            ),
        ],
    ])

def get_admin_delete_keyboard(admins: List[Dict[str, Any]], super_admin_id: int) -> InlineKeyboardMarkup:
    """O'chirish mumkin bo'lgan adminlar ro'yxati (Super Admin o'chirilmaydi)."""
    buttons = []
    for adm in admins:
        tid = adm.get("telegram_id")
        if tid == super_admin_id:
            continue
        name = adm.get("full_name")
        label = f"{name} ({tid})" if name else str(tid)
        buttons.append([
            InlineKeyboardButton(
                text=f"🗑️ O‘chirish: {label}",
                callback_data=f"confirm_delete_admin_{tid}",
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin_management_menu")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_settings_keyboard(is_active: bool) -> InlineKeyboardMarkup:
    """Bot sozlamalari menyusi."""
    status_text = "🟢 Yoqilgan" if is_active else "🔴 O'chirilgan"
    toggle_text = "Fikr qabul qilish: " + status_text

    buttons = [
        [
            InlineKeyboardButton(
                text=toggle_text,
                callback_data="toggle_feedback_active",
            )
        ],
        [
            InlineKeyboardButton(text="◀️ Orqaga", callback_data="settings_back_to_menu"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_chat_id_keyboard(chat_id: int | str) -> InlineKeyboardMarkup:
    """
    Chat ID natijasi ostidagi maxsus tugmalar:
    - 📋 Chat ID nusxalash (Bir bosishda clipboardga nusxalash)
    - 🔄 Yana Chat ID olish
    - ◀️ Orqaga
    """
    clean_id = str(chat_id).strip()

    buttons = [
        [
            InlineKeyboardButton(
                text="📋 Chat ID nusxalash",
                copy_text=CopyTextButton(text=clean_id),
            )
        ],
        [
            InlineKeyboardButton(
                text="🔄 Yana Chat ID olish",
                callback_data="get_chat_id_again",
            )
        ],
        [
            InlineKeyboardButton(
                text="◀️ Orqaga",
                callback_data="chat_id_back_to_menu",
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_chat_id_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Chat ID olish jarayonini bekor qilish klaviaturasi."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="◀️ Orqaga")]
        ],
        resize_keyboard=True,
    )
