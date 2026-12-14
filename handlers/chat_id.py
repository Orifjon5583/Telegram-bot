from datetime import datetime
from typing import Optional, Tuple, Any

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command

from config import SUPER_ADMIN_ID
from middlewares.access import IsSuperAdminFilter
from keyboards.super_admin import (
    get_chat_id_keyboard,
    get_chat_id_cancel_keyboard,
    get_super_admin_main_keyboard,
)
from keyboards.user import get_user_main_keyboard
from utils.formatting import format_chat_info
from utils.logger import logger

router = Router(name="chat_id")

class ChatIdState(StatesGroup):
    waiting_for_message = State()

def extract_chat_details(message: Message) -> Tuple[int | str, str, str, Optional[str], int | str, str, Optional[int | str], Optional[str]]:
    """
    Xabardan chat ma'lumotlarini aniqlash (Forward, Private, Group, Channel).
    Qaytaradi: (chat_id, chat_type, chat_title, username, message_id, date_str, user_id, user_fullname)
    """
    # 1. Yangi Telegram Bot API forward_origin tekshiruvi (Aiogram 3.x)
    origin = getattr(message, "forward_origin", None)
    if origin:
        origin_type = getattr(origin, "type", "")
        origin_date = getattr(origin, "date", message.date)
        date_str = origin_date.strftime("%d.%m.%Y %H:%M") if isinstance(origin_date, datetime) else str(origin_date)

        if origin_type == "channel":
            chat = getattr(origin, "chat", None)
            return (
                chat.id if chat else "Noma'lum",
                "channel",
                chat.title if chat else "Kanal",
                chat.username if chat else None,
                getattr(origin, "message_id", message.message_id),
                date_str,
                None,
                None,
            )
        elif origin_type == "chat":
            sender_chat = getattr(origin, "sender_chat", None)
            return (
                sender_chat.id if sender_chat else "Noma'lum",
                sender_chat.type if sender_chat else "group/supergroup",
                sender_chat.title if sender_chat else "Guruh",
                sender_chat.username if sender_chat else None,
                message.message_id,
                date_str,
                None,
                None,
            )
        elif origin_type == "user":
            sender_user = getattr(origin, "sender_user", None)
            user_id = sender_user.id if sender_user else "Noma'lum"
            user_name = sender_user.full_name if sender_user else "Foydalanuvchi"
            return (
                user_id,
                "private",
                user_name,
                sender_user.username if sender_user else None,
                message.message_id,
                date_str,
                user_id,
                user_name,
            )
        elif origin_type == "hidden_user":
            hidden_name = getattr(origin, "sender_user_name", "Yashirin foydalanuvchi")
            return (
                "Yashirilgan (Forward himoyasi)",
                "private",
                hidden_name,
                None,
                message.message_id,
                date_str,
                "Yashirilgan",
                hidden_name,
            )

    # 2. Eski forward maydonlari (Fallback)
    if getattr(message, "forward_from_chat", None):
        f_chat = message.forward_from_chat
        f_date = message.forward_date or message.date
        date_str = f_date.strftime("%d.%m.%Y %H:%M") if isinstance(f_date, datetime) else str(f_date)
        return (
            f_chat.id,
            f_chat.type,
            f_chat.title or "Kanal/Guruh",
            f_chat.username,
            message.forward_from_message_id or message.message_id,
            date_str,
            None,
            None,
        )

    if getattr(message, "forward_from", None):
        f_user = message.forward_from
        f_date = message.forward_date or message.date
        date_str = f_date.strftime("%d.%m.%Y %H:%M") if isinstance(f_date, datetime) else str(f_date)
        return (
            f_user.id,
            "private",
            f_user.full_name,
            f_user.username,
            message.message_id,
            date_str,
            f_user.id,
            f_user.full_name,
        )

    # 3. To'g'ridan-to'g'ri xabar (Direct message, guruh yoki kanaldan to'g'ridan-to'g'ri)
    chat = message.chat
    date_str = message.date.strftime("%d.%m.%Y %H:%M") if isinstance(message.date, datetime) else str(message.date)
    from_user = message.from_user

    title = chat.title if chat.title else (from_user.full_name if from_user else "Noma'lum")
    username = chat.username or (from_user.username if from_user else None)
    user_id = from_user.id if from_user else None
    user_fullname = from_user.full_name if from_user else None

    return (
        chat.id,
        chat.type,
        title,
        username,
        message.message_id,
        date_str,
        user_id,
        user_fullname,
    )

@router.message(Command("id", "chat_id"))
async def cmd_direct_chat_id(message: Message):
    """
    Istalgan chatda (guruh, kanal yoki shaxsiy) /id yuborilganda joriy chat ma'lumotlarini chiqarish.
    """
    (
        chat_id,
        chat_type,
        chat_title,
        username,
        message_id,
        date_str,
        user_id,
        user_fullname,
    ) = extract_chat_details(message)

    text = format_chat_info(
        chat_id=chat_id,
        chat_type=chat_type,
        chat_title=chat_title,
        username=username,
        message_id=message_id,
        date_str=date_str,
        user_id=user_id,
        user_fullname=user_fullname,
    )

    await message.reply(
        text=text,
        reply_markup=get_chat_id_keyboard(chat_id),
    )

@router.message(F.text.in_(["🆔 Chat ID olish", "🆔 Chat ID"]))
@router.callback_query(F.data == "get_chat_id_again")
async def start_get_chat_id(event: Message | CallbackQuery, state: FSMContext):
    """Chat ID olish jarayonini boshlash (Barcha foydalanuvchilar va Super Admin uchun)."""
    prompt_text = (
        "Chat ID olish uchun kerakli foydalanuvchining yoki guruhning xabarini "
        "botga yuboring yoki kerakli chatni tanlang.\n\n"
        "💡 <i>Istalgan chat, guruh yoki kanaldan xabarni bu yerga «Forward» (Uzatish) qiling "
        "yoki o'z ID raqamingizni bilish uchun istalgan xabar yozing.</i>"
    )

    await state.set_state(ChatIdState.waiting_for_message)

    if isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.answer(
            text=prompt_text,
            reply_markup=get_chat_id_cancel_keyboard(),
        )
    else:
        await event.answer(
            text=prompt_text,
            reply_markup=get_chat_id_cancel_keyboard(),
        )

@router.message(F.text.in_(["◀️ Orqaga", "◀️ Super Admin menyusi"]))
@router.message(ChatIdState.waiting_for_message, F.text.in_(["◀️ Asosiy menyu", "❌ Bekor qilish"]))
async def cancel_get_chat_id(message: Message, state: FSMContext, is_admin: bool = False, is_super_admin: bool = False):
    """Chat ID olishni bekor qilish va asosiy menyuga qaytish."""
    await state.clear()
    await message.answer(
        "Asosiy menyu:",
        reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
    )

@router.callback_query(F.data == "chat_id_back_to_menu")
async def callback_chat_id_back(callback: CallbackQuery, state: FSMContext, is_admin: bool = False, is_super_admin: bool = False):
    """Orqaga qaytish tugmasi bosilganda asosiy menyuga qaytish."""
    await state.clear()
    await callback.answer()
    await callback.message.answer(
        "Asosiy menyu:",
        reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
    )

_MENU_ESCAPE_TEXTS = {
    "👑 Super Admin Panel",
    "✍️ Fikr bildirish",
    "ℹ️ Bot haqida",
    "🆔 Chat ID olish",
    "➕ Admin qo‘shish",
    "👥 Adminlarni boshqarish",
    "📊 Haftalik hisobot (Excel)",
    "📨 Barcha fikrlar",
    "📊 Statistika",
    "⚙️ Bot sozlamalari",
    "◀️ Asosiy menyu",
    "◀️ Orqaga",
    "❌ Bekor qilish",
}

def _is_not_menu_or_cmd(message: Message) -> bool:
    """Xabar menyu tugmasi yoki slash-buyruq emasligini tekshirish."""
    if not message.text:
        return True
    return not (message.text.startswith("/") or message.text in _MENU_ESCAPE_TEXTS)

@router.message(ChatIdState.waiting_for_message, _is_not_menu_or_cmd)
async def process_chat_id_message(message: Message, state: FSMContext, is_admin: bool = False, is_super_admin: bool = False):
    """Foydalanuvchi yuborgan yoki forward qilgan xabardan chat ID va ma'lumotlarni chiqarish."""
    (
        chat_id,
        chat_type,
        chat_title,
        username,
        message_id,
        date_str,
        user_id,
        user_fullname,
    ) = extract_chat_details(message)

    logger.info(f"Chat ID so'rovi muvaffaqiyatli aniqlandi: {chat_id} ({chat_type})")

    result_text = format_chat_info(
        chat_id=chat_id,
        chat_type=chat_type,
        chat_title=chat_title,
        username=username,
        message_id=message_id,
        date_str=date_str,
        user_id=user_id,
        user_fullname=user_fullname,
    )

    # Agar botda hali Super Admin ID to'g'ri o'rnatilmagan bo'lsa, eslatma qo'shish
    if (not SUPER_ADMIN_ID or SUPER_ADMIN_ID == 123456789) and chat_type == "private" and isinstance(chat_id, int):
        result_text += (
            f"\n\n💡 <b>Super Admin bo'lish uchun:</b>\n"
            f"Ushbu Chat ID raqamingizni (<code>{chat_id}</code>) bot papkasidagi <b>.env</b> "
            f"faylining <code>SUPER_ADMIN_ID=</code> qatoriga yozing va botni qayta ishga tushiring."
        )

    # Holatni tozalash, shunda keyingi xabarlar bloklanib qolmaydi
    await state.clear()

    await message.reply(
        text=result_text,
        reply_markup=get_chat_id_keyboard(chat_id),
    )
