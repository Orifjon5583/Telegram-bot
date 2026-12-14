import html
from typing import Any, Optional

def escape_html(text: Any) -> str:
    """Matndagi maxsus HTML belgilarni xavfsiz holatga keltiradi."""
    if text is None:
        return ""
    return html.escape(str(text))

def format_feedback_admin(
    feedback_id: int,
    message: str,
    center_name: str = "",
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    full_name: Optional[str] = None,
) -> str:
    """
    Admin uchun yangi fikr xabari formati:
    - Foydalanuvchining username i bo'lsa -> @username (va ismi) ko'rsatiladi.
    - Username bo'lmasa -> Chat ID (va ismi) ko'rsatiladi.
    """
    safe_msg = escape_html(message)
    safe_name = escape_html(full_name) if full_name else ""
    center_label = f" [{escape_html(center_name)}]" if center_name else ""

    if username:
        name_part = f" ({safe_name})" if safe_name else ""
        sender_block = f"👤 <b>Yuboruvchi:</b> @{escape_html(username)}{name_part}"
    else:
        user_id_str = f"<code>{user_id}</code>" if user_id is not None else "<i>Noma'lum</i>"
        if safe_name:
            sender_block = (
                f"👤 <b>Yuboruvchi:</b> {safe_name}\n"
                f"🆔 <b>Chat ID:</b> {user_id_str}"
            )
        else:
            sender_block = f"🆔 <b>Yuboruvchi (Chat ID):</b> {user_id_str}"

    return (
        f"📩 <b>YANGI FIKR #{feedback_id}{center_label}</b>\n\n"
        "<b>Fikr:</b>\n"
        f"{safe_msg}\n\n"
        f"{sender_block}"
    )

def format_feedback_super_admin(
    feedback_id: int,
    message: str,
    user_id: int,
    username: Optional[str],
    full_name: str,
    center_name: str = "",
) -> str:
    """
    Super Admin uchun fikr va foydalanuvchi ma'lumotlari bilan to'liq format.
    """
    safe_msg = escape_html(message)
    safe_name = escape_html(full_name) if full_name else "<i>Noma'lum</i>"
    center_label = f" [{escape_html(center_name)}]" if center_name else ""

    if username:
        sender_block = (
            f"👤 <b>Yuboruvchi:</b> @{escape_html(username)} ({safe_name})\n"
            f"🆔 <b>Chat ID:</b> <code>{user_id}</code>"
        )
    else:
        sender_block = (
            f"👤 <b>Yuboruvchi:</b> {safe_name}\n"
            f"🆔 <b>Chat ID:</b> <code>{user_id}</code>"
        )

    return (
        f"📩 <b>YANGI FIKR #{feedback_id}{center_label}</b>\n\n"
        "<b>Fikr:</b>\n"
        f"{safe_msg}\n\n"
        f"{sender_block}"
    )

def format_chat_info(
    chat_id: int | str,
    chat_type: str,
    chat_title: str,
    username: Optional[str],
    message_id: int | str,
    date_str: str,
    user_id: Optional[int | str] = None,
    user_fullname: Optional[str] = None,
) -> str:
    """Chat ID olish moduli uchun chiroyli ko'rinish."""
    username_display = f"@{escape_html(username)}" if username else "<i>Mavjud emas</i>"
    title_display = escape_html(chat_title) if chat_title else "<i>Mavjud emas</i>"

    type_map = {
        "private": "Private chat (Shaxsiy)",
        "group": "Group (Guruh)",
        "supergroup": "Supergroup (Superguruh)",
        "channel": "Channel (Kanal)",
    }
    chat_type_display = type_map.get(str(chat_type).lower(), str(chat_type).capitalize())

    text = (
        "🆔 <b>CHAT MA'LUMOTLARI</b>\n\n"
        f"<b>Chat ID:</b> <code>{chat_id}</code>\n\n"
        f"<b>Chat turi:</b> {chat_type_display}\n\n"
        f"<b>Chat nomi:</b> {title_display}\n\n"
        f"<b>Username:</b> {username_display}\n\n"
        f"<b>Message ID:</b> <code>{message_id}</code>\n\n"
        f"<b>Sana:</b> {escape_html(date_str)}"
    )

    if user_id and str(user_id) != str(chat_id):
        text += f"\n\n<b>Xabar muallifi ID:</b> <code>{user_id}</code>"
        if user_fullname:
            text += f"\n<b>Xabar muallifi:</b> {escape_html(user_fullname)}"

    return text

def format_stats(
    total_users: int,
    total_feedback: int,
    today_feedback: int,
    last_7_days_feedback: int,
    admins_count: int,
    center_name: str = "",
) -> str:
    """Statistika ko'rsatkichlarini formatlash."""
    header = f"📊 <b>BOT STATISTIKASI ({escape_html(center_name)})</b>" if center_name else "📊 <b>BOT STATISTIKASI</b>"
    return (
        f"{header}\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 <b>Jami foydalanuvchilar:</b> {total_users:,} ta\n"
        f"👨‍💼 <b>Adminlar soni:</b> {admins_count} ta\n"
        f"📨 <b>Jami yuborilgan fikrlar:</b> {total_feedback:,} ta\n"
        f"📅 <b>Bugungi fikrlar:</b> {today_feedback} ta\n"
        f"📈 <b>Oxirgi 7 kunlik fikrlar:</b> {last_7_days_feedback} ta\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )
