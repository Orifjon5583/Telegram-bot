import math
from typing import Optional, Dict, Any
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import SUPER_ADMIN_ID
from middlewares.access import IsSuperAdminFilter
from keyboards.super_admin import (
    get_super_admin_main_keyboard,
    get_admin_management_keyboard,
    get_confirm_add_admin_keyboard,
    get_admin_delete_keyboard,
    get_settings_keyboard,
)
from keyboards.admin import get_feedback_pagination_keyboard
from keyboards.user import get_user_main_keyboard, get_cancel_keyboard
from database.db import (
    get_feedback_stats,
    get_all_feedback,
    get_total_feedback_count,
    get_all_admins,
    add_admin,
    remove_admin,
    is_admin as db_is_admin,
    is_feedback_active,
    toggle_feedback_active,
    get_user,
    upsert_user,
)
from services.reports import send_excel_report_to_super_admin, get_weekly_schedule_info
from utils.formatting import format_stats, escape_html
from utils.logger import logger

router = Router(name="super_admin")

SUPER_FEEDBACK_PER_PAGE = 5

class AdminManageState(StatesGroup):
    waiting_for_admin_id = State()

@router.message(F.text == "👑 Super Admin Panel", IsSuperAdminFilter())
@router.message(Command("superadmin"), IsSuperAdminFilter())
async def cmd_super_admin_panel(message: Message, state: FSMContext, center_name: str = "O'quv markazi"):
    """Super Admin boshqaruv panelini ochish (faqat SUPER_ADMIN_ID uchun)."""
    await state.clear()
    await message.answer(
        f"👑 <b>«{escape_html(center_name)}» Super Admin boshqaruv paneli</b>\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=get_super_admin_main_keyboard(),
    )

@router.message(F.text == "◀️ Asosiy menyu", IsSuperAdminFilter())
async def back_to_main_menu(message: Message, state: FSMContext):
    """Super Admin uchun asosiy menyuga qaytish."""
    await state.clear()
    await message.answer(
        "Asosiy menyu:",
        reply_markup=get_user_main_keyboard(is_admin=True, is_super_admin=True),
    )

# ==================== 1. STATISTIKA ====================

@router.message(F.text == "📊 Statistika", IsSuperAdminFilter())
async def show_super_admin_stats(message: Message, state: FSMContext, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Super Admin uchun batafsil bot statistikasi."""
    await state.clear()
    stats = await get_feedback_stats(bot_tag=bot_tag)
    text = format_stats(
        total_users=stats["total_users"],
        total_feedback=stats["total_feedback"],
        today_feedback=stats["today_feedback"],
        last_7_days_feedback=stats["last_7_days_feedback"],
        admins_count=stats["admins_count"],
        center_name=center_name,
    )
    await message.answer(text=text, reply_markup=get_super_admin_main_keyboard())

# ==================== 1.5. HAFTALIK EXCEL HISOBOT ====================

@router.message(F.text == "📊 Haftalik hisobot (Excel)", IsSuperAdminFilter())
@router.message(Command("report"), IsSuperAdminFilter())
async def cmd_weekly_excel_report(
    message: Message,
    state: FSMContext,
    bot: Bot,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Super Admin so'rovi bo'yicha haftalik Excel hisobotni tayyorlab yuborish."""
    await state.clear()
    wait_msg = await message.answer(f"⏳ «<b>{escape_html(center_name)}</b>» haftalik Excel hisoboti tayyorlanmoqda...")
    ok = await send_excel_report_to_super_admin(
        bot=bot,
        bot_tag=bot_tag,
        center_name=center_name,
        mode="weekly",
        is_scheduled=False,
    )
    try:
        await wait_msg.delete()
    except Exception:
        pass

    if not ok:
        await message.answer(
            "⚠️ Excel hisobotni yaratishda xatolik yuz berdi. Log faylini tekshiring.",
            reply_markup=get_super_admin_main_keyboard(),
        )

@router.callback_query(F.data == "export_all_excel", IsSuperAdminFilter())
async def callback_export_all_excel(
    callback: CallbackQuery,
    bot: Bot,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Super Admin uchun barcha vaqtdagi fikrlar Excel arxivini yuborish."""
    await callback.answer("⏳ To‘liq Excel arxivi tayyorlanmoqda...")
    ok = await send_excel_report_to_super_admin(
        bot=bot,
        bot_tag=bot_tag,
        center_name=center_name,
        mode="all",
        is_scheduled=False,
    )
    if not ok:
        await callback.message.answer("⚠️ To‘liq Excel hisobotni yuborishda xatolik yuz berdi.")

# ==================== 2. ADMINLARNI BOSHQARISH & TASDIQLAB QO'SHISH ====================

async def resolve_user_preview(
    bot: Optional[Bot],
    target_id: int,
    bot_tag: str = "robbit",
    forwarded_user: Any = None,
) -> Dict[str, Any]:
    """
    Admin qo'shishdan oldin foydalanuvchi ma'lumotlarini (ism, username)
    bazadan yoki Telegram API dan olib ko'rsatish.
    """
    full_name: Optional[str] = None
    username: Optional[str] = None
    found = False

    if forwarded_user:
        full_name = getattr(forwarded_user, "full_name", None)
        username = getattr(forwarded_user, "username", None)
        found = bool(full_name or username)

    if not found:
        db_user = await get_user(target_id, bot_tag=bot_tag)
        if db_user:
            full_name = db_user.get("full_name")
            username = db_user.get("username")
            found = True

    if bot and (not found or not username):
        try:
            chat = await bot.get_chat(target_id)
            chat_name = getattr(chat, "full_name", None) or " ".join(
                p for p in [getattr(chat, "first_name", None), getattr(chat, "last_name", None)] if p
            ).strip()
            if chat_name:
                full_name = chat_name
            if getattr(chat, "username", None):
                username = chat.username
            if chat_name or username:
                found = True
                # Bazada ham yangilab qo'yish
                await upsert_user(
                    telegram_id=target_id,
                    username=username,
                    full_name=full_name or str(target_id),
                    bot_tag=bot_tag,
                )
        except Exception:
            pass

    return {
        "telegram_id": target_id,
        "full_name": full_name,
        "username": username,
        "found": found,
    }

async def show_add_admin_confirmation(
    message: Message,
    target_id: int,
    bot: Optional[Bot],
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
    forwarded_user: Any = None,
) -> None:
    """
    Super Adminga avval foydalanuvchi ma'lumotlarini ko'rsatish va
    admin qilib qo'shish uchun tasdiqlash so'rash.
    """
    if target_id == SUPER_ADMIN_ID:
        await message.answer(
            "ℹ️ Bu Chat ID allaqachon botning <b>Super Admini</b> hisoblanadi.",
            reply_markup=get_super_admin_main_keyboard(),
        )
        return

    if await db_is_admin(target_id, bot_tag=bot_tag):
        info = await resolve_user_preview(bot=bot, target_id=target_id, bot_tag=bot_tag, forwarded_user=forwarded_user)
        extra = ""
        if info["found"]:
            u_name = escape_html(info["full_name"] or "Noma'lum")
            u_user = f"@{escape_html(info['username'])}" if info["username"] else "<i>Mavjud emas</i>"
            extra = f"\n👤 <b>Ism:</b> {u_name}\n🔗 <b>Username:</b> {u_user}"
        await message.answer(
            f"ℹ️ Ushbu foydalanuvchi (<code>{target_id}</code>) allaqachon «<b>{escape_html(center_name)}</b>» admini hisoblanadi.{extra}",
            reply_markup=get_super_admin_main_keyboard(),
        )
        return

    info = await resolve_user_preview(bot=bot, target_id=target_id, bot_tag=bot_tag, forwarded_user=forwarded_user)

    if info["found"]:
        u_name = escape_html(info["full_name"] or "Noma'lum")
        u_user = f"@{escape_html(info['username'])}" if info["username"] else "<i>Mavjud emas</i>"
        details = (
            f"👤 <b>Ism:</b> {u_name}\n"
            f"🔗 <b>Username:</b> {u_user}\n"
            f"🆔 <b>Chat ID:</b> <code>{target_id}</code>"
        )
    else:
        details = (
            f"🆔 <b>Chat ID:</b> <code>{target_id}</code>\n"
            "ℹ️ <i>Ushbu foydalanuvchi hali botga /start bosmagani sababli ismi va usernamesi ko‘rinmadi.</i>"
        )

    await message.answer(
        "🔍 <b>ADMIN QO‘SHISHNI TASDIQLANG</b>\n\n"
        f"{details}\n\n"
        f"Ushbu foydalanuvchini «<b>{escape_html(center_name)}</b>» botiga <b>Admin</b> etib qo‘shishni tasdiqlaysizmi?",
        reply_markup=get_confirm_add_admin_keyboard(target_id),
    )

async def render_admin_management_text(bot_tag: str = "robbit", center_name: str = "O'quv markazi") -> str:
    """Super Admin uchun adminlar ro'yxati va boshqaruv matnini shakllantirish."""
    admins = await get_all_admins(bot_tag=bot_tag)
    if not admins:
        return f"👥 <b>«{escape_html(center_name)}» ADMINLARI</b>\n\nHozircha hech qanday admin mavjud emas."

    lines = [
        f"👥 <b>«{escape_html(center_name)}» ADMINLARINI BOSHQARISH</b>\n",
        "📋 <b>Joriy adminlar ro'yxati:</b>\n",
    ]
    for idx, adm in enumerate(admins, start=1):
        tid = adm["telegram_id"]
        added_at = adm.get("added_at", "-")
        is_super = bool(SUPER_ADMIN_ID and tid == SUPER_ADMIN_ID)
        role = "👑 Super Admin" if is_super else "👨‍💼 Admin"

        name = escape_html(adm.get("full_name") or "Noma'lum")
        username = f"@{escape_html(adm.get('username'))}" if adm.get("username") else "<i>Mavjud emas</i>"

        lines.append(
            f"{idx}. {role}: <code>{tid}</code>\n"
            f"   👤 <b>Ism:</b> {name} | 🔗 <b>Username:</b> {username}\n"
            f"   📅 <b>Qo'shilgan:</b> {added_at}\n"
        )

    lines.append(f"━━━━━━━━━━━━━━━━━━━━━━\n<b>Jami adminlar soni:</b> {len(admins)} ta")
    return "\n".join(lines)

@router.message(F.text == "👥 Adminlarni boshqarish", IsSuperAdminFilter())
@router.callback_query(F.data == "admin_management_menu", IsSuperAdminFilter())
async def admin_management_menu(event: Message | CallbackQuery, state: FSMContext, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Adminlarni boshqarish bo'limi."""
    await state.clear()
    text = await render_admin_management_text(bot_tag=bot_tag, center_name=center_name)
    kb = get_admin_management_keyboard()

    if isinstance(event, CallbackQuery):
        await event.answer()
        try:
            await event.message.edit_text(text=text, reply_markup=kb)
        except Exception:
            await event.message.answer(text=text, reply_markup=kb)
    else:
        await event.answer(text=text, reply_markup=kb)

@router.message(F.text == "➕ Admin qo‘shish", IsSuperAdminFilter())
@router.message(Command("addadmin", "admin_add"), IsSuperAdminFilter())
async def cmd_add_admin(
    message: Message,
    state: FSMContext,
    bot: Bot = None,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Tugma yoki buyruq orqali admin qo'shishni boshlash."""
    if message.text and message.text.startswith("/"):
        args = message.text.split()
        if len(args) > 1 and args[1].strip().isdigit():
            target_id = int(args[1].strip())
            await state.clear()
            await show_add_admin_confirmation(
                message=message,
                target_id=target_id,
                bot=bot,
                bot_tag=bot_tag,
                center_name=center_name,
            )
            return

    await state.set_state(AdminManageState.waiting_for_admin_id)
    await message.answer(
        f"➕ <b>«{escape_html(center_name)}» ga yangi admin qo‘shish</b>\n\n"
        "Admin qilmoqchi bo'lgan foydalanuvchining <b>Telegram ID (Chat ID)</b> raqamini yozib yuboring:\n"
        "<i>(Yoki o‘sha foydalanuvchining xabarini bu yerga forward qiling)</i>\n\n"
        "Bekor qilish uchun «❌ Bekor qilish» tugmasini bosing.",
        reply_markup=get_cancel_keyboard(),
    )

@router.callback_query(F.data == "admin_add", IsSuperAdminFilter())
async def prompt_add_admin(callback: CallbackQuery, state: FSMContext, center_name: str = "O'quv markazi"):
    """Inline tugmadan admin qo'shishni boshlash."""
    await state.set_state(AdminManageState.waiting_for_admin_id)
    await callback.answer()
    await callback.message.answer(
        f"➕ <b>«{escape_html(center_name)}» ga yangi admin qo‘shish</b>\n\n"
        "Admin qilmoqchi bo'lgan foydalanuvchining <b>Telegram ID (Chat ID)</b> raqamini yozib yuboring:\n"
        "<i>(Yoki o‘sha foydalanuvchining xabarini bu yerga forward qiling)</i>\n\n"
        "Bekor qilish uchun «❌ Bekor qilish» tugmasini bosing.",
        reply_markup=get_cancel_keyboard(),
    )

@router.message(AdminManageState.waiting_for_admin_id, F.text == "❌ Bekor qilish")
@router.message(StateFilter(None), F.text == "❌ Bekor qilish", IsSuperAdminFilter())
async def cancel_add_admin_msg(message: Message, state: FSMContext):
    """Admin qo'shishni bekor qilish."""
    await state.clear()
    await message.answer(
        "Super Admin boshqaruv paneli:",
        reply_markup=get_super_admin_main_keyboard(),
    )

def _not_command(message: Message) -> bool:
    """Slash-buyruqlar (/start, /superadmin, ...) FSM holatida ushlanib qolmasligi uchun."""
    return not (message.text and message.text.startswith("/"))

@router.message(AdminManageState.waiting_for_admin_id, _not_command)
async def process_add_admin_id(
    message: Message,
    state: FSMContext,
    bot: Bot = None,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Yuborilgan Chat ID ni olib, avval foydalanuvchini ko'rsatib tasdiqlash so'rash."""
    target_id: Optional[int] = None
    forwarded_user = None

    origin = getattr(message, "forward_origin", None)
    if origin and getattr(origin, "type", "") == "user":
        sender_user = getattr(origin, "sender_user", None)
        if sender_user:
            target_id = sender_user.id
            forwarded_user = sender_user
    elif getattr(message, "forward_from", None):
        target_id = message.forward_from.id
        forwarded_user = message.forward_from

    if not target_id and message.text:
        cleaned_text = message.text.strip()
        if cleaned_text.isdigit():
            target_id = int(cleaned_text)

    if not target_id:
        await message.answer(
            "⚠️ Noto'g'ri format! Foydalanuvchining <b>Chat ID</b> raqamini to'g'ri kiriting "
            "yoki uning xabarini forward qiling.\n\n"
            "Bekor qilish uchun «❌ Bekor qilish» tugmasini bosing."
        )
        return

    await state.clear()
    # Avval Super Admin klaviaturasini qaytarib, tasdiqlash kartasini ko'rsatish
    await show_add_admin_confirmation(
        message=message,
        target_id=target_id,
        bot=bot,
        bot_tag=bot_tag,
        center_name=center_name,
        forwarded_user=forwarded_user,
    )

@router.message(StateFilter(None), F.text.regexp(r"^\d{6,15}$"), IsSuperAdminFilter())
async def quick_handle_chat_id(
    message: Message,
    bot: Bot = None,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Super Admin to'g'ridan-to'g'ri Chat ID yuborganida ham foydalanuvchini ko'rsatib tasdiqlash so'rash."""
    target_id = int(message.text.strip())
    await show_add_admin_confirmation(
        message=message,
        target_id=target_id,
        bot=bot,
        bot_tag=bot_tag,
        center_name=center_name,
    )

@router.callback_query(F.data.startswith("confirm_add_admin_"), IsSuperAdminFilter())
async def callback_confirm_add_admin(
    callback: CallbackQuery,
    bot: Bot,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Super Admin tasdiqlagandan so'ng foydalanuvchini admin qilib qo'shish."""
    try:
        target_id = int(callback.data.split("_")[-1])
    except ValueError:
        await callback.answer("Noto'g'ri ID", show_alert=True)
        return

    if target_id == SUPER_ADMIN_ID:
        await callback.answer("Bu ID allaqachon Super Admin!", show_alert=True)
        return

    info = await resolve_user_preview(bot=bot, target_id=target_id, bot_tag=bot_tag)
    success = await add_admin(telegram_id=target_id, added_by=SUPER_ADMIN_ID, bot_tag=bot_tag)

    if success:
        logger.info(f"Super Admin tasdiqladi va yangi admin qo'shdi: {target_id} [{center_name}]")

        if info["found"]:
            u_name = escape_html(info["full_name"] or "Noma'lum")
            u_user = f"@{escape_html(info['username'])}" if info["username"] else "<i>Mavjud emas</i>"
            details = (
                f"👤 <b>Ism:</b> {u_name}\n"
                f"🔗 <b>Username:</b> {u_user}\n"
                f"🆔 <b>Chat ID:</b> <code>{target_id}</code>"
            )
        else:
            details = f"🆔 <b>Chat ID:</b> <code>{target_id}</code>"

        done_text = (
            f"✅ <b>Admin muvaffaqiyatli qo‘shildi!</b>\n\n"
            f"{details}\n\n"
            f"Endi «<b>{escape_html(center_name)}</b>» botiga kelgan barcha fikr va takliflar ushbu adminga yuboriladi."
        )
        try:
            await callback.message.edit_text(text=done_text, reply_markup=None)
        except Exception:
            await callback.message.answer(text=done_text)

        await callback.message.answer(
            "Super Admin boshqaruv paneli:",
            reply_markup=get_super_admin_main_keyboard(),
        )
        await callback.answer("✅ Admin qo‘shildi!")

        # Yangi qo'shilgan adminga xabar (Admin Panel tugmasi chiqarilmaydi!)
        try:
            await bot.send_message(
                chat_id=target_id,
                text=(
                    f"✅ Siz «<b>{escape_html(center_name)}</b>» botiga <b>Admin</b> sifatida qo‘shildingiz.\n"
                    "Endi foydalanuvchilardan kelgan fikr va takliflar sizga ushbu bot orqali yuborib boriladi."
                ),
            )
        except Exception as e:
            logger.warning(f"Yangi adminga ({target_id}) bildirishnoma yetkazilmadi: {e}")
    else:
        await callback.answer("Bu foydalanuvchi allaqachon admin!", show_alert=True)
        try:
            await callback.message.edit_text(
                text=f"ℹ️ Foydalanuvchi (<code>{target_id}</code>) allaqachon «<b>{escape_html(center_name)}</b>» admini.",
                reply_markup=None,
            )
        except Exception:
            pass

@router.callback_query(F.data == "cancel_add_admin", IsSuperAdminFilter())
async def callback_cancel_add_admin(callback: CallbackQuery):
    """Tasdiqlash bosqichida admin qo'shishni bekor qilish."""
    await callback.answer("Bekor qilindi.")
    try:
        await callback.message.edit_text(text="❌ Admin qo‘shish bekor qilindi.", reply_markup=None)
    except Exception:
        pass
    await callback.message.answer(
        "Super Admin boshqaruv paneli:",
        reply_markup=get_super_admin_main_keyboard(),
    )

@router.callback_query(F.data == "admin_delete_list", IsSuperAdminFilter())
async def show_delete_admin_list(callback: CallbackQuery, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """O'chirish uchun adminlar ro'yxatini chiqarish."""
    admins = await get_all_admins(bot_tag=bot_tag)
    non_super_admins = [a for a in admins if a.get("telegram_id") != SUPER_ADMIN_ID]

    if not non_super_admins:
        await callback.answer(f"«{center_name}» da o'chirish uchun oddiy adminlar mavjud emas.", show_alert=True)
        return

    kb = get_admin_delete_keyboard(admins=admins, super_admin_id=SUPER_ADMIN_ID)
    await callback.answer()
    await callback.message.edit_text(
        f"➖ <b>«{escape_html(center_name)}» bo'yicha o'chirmoqchi bo'lgan adminni tanlang:</b>\n\n"
        "<i>Eslatma: Super Admin o'zini o'chira olmaydi.</i>",
        reply_markup=kb,
    )

@router.callback_query(F.data.startswith("confirm_delete_admin_"), IsSuperAdminFilter())
async def process_delete_admin(
    callback: CallbackQuery,
    bot: Bot,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Adminni ro'yxatdan o'chirish amali."""
    try:
        admin_id_to_del = int(callback.data.split("_")[-1])
    except ValueError:
        await callback.answer("Noto'g'ri ID", show_alert=True)
        return

    if admin_id_to_del == SUPER_ADMIN_ID:
        await callback.answer("⚠️ Super Admin o'zini o'chira olmaydi!", show_alert=True)
        return

    success = await remove_admin(telegram_id=admin_id_to_del, bot_tag=bot_tag)
    if success:
        logger.info(f"Admin o'chirildi: {admin_id_to_del} [{bot_tag}]")
        await callback.answer(f"Admin {admin_id_to_del} o'chirildi!", show_alert=True)
    else:
        await callback.answer("Admin topilmadi yoki o'chirishda xatolik yuz berdi.", show_alert=True)

    admins = await get_all_admins(bot_tag=bot_tag)
    kb = get_admin_delete_keyboard(admins=admins, super_admin_id=SUPER_ADMIN_ID)
    try:
        await callback.message.edit_reply_markup(reply_markup=kb)
    except Exception:
        pass

@router.callback_query(F.data == "admin_back_to_menu", IsSuperAdminFilter())
async def back_from_admin_management(callback: CallbackQuery):
    """Admin boshqaruvidan Super Admin menyusiga qaytish."""
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer(
        "Super Admin boshqaruv paneli:",
        reply_markup=get_super_admin_main_keyboard(),
    )

# ==================== 3. BARCHA FIKRLAR (SUPER ADMIN) ====================

async def render_super_admin_feedback_page(page: int, bot_tag: str = "robbit", center_name: str = "O'quv markazi") -> tuple[str, int]:
    """Super Admin uchun fikrlar ro'yxatini to'liq foydalanuvchi ma'lumotlari bilan shakllantirish."""
    total_count = await get_total_feedback_count(bot_tag=bot_tag)
    if total_count == 0:
        return f"«{escape_html(center_name)}» bo'yicha hozircha hech qanday fikr kelib tushmagan.", 1

    total_pages = max(1, math.ceil(total_count / SUPER_FEEDBACK_PER_PAGE))
    current_page = max(1, min(page, total_pages))
    offset = (current_page - 1) * SUPER_FEEDBACK_PER_PAGE

    feedbacks = await get_all_feedback(
        limit=SUPER_FEEDBACK_PER_PAGE,
        offset=offset,
        include_user_info=True,
        bot_tag=bot_tag,
    )

    lines = [f"📨 <b>«{escape_html(center_name)}» FIKRLARI - {current_page}/{total_pages}</b>\n"]
    for fb in feedbacks:
        fb_id = fb["id"]
        raw_msg = str(fb["message"] or "")
        if len(raw_msg) > 500:
            raw_msg = raw_msg[:500] + "…"
        fb_msg = escape_html(raw_msg)
        fb_date = escape_html(fb["created_at"])
        u_id = fb.get("user_id", "Noma'lum")
        u_name = escape_html(fb.get("full_name") or "Noma'lum")
        u_username = f"@{escape_html(fb['username'])}" if fb.get("username") else "<i>Mavjud emas</i>"

        lines.append(
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📩 <b>Fikr #{fb_id}</b> | {fb_date}\n"
            f"👤 <b>Foydalanuvchi:</b> {u_name} (ID: <code>{u_id}</code>)\n"
            f"🔗 <b>Username:</b> {u_username}\n\n"
            f"<b>Matn:</b>\n{fb_msg}\n"
        )

    result = "\n".join(lines)
    if len(result) > 3950:
        result = result[:3940] + "\n…"
    return result, total_pages

@router.message(F.text == "📨 Barcha fikrlar", IsSuperAdminFilter())
async def show_super_admin_feedback_list(message: Message, state: FSMContext, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Super Admin uchun barcha fikrlarni ko'rish."""
    await state.clear()
    text, total_pages = await render_super_admin_feedback_page(page=1, bot_tag=bot_tag, center_name=center_name)
    kb = get_feedback_pagination_keyboard(page=1, total_pages=total_pages, prefix="super_fb")
    await message.answer(text=text, reply_markup=kb)

@router.callback_query(F.data.startswith("super_fb_page_"), IsSuperAdminFilter())
async def paginate_super_admin_feedback(callback: CallbackQuery, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Super admin pagination tugmasi bosilganda."""
    try:
        page = int(callback.data.split("_")[-1])
    except ValueError:
        await callback.answer()
        return

    text, total_pages = await render_super_admin_feedback_page(page=page, bot_tag=bot_tag, center_name=center_name)
    kb = get_feedback_pagination_keyboard(page=page, total_pages=total_pages, prefix="super_fb")

    try:
        await callback.message.edit_text(text=text, reply_markup=kb)
    except Exception as e:
        logger.debug(f"Paginationda xabarni yangilash shart emas: {e}")

    await callback.answer()

# ==================== 4. BOT SOZLAMALARI ====================

@router.message(F.text == "⚙️ Bot sozlamalari", IsSuperAdminFilter())
async def show_bot_settings(message: Message, state: FSMContext, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Bot sozlamalari menyusini ochish."""
    await state.clear()
    is_active = await is_feedback_active(bot_tag=bot_tag)
    status_text = "🟢 Yoqilgan (Qabul qilinmoqda)" if is_active else "🔴 O'chirilgan (Qabul to'xtatilgan)"
    schedule_text = get_weekly_schedule_info()

    text = (
        f"⚙️ <b>«{escape_html(center_name)}» SOZLAMALARI</b>\n\n"
        f"<b>Fikr qabul qilish holati:</b> {status_text}\n"
        f"<b>Avtomatik haftalik Excel hisobot:</b> 🟢 Faol ({escape_html(schedule_text)})\n\n"
        "Holatni o'zgartirish uchun quyidagi tugmani bosing:"
    )
    await message.answer(text=text, reply_markup=get_settings_keyboard(is_active))

@router.callback_query(F.data == "toggle_feedback_active", IsSuperAdminFilter())
async def callback_toggle_feedback(callback: CallbackQuery, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Fikr qabul qilishni yoqish yoki o'chirish."""
    new_state = await toggle_feedback_active(bot_tag=bot_tag)
    status_text = "🟢 Yoqilgan (Qabul qilinmoqda)" if new_state else "🔴 O'chirilgan (Qabul to'xtatilgan)"

    logger.info(f"Super Admin fikr qabul qilish holatini o'zgartirdi: {new_state} [{bot_tag}]")

    text = (
        f"⚙️ <b>«{escape_html(center_name)}» SOZLAMALARI</b>\n\n"
        f"<b>Fikr qabul qilish holati:</b> {status_text}\n\n"
        "Holat muvaffaqiyatli o'zgartirildi!"
    )
    await callback.answer(f"Holat: {'Yoqildi' if new_state else 'O\'chirildi'}")
    await callback.message.edit_text(text=text, reply_markup=get_settings_keyboard(new_state))

@router.callback_query(F.data == "settings_back_to_menu", IsSuperAdminFilter())
async def back_from_settings(callback: CallbackQuery):
    """Sozlamalardan qaytish."""
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer(
        "Super Admin boshqaruv paneli:",
        reply_markup=get_super_admin_main_keyboard(),
    )
