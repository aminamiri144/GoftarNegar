<div dir="rtl">

# معماری گفتارنگار

این سند نقشهٔ سریع کد برای توسعه‌دهندگان است. هدف اصلی معماری، سادگی و **گم‌نشدن صدا** در برابر خطاهای شبکه است.

## نگاه کلی

گفتارنگار یک برنامهٔ دسکتاپ ویندوزی با پایتون و Tkinter است که در سینی سیستم زندگی می‌کند. کد در سه لایه سازمان‌دهی شده است:

| لایه | پوشه | مسئولیت |
| --- | --- | --- |
| رابط کاربری | `goftarnegar/ui/` | پنجرهٔ تنظیمات، ویزارد، نوار شناور، تم، فونت و آیکون سینی |
| هسته | `goftarnegar/core/` | ضبط صدا، رونویسی، صف پایدار، خروجی، استریم، هات‌کی و به‌روزرسان |
| سرویس‌دهنده‌ها | `goftarnegar/providers/` | آداپترهای OpenAI-compatible و HTTP سفارشی + مدیریت کلید API |

`goftarnegar/main.py` هماهنگ‌کنندهٔ اصلی است و `goftarnegar/config.py` و `goftarnegar/i18n.py` بین همهٔ لایه‌ها مشترک‌اند.

## جریان یک ضبط

```text
هات‌کی سراسری (core/hotkey.py)
        │
        ▼
ضبط صدا (core/recorder.py) ──► به‌روزرسانی موج نوار شناور (ui/floating_bar.py)
        │  WAV 16kHz mono
        ▼
رونویسی (core/transcriber.py) ──► آداپتر انتخاب‌شده (providers/)
        │
        ├── موفق ──► جای‌گذاری + کلیپ‌بورد (core/output.py) + تاریخچه (config.py)
        │
        └── ناموفق ──► صف پایدار (core/pending.py)
                              │
                              ├── تلاش دوبارهٔ دستی (نوار شناور / سینی سیستم)
                              └── تلاش دوبارهٔ خودکار با فاصلهٔ زمانی
```

## ماژول‌های کلیدی

- **`goftarnegar/main.py`:** کلاس `App`، صف رخدادها، چرخهٔ عمر پنجره‌ها، اتصال هات‌کی‌ها، هماهنگی worker‌ها و سرور سوکت تک‌نمونه‌ای.
- **`goftarnegar/core/recorder.py`:** ضبط ۱۶ کیلوهرتز مونو با `sounddevice` در حافظه و تولید WAV.
- **`goftarnegar/core/transcriber.py`:** انتخاب سرویس‌دهنده و مدل فعال، نگاشت خطاها به پیام‌های دوستانهٔ فارسی.
- **`goftarnegar/core/pending.py`:** ذخیرهٔ فایل‌های صوتی ناموفق زیر `%APPDATA%\GoftarNegar\pending` و پاک‌سازی خودکار پس از ۷۲ ساعت.
- **`goftarnegar/core/output.py`:** کپی در کلیپ‌بورد و جای‌گذاری در پنجرهٔ زیر نشانگر موس (یا پنجرهٔ شروع ضبط).
- **`goftarnegar/core/updater.py`:** خواندن آخرین Release از GitHub API، مقایسهٔ نسخه، دانلود نصب‌کننده و اجرای نصب بی‌صدا.
- **`goftarnegar/providers/registry.py`:** ساخت آداپتر و نگهداری کلیدها در Windows Credential Manager (یا متغیر محیطی `GOFTARNEGAR_KEY_*`).
- **`goftarnegar/ui/settings_ui.py`:** پنجرهٔ چهاربخشی تنظیمات؛ `provider_panel.py` و `wizard.py` زیرصفحه‌های آن هستند.
- **`goftarnegar/ui/theme.py` و `fonts.py`:** رنگ‌ها، ویجت‌های مشترک و ثبت فونت Vazirmatn در زمان اجرا.

## ذخیره‌سازی داده

همهٔ داده‌های کاربر در `%APPDATA%\GoftarNegar` قرار دارند:

| فایل / پوشه | محتوا |
| --- | --- |
| `settings.json` | تنظیمات کاربر (هات‌کی‌ها، میکروفون، زبان و…) |
| `providers.json` | تعریف سرویس‌دهنده‌ها و مدل‌ها (بدون کلید API) |
| `history.json` | تاریخچهٔ رونویسی‌ها |
| `pending/` | فایل‌های صوتی در انتظار رونویسی |

کلیدهای API جدا از این فایل‌ها و در Windows Credential Manager با نام سرویس `GoftarNegar` نگهداری می‌شوند.

## بسته‌بندی و انتشار

- **`packaging/GoftarNegar.spec`:** ساخت نسخهٔ onedir با PyInstaller؛ پوشهٔ `assets` داخل بسته کپی می‌شود و در زمان اجرا از `sys._MEIPASS/assets` خوانده می‌شود.
- **`packaging/installer.iss`:** ساخت نصب‌کنندهٔ per-user با Inno Setup 6؛ خروجی در `Output/GoftarNegar-Setup.exe`.
- **`.github/workflows/ci.yml`:** کامپایل و اجرای تست‌ها روی push و pull request.
- **`.github/workflows/build.yml`:** با push تگ‌های `v*` تست‌ها را اجرا می‌کند، نصب‌کننده و نسخهٔ قابل‌حمل را می‌سازد، `SHA256SUMS.txt` را تولید می‌کند و Release را منتشر می‌کند.

نسخهٔ فعلی در `goftarnegar/config.py` (`VERSION`) قرار دارد و `goftarnegar/__init__.py` آن را بازمی‌تاباند؛ هنگام انتشار نسخهٔ جدید، این مقدار باید هم‌زمان با تگ `vX.Y.Z` به‌روزرسانی شود.

</div>
