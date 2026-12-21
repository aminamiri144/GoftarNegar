<div dir="rtl">

# راهنمای مشارکت

از این‌که می‌خواهید به گفتارنگار کمک کنید سپاسگزاریم.

## گزارش مشکل

- ابتدا Issues موجود را جست‌وجو کنید.
- برای گزارش باگ، از قالب آمادهٔ «گزارش باگ» استفاده کنید و این موارد را بنویسید: نسخهٔ ویندوز، نسخهٔ برنامه، نوع نصب، مراحل بازتولید، رفتار مورد انتظار و متن خطا.
- در صورت امکان خروجی یا اسکرین‌شات اضافه کنید — **کلید API و اطلاعات شخصی را حذف کنید**.
- برای گزارش‌های امنیتی هرگز Issue عمومی باز نکنید؛ از [Security Advisories](../../security/advisories/new) استفاده کنید.

## راه‌اندازی محیط توسعه

<div dir="ltr">

```powershell
git clone https://github.com/aminamiri144/GoftarNegar.git
cd GoftarNegar
python -m pip install -r requirements.txt
python main.py
```

</div>

برای اجرای برنامه از طریق پکیج هم می‌توانید `python -m goftarnegar` را اجرا کنید.

## ارسال تغییر

1. مخزن را Fork و سپس Clone کنید.
2. یک شاخه با نام گویا بسازید (`fix/retry-queue`، `feat/hotkey-picker`).
3. تغییرات را کوچک و متمرکز نگه دارید.
4. تست‌ها را اجرا کنید (پایین را ببینید) و مسیرهای مرتبط را دستی بررسی کنید.
5. Pull Request با توضیح «چه» و «چرا» باز کنید.

## ساختار کد

- کد برنامه در پکیج `goftarnegar/` قرار دارد:
  - `goftarnegar/core/` — سرویس‌های هسته (ضبط، رونویسی، صف پایدار، خروجی، استریم، هات‌کی، به‌روزرسان)
  - `goftarnegar/ui/` — رابط کاربری Tkinter
  - `goftarnegar/providers/` — آداپترهای سرویس‌دهنده
- برای importها از مسیر کامل پکیج استفاده کنید: `from goftarnegar import config` یا `from goftarnegar.core.recorder import Recorder`.
- فایل‌های بسته‌بندی در `packaging/` و اسکریپت‌های کمکی در `scripts/` هستند.
- توضیح لایه‌ها و جریان داده در [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) آمده است.

## سبک کد

- Python 3.9+ (بدون سینتکس مخصوص 3.10+ مانند `X | Y` در زمان اجرا).
- کد رابط کاربری باید فارسی و راست‌چین بماند؛ رشته‌های انگلیسی فقط برای شناسه‌های فنی.
- هیچ کلید یا endpoint خصوصی را در کد قرار ندهید.
- برای رشته‌های کاربری از `i18n.t(...)` و برای نام نمایشی از `config.DISPLAY_NAME` استفاده کنید.
- هر رشتهٔ جدید را هم در فارسی و هم در انگلیسی `goftarnegar/i18n.py` اضافه کنید (تست پوشش ترجمه‌ها این را بررسی می‌کند).

## تست‌ها و ساخت

<div dir="ltr">

```powershell
python -m unittest discover -s tests -v
python scripts\test_api.py --file sample-fa.wav
```

</div>

برای بررسی ساخت بسته:

<div dir="ltr">

```powershell
python -m pip install pyinstaller
pyinstaller packaging\GoftarNegar.spec --noconfirm
```

</div>

## تست دستی پیشنهادی

- ضبط کوتاه و طولانی، شروع/توقف با هات‌کی
- قطع اینترنت وسط ارسال ← صدا باید در صف بماند و «تلاش دوباره» کار کند
- جای‌گذاری زیر نشانگر موس و کپی در کلیپ‌بورد
- تغییر هات‌کی با «ضبط شورتکات»
- بررسی ویزارد راه‌اندازی و تغییر زبان برنامه

## مجوز

با ارسال تغییر، موافقت می‌کنید که مشارکت شما تحت مجوز MIT این پروژه منتشر شود.

</div>
