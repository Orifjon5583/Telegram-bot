import asyncio
import os
import sys
from pathlib import Path

# Root papkani sys.path ga qo'shish
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Test bazasi uchun muhit o'zgaruvchisini o'rnatish (soxta test qiymatlari)
os.environ["BOT_TOKEN"] = "123456789:TEST_TOKEN_FOR_VERIFICATION"
os.environ["SUPER_ADMIN_ID"] = "999888777"
os.environ["DB_PATH"] = "database/test_multi_bot.db"

from database.db import (
    init_db,
    upsert_user,
    get_total_users,
    add_admin,
    remove_admin,
    is_admin,
    save_feedback,
    get_all_feedback,
    get_weekly_feedback,
    get_weekly_report_summary,
    is_feedback_active,
    toggle_feedback_active,
    get_db_path,
)
from keyboards.user import get_user_main_keyboard
from keyboards.super_admin import get_super_admin_main_keyboard, get_confirm_add_admin_keyboard
from services.reports import (
    build_excel_report_file,
    format_weekly_report_caption,
    get_weekly_schedule_info,
    start_weekly_report_scheduler,
    _safe_excel_text,
)
from handlers.chat_id import _is_not_menu_or_cmd
from unittest.mock import MagicMock
from openpyxl import load_workbook
from utils.formatting import (
    escape_html,
    format_feedback_admin,
    format_feedback_super_admin,
)
from config import SUPER_ADMIN_ID

async def run_tests():
    print("=== MULTI-BOT TESTLARI BOSHLANDI ===")

    test_db = get_db_path()
    if test_db.exists():
        test_db.unlink()

    # 1. Baza initsializatsiyasi
    await init_db()
    assert test_db.exists(), "Baza fayli yaratilmadi!"
    print("[OK] 1. Baza initsializatsiyasi muvaffaqiyatli.")

    # 2. Super admin (test ID) ikkala markazda ham tanilishi
    assert SUPER_ADMIN_ID == 999888777
    assert await is_admin(SUPER_ADMIN_ID, bot_tag="robbit") is True
    assert await is_admin(SUPER_ADMIN_ID, bot_tag="najot") is True
    print(f"[OK] 2. Super Admin ({SUPER_ADMIN_ID}) har ikki markazda ham tanildi.")

    # 3. Foydalanuvchilarni alohida markazlar bo'yicha kiritish
    await upsert_user(telegram_id=111, username="robbit_user", full_name="Robbit Talabasi", bot_tag="robbit")
    await upsert_user(telegram_id=222, username=None, full_name="Najot Talabasi", bot_tag="najot")

    assert await get_total_users(bot_tag="robbit") == 1
    assert await get_total_users(bot_tag="najot") == 1
    print("[OK] 3. Foydalanuvchilar markazlar bo'yicha alohida saqlandi.")

    # 4. Admin qo'shish va izolyatsiya (Robbit vs Najot)
    assert await add_admin(telegram_id=333, added_by=SUPER_ADMIN_ID, bot_tag="robbit") is True
    assert await is_admin(333, bot_tag="robbit") is True
    assert await is_admin(333, bot_tag="najot") is False
    assert await remove_admin(SUPER_ADMIN_ID, bot_tag="robbit") is False
    assert await remove_admin(333, bot_tag="robbit") is True
    assert await is_admin(333, bot_tag="robbit") is False
    print("[OK] 4. Admin qo'shish/o'chirish va Super Admin himoyasi muvaffaqiyatli.")

    # 5. Fikrlar markazlar bo'yicha alohida saqlanishi
    await save_feedback(user_id=111, message="Robbit kursi zo'r", bot_tag="robbit")
    await save_feedback(user_id=222, message="Najot darsi a'lo", bot_tag="najot")

    robbit_fbs = await get_all_feedback(include_user_info=True, bot_tag="robbit")
    najot_fbs = await get_all_feedback(include_user_info=True, bot_tag="najot")
    assert len(robbit_fbs) == 1 and robbit_fbs[0]["username"] == "robbit_user"
    assert len(najot_fbs) == 1 and najot_fbs[0]["username"] is None and najot_fbs[0]["user_id"] == 222
    print("[OK] 5. Fikrlar markazlar bo'yicha to'g'ri saqlandi.")

    # 6. Admin xabari formati: username bo'lsa @username, bo'lmasa Chat ID!
    msg_with_user = format_feedback_admin(
        101, "Zo'r dars", center_name="Robbit", user_id=111, username="robbit_user", full_name="Robbit Talabasi"
    )
    assert "@robbit_user" in msg_with_user
    assert "Chat ID:" not in msg_with_user

    msg_without_user = format_feedback_admin(
        102, "Ajoyib", center_name="Najot Ta'lim", user_id=222, username=None, full_name="Najot Talabasi"
    )
    assert escape_html("Najot Ta'lim") in msg_without_user
    assert "<code>222</code>" in msg_without_user
    assert "Chat ID:" in msg_without_user
    print("[OK] 6. Admin xabari formati: username borida @username, yo'qida Chat ID ko'rsatildi.")

    # 7. Sozlamalar izolyatsiyasi
    await toggle_feedback_active(bot_tag="robbit")
    assert await is_feedback_active(bot_tag="robbit") is False
    assert await is_feedback_active(bot_tag="najot") is True
    await toggle_feedback_active(bot_tag="robbit")
    print("[OK] 7. Sozlamalar markazlar bo'yicha mustaqil ishlaydi.")

    # 8. Klaviaturalar tekshiruvi:
    # Oddiy user — faqat Fikr bildirish, Bot haqida, Chat ID olish
    user_kb = get_user_main_keyboard(is_admin=False, is_super_admin=False)
    user_btns = [btn.text for row in user_kb.keyboard for btn in row]
    assert set(user_btns) == {"✍️ Fikr bildirish", "ℹ️ Bot haqida", "🆔 Chat ID olish"}

    # Oddiy admin — Admin Panel ham, Super Admin Panel ham chiqmaydi!
    admin_kb = get_user_main_keyboard(is_admin=True, is_super_admin=False)
    admin_btns = [btn.text for row in admin_kb.keyboard for btn in row]
    assert set(admin_btns) == {"✍️ Fikr bildirish", "ℹ️ Bot haqida", "🆔 Chat ID olish"}

    # Super admin — faqat unga Super Admin Panel chiqadi (Admin Panel yo'q)
    super_user_kb = get_user_main_keyboard(is_admin=True, is_super_admin=True)
    super_user_btns = [btn.text for row in super_user_kb.keyboard for btn in row]
    assert "👑 Super Admin Panel" in super_user_btns
    assert "👨‍💼 Admin Panel" not in super_user_btns

    super_panel_kb = get_super_admin_main_keyboard()
    super_panel_btns = [btn.text for row in super_panel_kb.keyboard for btn in row]
    assert "➕ Admin qo‘shish" in super_panel_btns
    assert "📊 Haftalik hisobot (Excel)" in super_panel_btns

    confirm_kb = get_confirm_add_admin_keyboard(555444333)
    cb_datas = [btn.callback_data for row in confirm_kb.inline_keyboard for btn in row]
    assert "confirm_add_admin_555444333" in cb_datas
    assert "cancel_add_admin" in cb_datas
    print("[OK] 8. Klaviaturalar: Admin Panel yashirildi, Super Admin Panel faqat Super Adminga chiqdi, haftalik Excel tugmasi mavjud.")

    # 9. Haftalik Excel hisobot yaratish va ichki tarkibini tekshirish
    weekly_fbs = await get_weekly_feedback(bot_tag="robbit", days=7)
    weekly_summary = await get_weekly_report_summary(bot_tag="robbit", days=7)
    assert weekly_summary["weekly_feedback_count"] == 1
    assert weekly_summary["weekly_unique_senders"] == 1

    excel_path, period_str = build_excel_report_file(
        bot_tag="robbit",
        center_name="Robbit",
        feedbacks=weekly_fbs,
        summary=weekly_summary,
        mode="weekly",
    )
    assert excel_path.exists(), "Excel fayl yaratilmadi!"

    wb = load_workbook(excel_path)
    assert "Haftalik fikrlar" in wb.sheetnames
    assert "Umumiy statistika" in wb.sheetnames

    ws_fb = wb["Haftalik fikrlar"]
    assert ws_fb["D4"].value == "Robbit Talabasi"
    assert ws_fb["E4"].value == "@robbit_user"
    assert ws_fb["F4"].value == "111"
    assert ws_fb["G4"].value == "Robbit kursi zo'r"

    caption = format_weekly_report_caption("Robbit", period_str, weekly_summary, mode="weekly", is_scheduled=True)
    assert "AVTOMATIK HAFTALIK HISOBOT" in caption
    assert "Robbit" in caption
    wb.close()
    excel_path.unlink()
    print("[OK] 9. Haftalik Excel (.xlsx) hisoboti 2 ta varaq (Fikrlar + Statistika) bilan to'g'ri yaratildi.")

    # 10. Avtomatik haftalik scheduler, formula injection himoyasi va non-text Chat ID filtri
    assert _safe_excel_text("=SUM(A1:A5)") == "'=SUM(A1:A5)"
    assert _safe_excel_text("Oddiy matn") == "Oddiy matn"

    photo_msg = MagicMock(text=None)
    assert _is_not_menu_or_cmd(photo_msg) is True
    cmd_msg = MagicMock(text="/start")
    assert _is_not_menu_or_cmd(cmd_msg) is False
    btn_msg = MagicMock(text="✍️ Fikr bildirish")
    assert _is_not_menu_or_cmd(btn_msg) is False

    sched = start_weekly_report_scheduler([])
    job = sched.get_job("weekly_excel_report")
    assert job is not None and job.next_run_time is not None
    assert "Yakshanba" in get_weekly_schedule_info()
    sched.shutdown(wait=False)
    print(f"[OK] 10. Avtomatik haftalik scheduler faol (Keyingi: {job.next_run_time.strftime('%d.%m.%Y %H:%M')}) va xavfsizlik tekshirildi.")

    if test_db.exists():
        test_db.unlink()

    print("\n=== BARCHA 10 TA TEST MUVAFFAQIYATLI O'TDI! ===")

if __name__ == "__main__":
    asyncio.run(run_tests())
