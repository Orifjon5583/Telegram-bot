# 🔒 Anonim Fikr Bildirish Telegram Boti (Multi-Bot + Haftalik Excel Hisobot)

Python va **Aiogram 3** asosida ishlab chiqilgan ko‘p-markazli (Multi-Bot) Telegram boti.

Bitta kod bazasi orqali ikkita o‘quv markaz boti parallel ishlaydi:
1. **Robbit**
2. **Najot Ta'lim**

---

## 📌 Asosiy imkoniyatlar

- **👤 Foydalanuvchi:** Oddiy menyu (`✍️ Fikr bildirish`, `ℹ️ Bot haqida`, `🆔 Chat ID olish`). Foydalanuvchiga jarayon anonim tarzda taqdim etiladi.
- **👨‍💼 Admin (Tasdiqlanganlar):** Admin paneli hech kimga chiqmaydi — Super Admin qo‘shgan adminlarga kelgan fikr va takliflar to‘g‘ridan-to‘g‘ri xabar sifatida boradi (yuboruvchining `@username` i, agar bo‘lmasa `Chat ID` si bilan).
- **👑 Super Admin (`SUPER_ADMIN_ID` — faqat bitta user):**
  - `➕ Admin qo‘shish`: Chat ID kiritilganda avval foydalanuvchi ma'lumotlarini ko‘rsatib, keyin `✅ Tasdiqlash` / `❌ Bekor qilish` so‘raydi.
  - `📊 Haftalik hisobot (Excel)` / `/report`: Oxirgi 7 kunlik barcha fikrlar, yuboruvchilar, sanalar va statistika **2 varaqli `.xlsx` Excel** fayl ko‘rinishida faqat Super Adminga yuboriladi.
  - **Avtomatik haftalik hisobot:** Har hafta belgilangan kun va vaqtda (standart: Yakshanba 20:00) har bir markaz uchun Excel hisobot avtomatik yuboriladi.
  - `📂 Barcha fikrlar arxivi (Excel)`: Istalgan vaqtda barcha davrlar bo‘yicha to‘liq Excel faylni yuklab olish.
  - `👥 Adminlarni boshqarish`, `📨 Barcha fikrlar`, `📊 Statistika`, `🆔 Chat ID olish`, `⚙️ Bot sozlamalari`.

---

## ⚙️ `.env` sozlamalari

```env
SUPER_ADMIN_ID=YOUR_TELEGRAM_ID

ROBBIT_BOT_TOKEN=YOUR_ROBBIT_BOT_TOKEN
ROBBIT_BOT_NAME=Robbit

NAJOT_BOT_TOKEN=YOUR_NAJOT_BOT_TOKEN
NAJOT_BOT_NAME=Najot Ta'lim

DB_PATH=database/anonim_bot.db

# Avtomatik haftalik Excel hisobot vaqti (sun=Yakshanba, mon=Dushanba, ...)
WEEKLY_REPORT_DAY=sun
WEEKLY_REPORT_HOUR=20
WEEKLY_REPORT_MINUTE=0
```

## 🛡️ Xavfsizlik choralari

- **Maxfiy kalitlar himoyasi:** `.env`, `*.db`, `logs/`, `reports/`, `*.xlsx` fayllari `.gitignore` orqali GitHub ga yuklanmaydi.
- **Anti-Flood & Rate Limiting:** `RateLimitMiddleware` (10 soniyada 12 so‘rov) va fikr yuborish cooldown/limit (20 soniya oraliq, 10 daqiqada maksimal 5 ta fikr, uzunlik 3–2000 belgi).
- **Inyeksiya himoyasi:** Barcha SQL so‘rovlar parametrlashtirilgan (`?`), HTML xabarlar `html.escape` bilan tozalanadi, Excel hujjatlari formula inyeksiyasidan (`=`, `+`, `-`, `@`) himoyalangan.
- **Qat'iy kirish nazorati (RBAC):** Super Admin paneli va buyruqlari faqat `SUPER_ADMIN_ID` uchun ishlaydi; oddiy adminlarga ham panel ochilmaydi.
- **SQLite WAL rejimi:** Ko‘p-botli parallel yozishda ma'lumotlar yaxlitligi ta'minlangan (`PRAGMA journal_mode=WAL`, `busy_timeout=5000`).

## 🚀 Ishga tushirish

```bash
pip install -r requirements.txt
python main.py
```

## 🧪 Testlar

```bash
python tests/test_app.py
python tests/test_chat_id.py
```
