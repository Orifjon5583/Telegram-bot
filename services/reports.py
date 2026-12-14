import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.exceptions import TelegramAPIError
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from config import SUPER_ADMIN_ID, get_center_by_bot_id
from database.db import (
    get_weekly_feedback,
    get_all_feedback_for_export,
    get_weekly_report_summary,
)
from utils.formatting import escape_html
from utils.logger import logger

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

_DAY_NAMES_UZ = {
    "mon": "Dushanba",
    "tue": "Seshanba",
    "wed": "Chorshanba",
    "thu": "Payshanba",
    "fri": "Juma",
    "sat": "Shanba",
    "sun": "Yakshanba",
}

def _safe_excel_text(value: Any) -> str:
    """Excel formula injection (=, +, -, @, tab, cr bilan boshlanuvchi matnlar) dan himoya."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text

def _parse_weekly_schedule() -> Tuple[str, int, int]:
    """Haftalik avtomatik hisobot jadvalini .env dan xavfsiz o'qish."""
    day_of_week = os.getenv("WEEKLY_REPORT_DAY", "sun").strip().lower()
    if day_of_week not in _DAY_NAMES_UZ:
        day_of_week = "sun"
    try:
        hour = max(0, min(23, int(os.getenv("WEEKLY_REPORT_HOUR", "20").strip())))
        minute = max(0, min(59, int(os.getenv("WEEKLY_REPORT_MINUTE", "0").strip())))
    except ValueError:
        hour, minute = 20, 0
    return day_of_week, hour, minute

def get_weekly_schedule_info() -> str:
    """Avtomatik haftalik hisobot jadvalini o'qishli ko'rinishda qaytarish."""
    day_of_week, hour, minute = _parse_weekly_schedule()
    day_uz = _DAY_NAMES_UZ.get(day_of_week, "Yakshanba")
    return f"Har {day_uz}, soat {hour:02d}:{minute:02d}"

def _format_display_dt(raw_dt: Optional[str]) -> str:
    """SQLite timestampini chiroyli dd.mm.yyyy HH:MM formatiga o'tkazish."""
    if not raw_dt:
        return "-"
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(str(raw_dt).strip(), fmt)
            return dt.strftime("%d.%m.%Y %H:%M") if "H" in fmt else dt.strftime("%d.%m.%Y")
        except ValueError:
            continue
    return str(raw_dt)

def build_excel_report_file(
    bot_tag: str,
    center_name: str,
    feedbacks: List[Dict[str, Any]],
    summary: Dict[str, Any],
    mode: str = "weekly",
) -> Tuple[Path, str]:
    """
    Haftalik (yoki to'liq) fikrlar va statistika bo'yicha chiroyli .xlsx Excel fayl yaratish.
    Qaytaradi: (file_path, period_str)
    """
    now = datetime.now()
    days = summary.get("days", 7)
    start_date = (now - timedelta(days=days)).strftime("%d.%m.%Y")
    end_date = now.strftime("%d.%m.%Y")
    period_str = f"{start_date} — {end_date}" if mode == "weekly" else f"Barcha davr ({end_date} gacha)"

    wb = Workbook()

    # Uslublar (Styles)
    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    title_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    subtitle_font = Font(name="Calibri", size=10, italic=True, color="333333")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="2F75B5", end_color="2F75B5", fill_type="solid")
    zebra_fill = PatternFill(start_color="F2F7FC", end_color="F2F7FC", fill_type="solid")
    section_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    bold_font = Font(name="Calibri", size=11, bold=True)
    regular_font = Font(name="Calibri", size=11)

    thin_side = Side(border_style="thin", color="D0D7DE")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # ==================== 1-VARAQ: FIKRLAR RO'YXATI ====================
    ws_fb = wb.active
    ws_fb.title = "Haftalik fikrlar" if mode == "weekly" else "Barcha fikrlar"

    report_title = (
        f"{center_name.upper()} — HAFTALIK FIKR VA TAKLIFLAR HISOBOTI"
        if mode == "weekly"
        else f"{center_name.upper()} — BARCHA FIKR VA TAKLIFLAR ARXIVI"
    )

    ws_fb.merge_cells("A1:G1")
    ws_fb["A1"] = report_title
    ws_fb["A1"].font = title_font
    ws_fb["A1"].fill = title_fill
    ws_fb["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws_fb.row_dimensions[1].height = 30

    ws_fb.merge_cells("A2:G2")
    ws_fb["A2"] = f"Hisobot davri: {period_str}  |  Yaratilgan vaqt: {now.strftime('%d.%m.%Y %H:%M')}  |  Jami: {len(feedbacks)} ta fikr"
    ws_fb["A2"].font = subtitle_font
    ws_fb["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws_fb.row_dimensions[2].height = 20

    headers = [
        "№",
        "Murojaat ID",
        "Qachon (Sana va vaqt)",
        "Kim tomonidan (Ism)",
        "Username",
        "Telegram Chat ID",
        "Fikr va taklif matni",
    ]
    ws_fb.append(headers)
    ws_fb.row_dimensions[3].height = 24
    for col_idx in range(1, len(headers) + 1):
        cell = ws_fb.cell(row=3, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = cell_border

    if feedbacks:
        for idx, fb in enumerate(feedbacks, start=1):
            row_num = 3 + idx
            dt_display = _format_display_dt(fb.get("local_created_at") or fb.get("created_at"))
            full_name = fb.get("full_name") or "Noma'lum"
            username = f"@{fb['username']}" if fb.get("username") else "Mavjud emas"
            chat_id = fb.get("user_id", "")
            msg_text = fb.get("message", "")

            row_vals = [
                idx,
                f"#{fb['id']}",
                dt_display,
                _safe_excel_text(full_name),
                username,
                str(chat_id),
                _safe_excel_text(msg_text),
            ]
            ws_fb.append(row_vals)

            for col_idx in range(1, len(headers) + 1):
                cell = ws_fb.cell(row=row_num, column=col_idx)
                cell.font = regular_font
                cell.border = cell_border
                if idx % 2 == 0:
                    cell.fill = zebra_fill
                if col_idx in (1, 2, 3, 6):
                    cell.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    else:
        ws_fb.merge_cells("A4:G4")
        empty_cell = ws_fb["A4"]
        empty_cell.value = "Ushbu davrda hech qanday fikr va taklif kelib tushmagan."
        empty_cell.font = subtitle_font
        empty_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws_fb.row_dimensions[4].height = 24

    col_widths = {1: 6, 2: 14, 3: 20, 4: 24, 5: 20, 6: 18, 7: 60}
    for col_idx, width in col_widths.items():
        ws_fb.column_dimensions[get_column_letter(col_idx)].width = width

    ws_fb.freeze_panes = "A4"
    if feedbacks:
        ws_fb.auto_filter.ref = f"A3:G{3 + len(feedbacks)}"

    # ==================== 2-VARAQ: UMUMIY STATISTIKA ====================
    ws_stat = wb.create_sheet(title="Umumiy statistika")

    ws_stat.merge_cells("A1:B1")
    ws_stat["A1"] = f"{center_name.upper()} — STATISTIKA"
    ws_stat["A1"].font = title_font
    ws_stat["A1"].fill = title_fill
    ws_stat["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws_stat.row_dimensions[1].height = 28

    stat_rows = [
        ("O‘quv markazi", center_name),
        ("Hisobot davri", period_str),
        ("Yaratilgan vaqt", now.strftime("%d.%m.%Y %H:%M")),
        ("Bu haftada bildirilgan fikrlar soni", summary.get("weekly_feedback_count", 0)),
        ("Bu haftada fikr bildirgan foydalanuvchilar", summary.get("weekly_unique_senders", 0)),
        ("Bu haftada qo‘shilgan yangi foydalanuvchilar", summary.get("weekly_new_users", 0)),
        ("Jami barcha vaqtdagi fikrlar", summary.get("total_feedback", 0)),
        ("Jami barcha foydalanuvchilar", summary.get("total_users", 0)),
        ("Adminlar soni", summary.get("admins_count", 0)),
    ]

    ws_stat.append(["Ko‘rsatkich", "Qiymat"])
    for col_idx in (1, 2):
        c = ws_stat.cell(row=2, column=col_idx)
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = cell_border
    ws_stat.row_dimensions[2].height = 22

    for i, (label, value) in enumerate(stat_rows, start=3):
        ws_stat.append([label, value])
        c1 = ws_stat.cell(row=i, column=1)
        c2 = ws_stat.cell(row=i, column=2)
        c1.font = bold_font
        c2.font = regular_font
        c1.border = cell_border
        c2.border = cell_border
        c1.alignment = Alignment(horizontal="left", vertical="center")
        c2.alignment = Alignment(horizontal="center", vertical="center")
        if i % 2 == 0:
            c1.fill = zebra_fill
            c2.fill = zebra_fill

    # Kunma-kun taqsimot
    daily_start_row = len(stat_rows) + 4
    ws_stat.merge_cells(start_row=daily_start_row, start_column=1, end_row=daily_start_row, end_column=2)
    sec_cell = ws_stat.cell(row=daily_start_row, column=1, value="KUNLIK TAQSIMOT (OXIRGI 7 KUN)")
    sec_cell.font = bold_font
    sec_cell.fill = section_fill
    sec_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws_stat.row_dimensions[daily_start_row].height = 24

    hdr_row = daily_start_row + 1
    ws_stat.cell(row=hdr_row, column=1, value="Sana").font = header_font
    ws_stat.cell(row=hdr_row, column=1).fill = header_fill
    ws_stat.cell(row=hdr_row, column=1).alignment = Alignment(horizontal="center", vertical="center")
    ws_stat.cell(row=hdr_row, column=1).border = cell_border

    ws_stat.cell(row=hdr_row, column=2, value="Fikrlar soni").font = header_font
    ws_stat.cell(row=hdr_row, column=2).fill = header_fill
    ws_stat.cell(row=hdr_row, column=2).alignment = Alignment(horizontal="center", vertical="center")
    ws_stat.cell(row=hdr_row, column=2).border = cell_border

    daily_breakdown = summary.get("daily_breakdown", [])
    if daily_breakdown:
        for offset, (day_str, cnt) in enumerate(daily_breakdown, start=1):
            r = hdr_row + offset
            c_day = ws_stat.cell(row=r, column=1, value=_format_display_dt(day_str))
            c_cnt = ws_stat.cell(row=r, column=2, value=cnt)
            c_day.font = regular_font
            c_cnt.font = bold_font
            c_day.alignment = Alignment(horizontal="center", vertical="center")
            c_cnt.alignment = Alignment(horizontal="center", vertical="center")
            c_day.border = cell_border
            c_cnt.border = cell_border
    else:
        r = hdr_row + 1
        ws_stat.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        c_empty = ws_stat.cell(row=r, column=1, value="Bu hafta fikrlar kelib tushmagan.")
        c_empty.font = subtitle_font
        c_empty.alignment = Alignment(horizontal="center", vertical="center")

    ws_stat.column_dimensions["A"].width = 42
    ws_stat.column_dimensions["B"].width = 28

    # Fayl nomi
    suffix = "haftalik_hisobot" if mode == "weekly" else "barcha_fikrlar"
    filename = f"{bot_tag}_{suffix}_{now.strftime('%Y-%m-%d_%H-%M')}.xlsx"
    file_path = REPORTS_DIR / filename
    wb.save(file_path)

    return file_path, period_str

def format_weekly_report_caption(
    center_name: str,
    period_str: str,
    summary: Dict[str, Any],
    mode: str = "weekly",
    is_scheduled: bool = False,
) -> str:
    """Excel fayl bilan birga yuboriladigan qisqa hisobot matni."""
    prefix = "🗓 <b>AVTOMATIK HAFTALIK HISOBOT</b>" if is_scheduled else (
        "📊 <b>HAFTALIK HISOBOT (EXCEL)</b>" if mode == "weekly" else "📂 <b>TO‘LIQ FIKRLAR ARXIVI (EXCEL)</b>"
    )
    return (
        f"{prefix}\n"
        f"🏢 <b>Markaz:</b> {escape_html(center_name)}\n"
        f"📅 <b>Davr:</b> {escape_html(period_str)}\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📨 <b>Bu haftadagi fikrlar:</b> {summary.get('weekly_feedback_count', 0)} ta\n"
        f"👤 <b>Fikr bildirganlar:</b> {summary.get('weekly_unique_senders', 0)} kishi\n"
        f"🆕 <b>Yangi foydalanuvchilar:</b> {summary.get('weekly_new_users', 0)} ta\n"
        f"📈 <b>Jami barcha fikrlar:</b> {summary.get('total_feedback', 0)} ta\n"
        f"👥 <b>Jami foydalanuvchilar:</b> {summary.get('total_users', 0)} ta\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "📎 <i>Barcha fikrlar, yuboruvchilar va vaqtlari Excel faylda keltirilgan.</i>"
    )

async def send_excel_report_to_super_admin(
    bot: Bot,
    bot_tag: str,
    center_name: str,
    mode: str = "weekly",
    is_scheduled: bool = False,
    days: int = 7,
) -> bool:
    """
    Haftalik (yoki to'liq) Excel hisobotni yaratib, FAQAT Super Adminga yuborish.
    """
    if not SUPER_ADMIN_ID:
        logger.warning("SUPER_ADMIN_ID belgilanmagani uchun Excel hisobot yuborilmadi.")
        return False

    file_path: Optional[Path] = None
    try:
        summary = await get_weekly_report_summary(bot_tag=bot_tag, days=days)
        if mode == "weekly":
            feedbacks = await get_weekly_feedback(bot_tag=bot_tag, days=days)
        else:
            feedbacks = await get_all_feedback_for_export(bot_tag=bot_tag)

        file_path, period_str = build_excel_report_file(
            bot_tag=bot_tag,
            center_name=center_name,
            feedbacks=feedbacks,
            summary=summary,
            mode=mode,
        )
        caption = format_weekly_report_caption(
            center_name=center_name,
            period_str=period_str,
            summary=summary,
            mode=mode,
            is_scheduled=is_scheduled,
        )

        kb = None
        if mode == "weekly":
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="📂 Barcha fikrlar arxivi (Excel)",
                        callback_data="export_all_excel",
                    )
                ]
            ])

        await bot.send_document(
            chat_id=SUPER_ADMIN_ID,
            document=FSInputFile(path=str(file_path), filename=file_path.name),
            caption=caption,
            reply_markup=kb,
        )
        logger.info(f"Excel hisobot ({mode}) [{center_name}] Super Adminga ({SUPER_ADMIN_ID}) yuborildi.")
        return True
    except TelegramAPIError as e:
        logger.error(f"Super Adminga Excel hisobot yuborishda Telegram xatoligi [{center_name}]: {e}")
        return False
    except Exception as e:
        logger.error(f"Excel hisobot yaratish/yuborishda xatolik [{center_name}]: {e}")
        return False
    finally:
        # Vaqtinchalik faylni yuborilgandan keyin tozalash
        if file_path and file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass

async def send_scheduled_weekly_reports(active_bots: List[Bot]) -> None:
    """Barcha faol botlar (Robbit va Najot Ta'lim) bo'yicha haftalik Excel hisobotni avtomatik yuborish."""
    logger.info("Avtomatik haftalik Excel hisobotlar yuborilmoqda...")
    for bot in active_bots:
        center = get_center_by_bot_id(bot.id)
        await send_excel_report_to_super_admin(
            bot=bot,
            bot_tag=center.tag,
            center_name=center.name,
            mode="weekly",
            is_scheduled=True,
        )

def start_weekly_report_scheduler(active_bots: List[Bot]):
    """
    Har hafta belgilangan kun va vaqtda (standart: Yakshanba 20:00)
    avtomatik haftalik Excel hisobot yuboruvchi scheduler ni ishga tushirish.
    """
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger

    day_of_week, hour, minute = _parse_weekly_schedule()

    scheduler = AsyncIOScheduler()
    job = scheduler.add_job(
        send_scheduled_weekly_reports,
        trigger=CronTrigger(day_of_week=day_of_week, hour=hour, minute=minute),
        args=[active_bots],
        id="weekly_excel_report",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=3600,
    )
    scheduler.start()

    next_run = getattr(job, "next_run_time", None)
    next_run_str = next_run.strftime("%d.%m.%Y %H:%M") if next_run else "-"
    schedule_str = get_weekly_schedule_info()
    logger.info(
        f"Haftalik avtomatik Excel hisobot jadvali ishga tushdi "
        f"({schedule_str} | Keyingi yuborish: {next_run_str})."
    )
    print(f">>> Avtomatik haftalik Excel hisobot faol: {schedule_str} (Keyingi: {next_run_str}) <<<")
    return scheduler
