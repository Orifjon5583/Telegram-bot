from aiogram import Router, F, Bot
from aiogram.types import Message, BotCommand, BotCommandScopeChat
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import SUPER_ADMIN_ID
from keyboards.user import get_user_main_keyboard, get_cancel_keyboard
from services.feedback import process_feedback_submission
from database.db import is_feedback_active
from utils.formatting import escape_html

router = Router(name="user")

class FeedbackState(StatesGroup):
    waiting_for_text = State()

@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    bot: Bot,
    is_admin: bool = False,
    is_super_admin: bool = False,
    center_name: str = "O'quv markazi",
):
    """
    /start komandasi:
    Foydalanuvchidan hech narsa so'ralmaydi — oddiy menyu chiqadi:
    - Fikr bildirish
    - Bot haqida
    - Chat ID olish
    (Super Admin paneli faqat SUPER_ADMIN_ID ga ko'rinadi)
    """
    await state.clear()

    # Super Admin birinchi marta /start bosganda ham uning shaxsiy buyruqlari darhol o'rnatilsin
    if is_super_admin and SUPER_ADMIN_ID:
        try:
            await bot.set_my_commands(
                [
                    BotCommand(command="start", description="Botni ishga tushirish"),
                    BotCommand(command="superadmin", description="👑 Super Admin paneli"),
                    BotCommand(command="addadmin", description="➕ Yangi admin qo‘shish"),
                    BotCommand(command="report", description="📊 Haftalik Excel hisobot"),
                    BotCommand(command="feedback", description="Anonim fikr bildirish"),
                    BotCommand(command="about", description="Bot haqida ma'lumot"),
                    BotCommand(command="id", description="Joriy chat yoki xabar ID sini olish"),
                ],
                scope=BotCommandScopeChat(chat_id=SUPER_ADMIN_ID),
            )
        except Exception:
            pass

    greeting_text = (
        f"Assalomu alaykum!\n\n"
        f"«<b>{escape_html(center_name)}</b>» anonim fikr va takliflar qabul qilish botiga xush kelibsiz.\n"
        f"Ushbu bot orqali o‘z fikr va takliflaringizni anonim tarzda yuborishingiz hamda Chat ID raqamini olishingiz mumkin.\n\n"
        "Asosiy menyu:\n"
        "• ✍️ Fikr bildirish\n"
        "• ℹ️ Bot haqida\n"
        "• 🆔 Chat ID olish"
    )

    await message.answer(
        text=greeting_text,
        reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
    )

@router.message(F.text == "ℹ️ Bot haqida")
@router.message(Command("about"))
async def cmd_about(
    message: Message,
    state: FSMContext,
    is_admin: bool = False,
    is_super_admin: bool = False,
    center_name: str = "O'quv markazi",
):
    """Bot haqida ma'lumot."""
    await state.clear()
    about_text = (
        f"ℹ️ <b>«{escape_html(center_name)}» ANONIM FIKR BILDIRISH BOTI</b>\n\n"
        "🔹 <b>Maqsad:</b> Foydalanuvchilardan erkin, xolis va sifatli taklif hamda fikrlarni anonim tarzda qabul qilish.\n\n"
        "🔒 <b>Maxfiylik:</b>\n"
        "Sizning fikr va takliflaringiz anonim tarzda qabul qilinadi hamda mas'ul rahbariyat tomonidan ko‘rib chiqiladi.\n\n"
        "✍️ <b>Qanday foydalaniladi?</b>\n"
        "«✍️ Fikr bildirish» tugmasini bosing va o‘z fikringizni yozib yuboring. "
        "Siz istalgancha anonim fikr yuborishingiz mumkin!"
    )
    await message.answer(
        text=about_text,
        reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
    )

@router.message(F.text == "✍️ Fikr bildirish")
@router.message(Command("feedback"))
async def start_feedback(message: Message, state: FSMContext, bot_tag: str = "robbit", center_name: str = "O'quv markazi"):
    """Fikr bildirish jarayonini boshlash."""
    await state.clear()
    if not await is_feedback_active(bot_tag=bot_tag):
        await message.answer(
            f"⚠️ Hozirda «{escape_html(center_name)}» boti orqali fikrlar qabul qilish vaqtincha to'xtatilgan. "
            "Iltimos, keyinroq qayta urinib ko'ring."
        )
        return

    await state.set_state(FeedbackState.waiting_for_text)
    await message.answer(
        "Iltimos, o‘z fikr, taklif yoki mulohazangizni anonim tarzda yozib yuboring:\n\n"
        "<i>Bekor qilish uchun «❌ Bekor qilish» tugmasini bosing.</i>",
        reply_markup=get_cancel_keyboard(),
    )

@router.message(FeedbackState.waiting_for_text, F.text == "❌ Bekor qilish")
@router.message(StateFilter(None), F.text == "❌ Bekor qilish")
async def cancel_feedback(message: Message, state: FSMContext, is_admin: bool = False, is_super_admin: bool = False):
    """Fikr yuborishni bekor qilish."""
    await state.clear()
    await message.answer(
        "Murojaat yuborish bekor qilindi.",
        reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
    )

def _not_command(message: Message) -> bool:
    """Slash-buyruqlar (/start, /id, ...) fikr matni sifatida ketib qolmasligi uchun."""
    return not (message.text and message.text.startswith("/"))

@router.message(FeedbackState.waiting_for_text, F.text, _not_command)
async def submit_feedback_text(
    message: Message,
    state: FSMContext,
    bot: Bot,
    is_admin: bool = False,
    is_super_admin: bool = False,
    bot_tag: str = "robbit",
    center_name: str = "O'quv markazi",
):
    """Foydalanuvchi yuborgan matnli fikrni qabul qilish va qayta ishlash."""
    user = message.from_user
    if not user:
        return

    success, feedback_id, response_msg = await process_feedback_submission(
        bot=bot,
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        message_text=message.text,
        bot_tag=bot_tag,
        center_name=center_name,
    )

    await state.clear()

    if success:
        confirm_text = (
            f"✅ <b>Rahmat!</b> Sizning fikringiz «{escape_html(center_name)}» mas'ullariga "
            f"anonim tarzda muvaffaqiyatli yetkazildi.\n\n"
            f"<b>Murojaat raqami:</b> #{feedback_id}"
        )
        await message.answer(
            text=confirm_text,
            reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
        )
    else:
        await message.answer(
            text=f"⚠️ {response_msg}",
            reply_markup=get_user_main_keyboard(is_admin=is_admin, is_super_admin=is_super_admin),
        )

@router.message(FeedbackState.waiting_for_text, _not_command)
async def submit_feedback_non_text(message: Message):
    """Foydalanuvchi matndan boshqa format yuborganida ogohlantirish."""
    await message.answer(
        "Iltimos, fikringizni faqat <b>matn</b> ko'rinishida yozib yuboring.\n"
        "Bekor qilish uchun «❌ Bekor qilish» tugmasini bosing."
    )
