# اجرا روی ویندوز (آفلاین)

> **این لپ‌تاپ بازنشسته شده و فقط نسخه‌ی پشتیبان پروژه است.** پردازش الان روی ماشین
> لینوکس انجام می‌شود؛ راهنمای اصلی `README.md` است. این فایل فقط برای وقتی است که
> بخواهی دوباره روی همان ویندوز کار کنی.

این پروژه برای سیستم دوم آماده شده: i5 نسل ۱۰ + GTX 1650. بدون اینترنت هم راه می‌افتد،
چون مدل و پکیج‌های پایتون از قبل داخل پوشه هستند (جزئیات و تنها کمبودِ باقی‌مانده را در بخش
«اتکای به خود» پایین‌تر ببین).

## قدم ۰ — روی همین سیستم (لینوکس) بسته را بساز

```bash
./make-bundle.sh                       # پوشه‌ی ../ig-clip-tools-portable
```

نتیجه به اندازه‌ی محتوای `vendor/wheels` است (الان ~۷۴۰ مگ، با ویل‌های کامل ~۲٬۳۰۰ مگ) و شامل این‌هاست:

```
ig-clip-tools-portable/
├── tools/subtitles/models/fa-turbo/   # مدل فارسی (۷۹۲ مگ) — از گیت نمی‌آید
├── tools/subtitles/models/base-lid/   # تشخیص زبان (۱۴۵ مگ) — برای sort.cmd
├── tools/subtitles/models/en-turbo/   # مدل انگلیسی large-v3-turbo (۱.۵ گیگ)
├── vendor/wheels/                     # هر ویل ویندوزی که داری (الان: cuDNN، ۶۶۶ مگ)
├── vendor/manifest.sha256             # هش همه‌ی ویل‌ها (برای بررسی سالم بودن)
├── tools/subtitles/bootstrap.ps1      # نصب و تعمیر، بدون اینترنت
├── tools/subtitles/setup-windows.cmd  # همان، برای دابل‌کلیک
├── tools/subtitles/run-gpu.cmd
├── tools/subtitles/run-en-gpu.cmd     # زیرنویس انگلیسی با en-turbo
├── tools/subtitles/sort.cmd           # quick sort (۱۰ ثانیه)
├── tools/subtitles/deep-sort.cmd      # deep sort (کل کلیپ تا ۶۰ ثانیه)
└── SHA256SUMS
```

پوشه را روی فلش کپی کن. (اگر بسته را نساختی: خود پوشه‌ی پروژه را کپی کن، ولی
`tools/subtitles/models/fa-turbo` (و در صورت وجود `base-lid`) و `vendor/wheels` را جداگانه داخلش بگذار.
`.venv` لینوکسی و `venv` ویندوزی را **کپی نکن**؛ مسیر پایتون داخلشان ثبت شده و بین
سیستم‌عامل‌ها کار نمی‌کنند.)

## قدم ۱ — ویندوز: پایتون

فقط **Python 3.13 64-bit** لازم است. اگر روی سیستم نبود، نصب‌کننده‌اش را از قبل روی فلش بگذار
(`python-3.13.x-amd64.exe`). در نصب، تیک `Add python.exe to PATH` را بزن؛ یا از `py -3.13` استفاده کن.

ffmpeg لازم **نیست** (ابزار خودش صدا را با کتابخانه‌ی PyAV می‌خواند).

## قدم ۲ — نصب آفلاین

در پوشه‌ی پروژه:

```bat
cd tools\subtitles
setup-windows.cmd
```

این کار `bootstrap.ps1` را صدا می‌زند: یک `venv` می‌سازد، پکیج‌ها را با
`--no-index --find-links vendor\wheels\win_amd64` نصب می‌کند (هیچ دانلودی انجام نمی‌شود)،
DLLهای CUDA را سر جای درست کپی می‌کند و در پایان وجود مدل و `get_cuda_device_count` را
تأیید می‌کند. هر وقت لازم شد دوباره اجرایش کن؛ idempotent است. گزینه‌ها:

```bat
setup-windows.cmd                      REM نصب یا تعمیر
setup-windows.cmd -Force               REM نصب مجدد همه‌ی پکیج‌ها
setup-windows.cmd -From D:\usb\ig-vendor   REM کپی vendor/ و models/ از جای دیگر
```

## قدم ۳ — ساختار پوشه‌ها

ساختار سه‌حالته زیر `clips\` (پوشه‌ها هنگام اجرا خودکار ساخته می‌شوند):

```
clips\
├── inbox\             # پردازش‌نشده (خام) — کلیپ‌های جدید را اینجا بریز
├── detected\          # تشخیص زبان شده، بدون زیرنویس
│   ├── fa\
│   ├── en\
│   ├── tr\
│   ├── az\
│   └── unknown\       # احتمال پایین / زبان نامشخص
├── subtitled\         # زیرنویس‌دار شده
│   └── fa\            # و بعداً en\, tr\, ...
├── _reports\          # گزارش JSON تشخیص زبان
└── _trash\            # چیزهای کنارگذاشته (قابل بازگشت)
```

پوشه‌های قدیمی `clips\saved` و `clips\downloaded` **دست نمی‌خورند**؛ فقط اگر لازم شد
با `--legacy` می‌شود رویشان اجرا کرد.

## قدم ۴ — اجرا

```bat
cd tools\subtitles

sort.cmd                             REM quick sort: inbox -> detected\<lang>  (۱۰ ثانیه از ابتدا)
sort.cmd --dry-run                   REM فقط گزارش، بدون جابه‌جایی
deep-sort.cmd                        REM deep sort: ۶۰ ثانیه در ۳ پنجره + رأی‌گیری
run-gpu.cmd "..\..\clips\detected\fa" REM زیرنویس فقط برای فارسی‌ها
subs-downloaded.cmd                  REM خودکار: sort + زیرنویس فارسی، detached
```

> quick sort برش ۱۰ ثانیه‌ای از ابتدای کلیپ و آستانه `0.6` دارد؛ پایین‌تر از آن به
> `detected\unknown\` می‌رود. گزارش کامل در `clips\_reports\language-*.json` است.

### deep sort — بررسی دوباره‌ی کلیپ‌های `unknown`

deep sort **کل صدای کلیپ (تا ۶۰ ثانیه، و برای کلیپ کوتاه‌تر همه‌ی آن)** را یک‌جا به مدل
می‌دهد؛ این‌طوری کلیپ‌های کوتاه هم کامل بررسی می‌شوند و مدل شانس بیشتری برای تشخیص دارد.

```bat
deep-sort.cmd                      REM همیشه detected\unknown را دوباره بررسی می‌کند
deep-sort.cmd --dry-run            REM اول فقط ببین، بدون جابه‌جایی
```

- همیشه از `clips\detected\unknown\` شروع می‌شود؛ لازم نیست `--source` بدهی.
- کل صدا تا ۶۰ ثانیه به مدل داده می‌شود (برای ۶۰ ثانیه، دو قطعه‌ی ۳۰ ثانیه‌ای داخلی).
- آستانه همان `0.6` است؛ کلیپی که باز هم مشخص نشد **در همان `unknown` می‌ماند** و
  جابه‌جا/تغییرنام نمی‌شود.
- کلیپ‌های فقط-موسیقی یا بی‌گفتار طبیعی است که در `unknown` بمانند؛ نیازی به وسواس نیست.
- گزینه‌ی `--seconds 120` برای شنیدن بیشتر (کندتر) یا `--min-lang-prob 0.5` برای سخت‌گیری کمتر.
- سریع‌تر از زیرنویس است: هر کلیپ حدود ۱-۲ ثانیه.

بعد از ساخت موفق زیرنویس، جفتِ ویدیو + srt خودکار به `subtitled\<lang>\` منتقل می‌شود
(با `--no-move` می‌شود غیرفعالش کرد).

### زیرنویس انگلیسی

مدل `large-v3-turbo` انگلیسی در `models\en-turbo` است و با یک دستور اجرا می‌شود:

```bat
run-en-gpu.cmd "..\..\clips\detected\en"
```

- خروجی `<اسم کلیپ>.en.srt` است و جفت ویدیو+srt به `clips\subtitled\en\` منتقل می‌شود.
- برای زبان‌های دیگر (مثلاً ترکی) همین الگو: یک مدل در `models\<lang>` و
  `run-gpu.cmd "...\detected\tr" --language tr --model models\<model>`.

خروجی برای فارسی `<اسم کلیپ>.fa.srt` (یا `.auto.srt` با `--language auto`) و برای هر زبان
دیگر `<اسم کلیپ>.<lang>.srt` است. کلیپ‌هایی که زیرنویس دارند یا `.subs-skip` گرفته‌اند در
اجرای بعدی رد می‌شوند؛ برای بازسازی `--force` بده.

## وضعیت GPU (کار می‌کند — روی GTX 1650)

پیش‌فرض CPU است، ولی GPU حدود **۴ برابر سریع‌تر** است. برای گرفتنِ بهترین نتیجه از
`run-gpu.cmd` استفاده کن (خودش `--device cuda --compute-type int8_float16` را ست می‌کند):

```bat
run-gpu.cmd "D:\clips\clip1.mp4"
run-gpu.cmd "D:\clips" --force
```

یا معادل دستی‌اش:

```bat
run.cmd "D:\clips\clip1.mp4" --device cuda --compute-type int8_float16
```

> **مهم:** `--compute-type` را `float16` نگذار. وزن‌های مدل `fa-turbo` از قبل int8 هستند و
> در حالت `float16` هر بار upcast می‌شوند: ۹۶ ثانیه در مقابل ۲۶ ثانیه برای یک کلیپ ۲۵۰ ثانیه‌ای.

اندازه‌گیری‌های واقعی (کلیپ ۲۵۰ ثانیه‌ای، ۴۳ فریم زیرنویس):

| دستگاه | compute type | زمان | اوج VRAM |
|---|---|---|---|
| GTX 1650 | `int8_float16` | **۲۶ ثانیه** | ۱۰۸۷ MiB |
| GTX 1650 | `float16` | ۹۶ ثانیه | ۱۸۸۷ MiB |
| CPU i5 (ویندوز) | `int8` | ۱۲۱ ثانیه | — |

### پیش‌نیازهای CUDA

`ctranslate2` فقط پوشه‌ی خودش را به DLL search path اضافه می‌کند، پس این فایل‌ها باید
**داخل `venv\Lib\site-packages\ctranslate2\`** باشند (نه در PATH):

- `cublas64_12.dll` + `cublasLt64_12.dll` + `cudart64_12.dll` — از `nvidia\cublas\bin`
- `cudnn64_9.dll` — از `nvidia\cudnn\bin`

هر چهار مورد را `bootstrap.ps1` خودکار از پکیج‌های نصب‌شده کپی می‌کند؛ هیچ فایل دستی یا
وابستگی به برنامه‌ی دیگری (مثل Ollama) لازم نیست. اگر ctranslate2 یا venv را از نو نصب کردی،
فقط `setup-windows.cmd` را دوباره اجرا کن.

اگر خطای `Library cublas64_12.dll is not found or cannot be loaded` گرفتی، یعنی این مرحله
اجرا نشده: `setup-windows.cmd -Force`.

نکته‌ی تسک منیجر: نمودار پیش‌فرض GPU فقط موتور **3D** را نشان می‌دهد و برای محاسبات CUDA
صفر می‌ماند. مرجع درست:

```powershell
nvidia-smi dmon -s um -d 1
```

## بررسی سلامت فایل‌ها (اختیاری)

در PowerShell، داخل پوشه‌ی بسته:

```powershell
Get-FileHash -Algorithm SHA256 tools\subtitles\models\fa-turbo\model.bin
# با مقدار داخل SHA256SUMS مقایسه کن
```

## به‌روزرسانی مدل یا پکیج‌ها

- مدل جدید: روی لینوکس `./tools/subtitles/download-model.sh <repo> --dest ...` و دوباره بسته بساز.
  برای به‌روزرسانی همان مدل پیش‌فرض از `--force` استفاده کن؛ بدون آن، اگر فایل‌ها کامل باشند
  اسکریپت بدون نیاز به اینترنت رد می‌شود.
- پکیج جدید: `tools/subtitles/requirements.txt` را عوض کن، بعد **روی ویندوز و با اینترنت**
  این را یک‌بار اجرا کن تا کش آفلاین به‌روز شود:

  ```powershell
  cd tools\subtitles
  .\make-wheels.ps1
  ```

  این کار همه‌ی ویل‌ها (شامل `nvidia-cublas-cu12` و `nvidia-cudnn-cu12` از
  `requirements-windows-cuda.txt`) را در `vendor\wheels\win_amd64` می‌گذارد. روی لینوکس
  معادلش `./tools/subtitles/make-wheels.sh` است که `vendor/wheels/linux` را می‌سازد.
  هر دو اسکریپت `vendor/manifest.sha256` را خودشان به‌روز می‌کنند؛ کاری دستی لازم نیست.

  ویل‌های بزرگ CUDA با `fetch_wheel.py` گرفته می‌شوند: ۸ اتصال موازی، قابل ادامه، با بررسی
  SHA256 و نمایش پیشرفت. چون `pip` هنگام قطعیِ شبکه در ریزیوم با `PermissionError` می‌میرد،
  برای این دو ویل استفاده نمی‌شود.

## اتکای به خود

پروژه باید بدون اینترنت و بدون هیچ فایلی بیرون از پوشه‌ی خودش کار کند:

| مورد | داخل گیت؟ | توضیح |
|---|---|---|
| کد و اسکریپت‌ها | ✅ | همه چیز |
| `tools\subtitles\models\fa-turbo` | ❌ | ۷۸۱ مگ، یک‌بار دانلود یا کپی |
| `tools\subtitles\models\base-lid` | ❌ | ۱۴۵ مگ، تشخیص زبان — لازم برای `sort.cmd` |
| `tools\subtitles\models\en-turbo` | ❌ | ۱.۵ گیگ، مدل انگلیسی — لازم برای `run-en-gpu.cmd` |
| `vendor\wheels\win_amd64` | ❌ | کش ویل برای نصب آفلاین |
| `vendor\manifest.sha256` | ✅ | هش ویل‌ها |
| `venv` و `.venv` | ❌ **هرگز** | روی هر سیستم خودش ساخته می‌شود |
| `clips\` | ❌ | محتوا، نه کد |

### وضعیت فعلی

| مورد | وضعیت |
|---|---|
| مدل `fa-turbo` | ✅ موجود |
| مدل `base-lid` | ✅ موجود روی این سیستم (برای سورتور) |
| مدل `en-turbo` | ✅ موجود روی این سیستم (large-v3-turbo، ۱.۵ گیگ) |
| `vendor\wheels\win_amd64` | ⚠️ فقط `nvidia_cudnn_cu12` (۶۶۶ مگ) |
| ویل `nvidia-cublas_cu12` (۵۲۸ مگ) | ❌ نیست |
| ویل‌های پایتون (~۹۰ مگ) | ❌ نیستند |

یعنی: **همین سیستم با venv فعلی کار می‌کند**، ولی **ساخت venv از صفر بدون اینترنت هنوز کامل
نیست**. با یک‌بار اجرای `.\make-wheels.ps1` (به‌همراه اینترنت) کامل می‌شود.

> پوشه‌ی `nvidia\cublas\bin` داخل venv فعلی دستی کپی شده و `dist-info` ندارد؛ پس تا وقتی ویل
> cublas دانلود نشده، `bootstrap.ps1` روی یک سیستم تازه سر کپی DLLها می‌ایستد.

### کپی نکردن venv

پوشه‌های `venv` / `.venv` را هیچ‌وقت بین سیستم‌ها (یا بین ویندوز و لینوکس) کپی نکن: مسیر مطلق
پایتون و DLLهای باینری داخلشان ثبت شده و خراب کار می‌کنند. روی سیستم مقصد یک‌بار
`setup-windows.cmd` (ویندوز) یا `./tools/subtitles/bootstrap.sh` (لینوکس) را بزن.

## همگام‌سازی دو سیستم

منبع اصلی گیت روی لینوکس است. ویندوز remote ندارد و با bundle همگام می‌شود (بدون
نیاز به گیت‌سرور یا اینترنت):

```bash
# لینوکس
git bundle create /tmp/ig.bundle --all
scp /tmp/ig.bundle winlaptop:'C:/Users/Sina/AppData/Local/Temp/ig.bundle'
```

```powershell
# ویندوز
cd C:\Users\Sina\projects\ig-clip-tools
git fetch C:\Users\Sina\AppData\Local\Temp\ig.bundle 'refs/heads/main:refs/remotes/linux/main'
git reset --hard refs/remotes/linux/main
git clean -fd
```

`git clean -fd` فقط فایل‌های untracked را پاک می‌کند؛ `vendor/wheels`، `models`، `venv` و
`clips` همه ignore شده‌اند و دست نمی‌خورند. در ویندوز `core.autocrlf=false` تنظیم شده تا
فایل‌ها بایت‌به‌بایت با لینوکس یکی بمانند.

### بررسی یکدستی دو سیستم

روی هر دو سیستم همین دستور باید **همان هش** را بدهد:

```bash
git ls-files -s | git hash-object --stdin
```

و `git status --porcelain` باید خالی باشد.

## ابزارهای دیگر پروژه روی ویندوز

اسکریپت‌های `tools/saved-downloader/*.sh` بشی هستند؛ روی ویندوز با Git Bash یا WSL اجرا
می‌شوند. نسخه‌ی PowerShell آن‌ها فعلاً ساخته نشده — اگر لازم شد بگو، پورتشان می‌کنم.
