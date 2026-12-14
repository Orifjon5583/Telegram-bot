from aiogram import Router, F
from aiogram.types import CallbackQuery

router = Router(name="admin")

# Admin paneli hech kimga chiqarilmaydi — tasdiqlangan adminlarga fikr va takliflar
# avtomatik ravishda to'g'ridan-to'g'ri xabar ko'rinishida yuboriladi.

@router.callback_query(F.data == "close_feedback_view")
async def close_feedback_view(callback: CallbackQuery):
    """Fikrlar ko'rinishini yopish."""
    try:
        await callback.message.delete()
    except Exception:
        await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Yopildi.")

@router.callback_query(F.data == "noop")
async def noop_callback(callback: CallbackQuery):
    """Faol bo'lmagan pagination tugmasi."""
    await callback.answer()
