# ig-clip-tools

ابزارهای شخصی برای آرشیو کلیپ‌های اینستاگرام و ساخت زیرنویس فارسی.

> **وضعیت فعلی:** کار روی ماشین لینوکس انجام می‌شود (CPU، بدون GPU). لپ‌تاپ ویندوزی
> فقط نسخه‌ی پشتیبان است و دیگر برای پردازش استفاده نمی‌شود؛ راهنمای قدیمی‌اش در
> `README-WINDOWS.md` مانده.

## ساختار

```
ig-clip-tools/
├── config/                      # تنظیمات + سکرت‌ها
│   ├── gallery-dl.json          # کانفیگ gallery-dl (کامیت می‌شود)
│   └── cookies.txt              # کوکی‌های مرورگر (سکرت، از گیت خارج)
├── data/                        # وضعیت و دیتای ابزارها
│   ├── archive.sqlite3          # آرشیو gallery-dl (پست‌های دانلودشده)
│   └── export/                  # خروجی‌های یک‌بارمصرف (rename-map و ...)
├── downloads/                   # فایل‌های دانلودشده
├── logs/                        # لاگ اجراها
├── lib/                         # کد مشترک بین ابزارها
│   ├── common.sh                # مسیرها + پروکسی برای اسکریپت‌های bash
│   ├── ig_common.py             # مسیرهای مشترک برای ابزارهای پایتون
│   └── media_paths.py           # مسیرها و جابه‌جایی حالت‌های کلیپ (inbox/detected/subtitled)
├── tools/                       # هر ابزار یک پوشه
│   ├── saved-downloader/        # دانلودر پست‌های Saved
│   └── subtitles/               # زیرنویس فارسی با Whisper فارسی (venv جدا + مدل)
├── vendor/                      # داده‌های بزرگ آفلاین (از گیت نمی‌آید)
│   ├── wheels/win_amd64/        # ویل‌های ویندوزی برای نصب بدون اینترنت
│   ├── wheels/linux/            # ویل‌های لینوکسی
│   └── manifest.sha256          # هش همه‌ی ویل‌ها
├── clips/                       # کلیپ‌ها (محتوا، از گیت نمی‌آید)
│   ├── inbox/                   # تازه‌ها، پردازش‌نشده
│   ├── detected/<lang>/         # زبان تشخیص داده شده، بدون زیرنویس
│   ├── subtitled/<lang>/        # زیرنویس‌دار (جفت ویدیو + srt)
│   ├── _reports/                # گزارش‌ها و لاگ‌های برگشت‌پذیر
│   └── _trash/                  # کنارگذاشته‌ها
├── make-bundle.sh               # ساخت بسته‌ی آفلاین ویندوز
├── move.sh                      # backup/restore فایل‌های خارج از گیت
├── README-WINDOWS.md            # راهنمای اجرا روی ویندوز
├── requirements.txt             # وابستگی‌های محیط اصلی
└── setup.sh                     # ساخت venv و نصب وابستگی‌ها
```

## راه‌اندازی

```bash
./setup.sh
```

`setup.sh` یک `.venv` می‌سازد و `requirements.txt` را نصب می‌کند. فایل `config/cookies.txt` را خودت
باید از مرورگر/دستگاه قبلی کپی کنی.

برای ابزار زیرنویس، محیطش جداست و مدل فارسی هم خودش دانلود می‌شود:

```bash
./setup.sh --all        # یا فقط: ./tools/subtitles/setup.sh
```

## اتکای به خود (self-contained)

پروژه باید بدون اینترنت و بدون هیچ اسکریپتی بیرون از پوشه‌ی خودش کار کند. سه لایه دارد:

| لایه | داخل گیت؟ | چه کسی می‌سازد |
|---|---|---|
| کد و اسکریپت‌ها | ✅ همه | — |
| `tools/subtitles/models/fa-turbo` (۷۸۱ مگ) | ❌ | `download-model.sh` یک‌بار، یا کپی از سیستم دیگر |
| `vendor/wheels/*` (نصب آفلاین) | ❌ | `make-wheels.sh` / `make-wheels.ps1` یک‌بار با اینترنت |
| `venv` و `.venv` | ❌ هرگز | `bootstrap.sh` / `bootstrap.ps1` روی هر سیستم |

`vendor/manifest.sha256` تنها فایلِ گیت‌شده از این‌هاست و هش ویل‌ها را نگه می‌دارد تا سالم بودنشان
قابل بررسی باشد.

### وضعیت فعلی (آخرین بررسی)

| مورد | وضعیت |
|---|---|
| `models/fa-turbo` | ✅ موجود (۷۸۱ مگ) |
| `vendor/wheels/win_amd64` | ⚠️ فقط ویل cuDNN (۶۶۶ مگ) |
| `vendor/wheels/linux` | ❌ خالی |
| ویل `nvidia-cublas-cu12` (۵۲۸ مگ) | ❌ نیست |
| ویل‌های پایتون (~۹۰ مگ) | ❌ نیستند |

یعنی: **اجرای پروژه همان‌طور که هست کار می‌کند** (venv موجود است)، ولی **ساخت venv از صفر
بدون اینترنت هنوز ممکن نیست**. برای رسیدن به اتکای کامل، یک‌بار با اینترنت:

```bash
./tools/subtitles/make-wheels.sh      # لینوکس → vendor/wheels/linux
```

```powershell
cd tools\subtitles; .\make-wheels.ps1  # ویندوز → vendor/wheels/win_amd64
```

هر دو اسکریپت `vendor/manifest.sha256` را خودشان به‌روز می‌کنند.

> **نکته‌ی مهم:** پوشه‌ی `nvidia\cublas\bin` داخل venv فعلیِ ویندوز دستی کپی شده و `dist-info`
> ندارد. پس تا وقتی ویل cublas دانلود نشده، `bootstrap.ps1` روی یک سیستم تازه سر کپی DLLها
> می‌ایستد؛ روی همین سیستم مشکلی ندارد.

## انتقال به سیستم دیگر

**هرگز پوشه‌های `venv` / `.venv` را کپی نکن.** مسیر مطلق پایتون و کتابخانه‌های باینری داخلشان
ثبت شده و بین سیستم‌ها (و حتی بین ویندوز و لینوکس) کار نمی‌کنند. روی مقصد خودشان ساخته می‌شوند.

کد و داده‌ها را کپی کن:

```bash
rsync -a --info=progress2 \
  --exclude '.venv/' \
  --exclude 'tools/subtitles/venv/' \
  --exclude '__pycache__/' \
  ./ user@host:~/projects/ig-clip-tools/
```

مدل (`tools/subtitles/models/fa-turbo`)، دانلودها، آرشیو و `config/cookies.txt` با همین
دستور منتقل می‌شوند. بعد روی مقصد:

```bash
./setup.sh --all                  # یا فقط: ./tools/subtitles/bootstrap.sh
```

اگر `vendor/wheels` را هم می‌خواهی همراه ببری (برای نصب کاملاً آفلاین)، آن را از exclude بیرون
بگذار؛ حجمش حدود ۱٬۴۰۰ مگ است. در غیر این صورت `bootstrap.sh` بدون ویل متوقف می‌شود و باید
یک‌بار `make-wheels.sh` را با اینترنت بزنی.

## گیت‌هاب و بسته‌ی داده

مخزن فقط کد و مستندات است. این‌ها عمداً در گیت نیستند: `tools/subtitles/models/`،
`vendor/wheels/`، `clips/`، `downloads/`، `logs/`، `data/`، `config/cookies.txt` و `.env`.
حجم کل تاریخ ریپو زیر ۱ مگ است.

```bash
git remote add origin git@github.com:<username>/ig-clip-tools.git
git push -u origin main
```

### جابه‌جایی فایل‌های حجیم (بدون git)

برای وقتی که فقط کد از گیت می‌آید و مدل/ویل/مدیا را باید جدا ببری:

```bash
./move.sh backup                      # models + wheels + data
./move.sh backup --with-secrets       # + .env، cookies، ig_settings
./move.sh backup --with-media         # + clips/ و downloads/
```

خروجی یک tar ساده (بدون فشرده‌سازی) در پوشه‌ی والد پروژه است:
`ig-clip-tools-backup-<stamp>.tar`. روی مقصد بعد از clone:

```bash
./move.sh restore ../ig-clip-tools-backup-<stamp>.tar
```

- پیش‌فرض فقط چیزهای لازم برای اجرا را می‌برد: مدل‌ها، `vendor/wheels` و `data/`.
- `.env` و کوکی‌ها فقط با `--with-secrets` می‌روند؛ کلیپ‌ها و دانلودها فقط با `--with-media`.
- فشرده‌سازی ندارد؛ حجم تقریباً برابر مدل‌هاست (~۹۳۵ مگ). برای انتقال روی LAN از
  `scp`/`rsync` استفاده کن؛ WireGuard ترافیک مصرف می‌کند.
- restore قبل از باز کردن، معتبر بودن tar و امن بودن مسیرها را چک می‌کند.

## ابزارها

### دانلود پست‌های Saved

```bash
./tools/saved-downloader/run.sh <ig_username>
./tools/saved-downloader/run.sh <ig_username> --post-range 1-20   # فقط ۲۰ پست اول
./tools/saved-downloader/run-full.sh <ig_username>                # با retry، داخل tmux
```

فایل‌ها در `downloads/` و آرشیو در `data/archive.sqlite3` ذخیره می‌شوند؛ اجرای دوباره چیزی را
دوباره دانلود نمی‌کند.

### چرخه‌ی کلیپ‌ها و زیرنویس

هر کلیپ سه حالت دارد و با اسکریپت‌ها بین آن‌ها جابه‌جا می‌شود:

```
clips/inbox  ──sort──▶  clips/detected/<lang>  ──زیرنویس──▶  clips/subtitled/<lang>
```

```bash
./tools/subtitles/sort.sh                    # inbox → detected/<lang> (۱۰ ثانیه از ابتدا)
./tools/subtitles/sort.sh --dry-run          # فقط گزارش، بدون جابه‌جایی
./tools/subtitles/deep-sort.sh               # detected/unknown را با کل ۶۰ ثانیه دوباره بررسی کن
./tools/subtitles/run.sh clips/detected/fa   # زیرنویس فارسی؛ در صورت موفقیت جفت به subtitled/fa می‌رود
./tools/subtitles/run.sh --random 1          # یک کلیپ تصادفی از detected
```

- **تشخیص زبان:** مدل `base-lid` روی برش ۱۰ ثانیه‌ای؛ احتمال زیر `0.6` → `detected/unknown/`.
  deep sort همان‌ها را با نمونه‌ی بلندتر (تا ۶۰ ثانیه) دوباره چک می‌کند و هرچه باز هم
  مشخص نشد، دست‌نخورده در `unknown` می‌ماند.
- **زیرنویس:** مدل `whisper-large-v3-turbo` فاین‌تیون‌شده روی فارسی (وزن CT2 int8) با
  `faster-whisper` و بدون مرحله‌ی alignment جدا. مدل فقط **یک‌بار** در هر اجرا لود می‌شود.
- خروجی `<اسم کلیپ>.<lang>.srt` است (با `--language auto` → `.auto.srt`). کلیپ‌های بی‌گفتار
  فایل `<اسم کلیپ>.subs-skip` می‌گیرند تا دوباره بررسی نشوند؛ `--force` برای بازسازی و
  `--no-move` برای ماندن در `detected` است. پایان هر اجرا:
  `finished: N ok, N already done, N no speech, N failed`.
- `run-en-gpu.cmd` و `run-gpu.cmd` فقط روی ویندوز/GPU معنی دارند؛ روی این ماشین همان
  `run.sh` کافی است (مدل `en-turbo` هم اینجا دانلود نشده).
- سرعت روی CPU این ماشین (۸ هسته): حدود **۱ تا ۱.۵ برابر طول کلیپ** با مدل فارسی.
  برای حجم زیاد در `tmux` اجرا کن.

مدل‌ها: `fa-turbo` (~۸۰۰ مگ، لازم) و `base-lid` (~۱۴۵ مگ، لازم برای sort). دانلود مدل فارسی:

```bash
./tools/subtitles/download-model.sh   # قابل ادامه؛ اگر موجود باشد رد می‌شود
```

### عنوان‌گذاری از روی محتوا

بعد از زیرنویس‌دار شدن، اسم کلیپ‌ها را می‌شود از روی متنشان بازسازی کرد (Gemini، با کش،
پیش‌فرض فقط پیش‌نمایش):

```bash
python3 tools/subtitles/rename_by_content.py             # پیش‌نمایش در clips/_reports/rename-preview.*
python3 tools/subtitles/rename_by_content.py --apply     # اعمال + لاگ برگشت‌پذیر
python3 tools/subtitles/rename_by_content.py --revert clips/_reports/rename-log-<stamp>.json
```

کلید API از `.env` (`GEMINI_API_KEY`) خوانده می‌شود. عنوان‌ها در
`clips/_reports/titles-cache.json` کش می‌شوند، پس اجرای دوباره هزینه‌ی API ندارد.

## اضافه‌کردن ابزار جدید

۱. یک پوشه بساز: `tools/<tool-name>/`
۲. اسکریپت bash را این‌طور شروع کن تا مسیرها و پروکسی آماده باشند:

   ```bash
   #!/usr/bin/env bash
   set -euo pipefail
   source "$(dirname "$0")/../../lib/common.sh"
   ```

   یا در پایتون:

   ```python
   import sys
   from pathlib import Path
   sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
   import ig_common as ig
   ```

۳. از `$DOWNLOADS_DIR`, `$DATA_DIR`, `$LOGS_DIR` (یا `ig.DOWNLOADS_DIR` و ...) استفاده کن، نه
   مسیرهای نسبی — این‌طور ابزار از هر جایی قابل اجراست.
۴. یک خط در همین README برایش بنویس.

## تنظیمات

- پروکسی پیش‌فرض `http://127.0.0.1:10808` است. برای تغییر:

  ```bash
  IG_PROXY=socks5://127.0.0.1:1080 ./tools/saved-downloader/run.sh <ig_username>
  ```

- تنظیمات gallery-dl در `config/gallery-dl.json` است (`sleep-request`، ویدیو/صدا و ...).
- محدودیت‌های اینستاگرام را جدی بگیر: دانلود با فاصله‌ی زمانی انجام می‌شود تا اکانت challenge
  نخورد.
