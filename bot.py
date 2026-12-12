import os
import re
import json
import time
import base64
import random
import threading
from datetime import datetime, timezone, timedelta
import requests
from flask import Flask, request, abort
import telebot
from telebot import types, apihelper

# ==============================================================================
# ۱. تنظیمات و متغیرهای محیطی (Render Environment Variables)
# ==============================================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "123456789"))

# تنظیمات ذخیره‌سازی ابری در گیت‌هاب (برای جلوگیری از پاک شدن اطلاعات در پلن رایگان Render)
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "").strip()  # فرمت: username/repo_name
GITHUB_FILE_PATH = os.environ.get("GITHUB_FILE_PATH", "database.json").strip()
RENDER_EXTERNAL_URL = os.environ.get("RENDER_EXTERNAL_URL", "").strip()

# منطقه زمانی رسمی ایران: GMT+3:30
IRAN_TZ = timezone(timedelta(hours=3, minutes=30))

# تنظیم تایم‌اوت استاندارد و کوتاه برای جلوگیری از قفل شدن سوکت‌ها در Render
apihelper.CONNECT_TIMEOUT = 8
apihelper.READ_TIMEOUT = 15

# استفاده از threaded=False تا هیچ‌گاه با db_lock تداخل و بن‌بست (Deadlock) ایجاد نشود
bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
app = Flask(__name__)

# قفل همزمانی بازگشتی (RLock) برای جلوگیری کامل از بن‌بست در تردهای پس‌زمینه
db_lock = threading.RLock()
github_api_lock = threading.Lock()
user_states = {}  # ذخیره وضعیت فعلی کاربر در مراحل مختلف منوها

def get_iran_now():
    """دریافت زمان فعلی به وقت رسمی ایران (GMT+3:30)"""
    return datetime.now(IRAN_TZ)

def get_iran_time_str():
    """فرمت نمایشی تاریخ و ساعت به وقت ایران"""
    return get_iran_now().strftime("%Y-%m-%d %H:%M") + " GMT+3:30 (ایران)"

# ==============================================================================
# ۲. لیست کامل کشورها و حکومت‌های تاریخی جهان
# ==============================================================================
ALL_COUNTRIES = [
    "🇮🇷 ایران", "🇺🇸 ایالات متحده آمریکا", "🇷🇺 روسیه", "🇨🇳 چین", "🇬🇧 بریتانیا",
    "🇫🇷 فرانسه", "🇩🇪 آلمان", "🇯🇵 ژاپن", "🇰🇷 کره جنوبی", "🇰🇵 کره شمالی",
    "🇹🇷 ترکیه", "🇸🇦 عربستان سعودی", "🇦🇪 امارات متحده عربی", "🇮🇶 عراق", "🇸🇾 سوریه",
    "🇱🇧 لبنان", "🇯🇴 اردن", "🇵🇸 فلسطین", "🇮🇱 اسرائیل", "🇪🇬 مصر",
    "🇶🇦 قطر", "🇰🇼 کویت", "🇧🇭 بحرین", "🇴🇲 عمان", "🇾🇪 یمن",
    "🇦🇫 افغانستان", "🇵🇰 پاکستان", "🇮🇳 هند", "🇧🇩 بنگلادش", "🇱🇰 سری‌لانکا",
    "🇳🇵 نپال", "🇧🇹 بوتان", "🇲🇻 مالدیو", "🇲🇲 میانمار", "🇹🇭 تایلند",
    "🇻🇳 ویتنام", "🇱🇦 لائوس", "🇰🇭 کامبوج", "🇲🇾 مالزی", "🇸🇬 سنگاپور",
    "🇮🇩 اندونزی", "🇵🇭 فیلیپین", "🇧🇳 برونئی", "🇹🇱 تیمور شرقی", "🇲🇳 مغولستان",
    "🇰🇿 قزاقستان", "🇺🇿 ازبکستان", "🇹🇲 ترکمنستان", "🇹🇯 تاجیکستان", "🇰🇬 قرقیزستان",
    "🇦🇿 آذربایجان", "🇦🇲 ارمنستان", "🇬🇪 گرجستان", "🇺🇦 اوکراین", "🇧🇾 بلاروس",
    "🇵🇱 لهستان", "🇷🇴 رومانی", "🇳🇱 هلند", "🇧🇪 بلژیک", "🇨🇿 جمهوری چک",
    "🇬🇷 یونان", "🇵🇹 پرتغال", "🇸🇪 سوئد", "🇭🇺 مجارستان", "🇦🇹 اتریش",
    "🇨🇭 سوئیس", "🇧🇬 بلغارستان", "🇩🇰 دانمارک", "🇫🇮 فنلاند", "🇸🇰 اسلواکی",
    "🇳🇴 نروژ", "🇮🇪 ایرلند", "🇭🇷 کرواسی", "🇲🇩 مولداوی", "🇧🇦 بوسنی و هرزگوین",
    "🇦🇱 آلبانی", "🇱🇹 لیتوانی", "🇲🇰 مقدونیه شمالی", "🇸🇮 اسلوونی", "🇱🇻 لتونی",
    "🇪🇪 استونی", "🇲🇪 مونته‌نگرو", "🇱🇺 لوکزامبورگ", "🇲🇹 مالت", "🇮🇸 ایسلند",
    "🇦🇩 آندورا", "🇲🇨 موناکو", "🇱🇮 لیختن‌شتاین", "🇸🇲 سن‌مارینو", "🇻🇦 واتیکان",
    "🇮🇹 ایتالیا", "🇪🇸 اسپانیا", "🇨🇦 کانادا", "🇲🇽 مکزیک", "🇧🇷 برزیل",
    "🇦🇷 آرژانتین", "🇨🇴 کلمبیا", "🇨🇱 شیلی", "🇵🇪 پرو", "🇻🇪 ونزوئلا",
    "🇪🇨 اکوادور", "🇧🇴 بولیوی", "🇵🇾 پاراگوئه", "🇺🇾 اروگوئه", "🇬🇾 گویان",
    "🇸🇷 سورینام", "🇨🇺 کوبا", "🇭🇹 هائیتی", "🇩🇴 جمهوری دومینیکن", "🇯🇲 جامائیکا",
    "🇹🇹 ترینیداد و توباگو", "🇧🇸 باهاما", "🇧🇧 باربادوس", "🇱🇨 سنت لوسیا", "🇬🇩 گرنادا",
    "🇻🇨 سنت وینسنت", "🇦🇬 آنتیگوا و باربودا", "🇩🇲 دومینیکا", "🇰🇳 سنت کیتس و نویس", "🇬🇹 گواتمالا",
    "🇭🇳 هندوراس", "🇸🇻 السالوادور", "🇳🇮 نیکاراگوئه", "🇨🇷 کاستاریکا", "🇵🇦 پاناما",
    "🇧🇿 بلیز", "🇳🇬 نیجریه", "🇪🇹 اتیوپی", "🇨🇩 جمهوری دموکراتیک کنگو", "🇹🇿 تانزانیا",
    "🇲🇭 جزایر مارشال", "🇹🇻 تووالو", "🇳🇷 نائورو",
    # حکومت‌های تاریخی و باستانی جهان (حکومت‌های قدیمی)
    "🏛️ امپراتوری هخامنشی", "🏺 امپراتوری ساسانی", "⚔️ خلافت راشدین و اموی", "🕌 خلافت عباسی",
    "👑 امپراتوری عثمانی", "🦅 امپراتوری روم", "🏛️ یونان باستان و اسپارت", "🐎 امپراتوری مغول",
    "🔺 مصر باستان و فراعنه", "📜 تمدن بابل و سومر", "🐉 سلسله تانگ و هان چین", "☀️ امپراتوری اینکا",
    "🗿 تمدن مایا و آزتک", "🛡️ امپراتوری بیزانس", "🏰 امپراتوری تیموری", "🕌 امپراتوری صفویه"
]

# ==============================================================================
# ۳. مشخصات زرادخانه و سلاح‌ها (از ضعیف‌ترین تا قوی‌ترین + موشک‌های ایرانی)
# ==============================================================================
WEAPONS = {
    "w1": {"name": "💣 خمپاره ۶۰ میلی‌متری M224", "price": 120, "damage": 650, "daily_limit": 25},
    "w2": {"name": "💥 بمب خوشه‌ای MK-20 راکای", "price": 320, "damage": 1750, "daily_limit": 18},
    "w3": {"name": "🚀 موشک تاکتیکی MGM-140 ATACMS", "price": 750, "damage": 4400, "daily_limit": 12},
    "w4": {"name": "🛩 پهپاد رزمی MQ-9 ریپر", "price": 1350, "damage": 8200, "daily_limit": 10},
    "w5": {"name": "🛡️ سامانه توپخانه خودکششی PzH 2000", "price": 2100, "damage": 13000, "daily_limit": 7},
    "w6": {"name": "✈️ بمب‌افکن راهبردی B-2 Spirit", "price": 3200, "damage": 20500, "daily_limit": 5},
    "w7": {"name": "☄️ موشک بالستیک قاره‌پیما RS-28 سرمات", "price": 4600, "damage": 29500, "daily_limit": 3},
    "w8": {"name": "🚢 زیردریایی هسته‌ای کلاس اوهایو", "price": 6200, "damage": 39500, "daily_limit": 2},
    "w9": {"name": "⚡ جنگ‌افزار لیزری مداری و هایپرسونیک", "price": 7200, "damage": 45000, "daily_limit": 2},
    "w10": {"name": "☢️ کلاهک هیدروشیمی فوق‌سنگین TSAR-X", "price": 8500, "damage": 54000, "daily_limit": 1},
    # موشک‌های ایرانی (متعادل‌شده در بازه قیمت حدود ۳ کا و قدرت کمتر از کلاهک هیدروشیمی)
    "ir1": {"name": "🇮🇷🚀 موشک بالستیک فاتح-۱۱۰ / ذوالفقار", "price": 2600, "damage": 15500, "daily_limit": 8},
    "ir2": {"name": "🇮🇷🚀 موشک بالستیک قدر و عماد", "price": 3000, "damage": 18500, "daily_limit": 6},
    "ir3": {"name": "🇮🇷🚀 موشک بالستیک نقطه‌زن حاج‌قاسم", "price": 3400, "damage": 21500, "daily_limit": 5},
    "ir4": {"name": "🇮🇷🚀 موشک بالستیک سجیل دو‌مرحله‌ای", "price": 3800, "damage": 24500, "daily_limit": 4},
    "ir5": {"name": "🇮🇷⚡ موشک هایپرسونیک فتاح", "price": 4300, "damage": 28000, "daily_limit": 3},
    "ir6": {"name": "🇮🇷🚀 موشک راهبردی خرمشهر-۴ (خیبر)", "price": 4800, "damage": 31500, "daily_limit": 2},
}

INITIAL_POPULATION = 40000000     # جمعیت اولیه هر کشور: ۴۰ میلیون نفر
INITIAL_COINS = 1000              # موجودی اولیه بازیکن: ۱۰۰۰ کوین
DAILY_REWARD_COINS = 90           # پاداش روزانه
STATEMENT_REWARD_COINS = 25       # پاداش صدور بیانیه
REBUILD_COST_COINS = 100          # هزینه هر بار بازسازی کشور: ۱۰۰ کوین
REBUILD_POP_GAIN = 100000         # افزایش جمعیت در هر بار بازسازی: ۱۰۰,۰۰۰ نفر
REBUILD_ATTACK_COOLDOWN = 900     # ممنوعیت بازسازی پس از دریافت حمله: ۱۵ دقیقه (۹۰۰ ثانیه)
DAILY_LOOT_COIN_LIMIT = 30        # حداکثر دفعات دریافت غنیمت سکه روزانه از حملات
DAILY_COIN_TRANSFER_LIMIT = 5000  # سقف انتقال سکه در روز
ALLIANCE_CREATE_COST = 500        # هزینه تأسیس اتحاد جدید: ۵۰۰ کوین
ALLIANCE_MAX_MEMBERS = 8          # حداکثر اعضای هر اتحاد
UN_RESOLUTION_COST = 300          # هزینه ثبت قطعنامه در سازمان ملل: ۳۰۰ کوین
SANCTION_WEAPON_COST = 30000      # هزینه تحریم یک سلاح برای حریف: ۳۰,۰۰۰ کوین (۳۰ کا)
SANCTION_DURATION_SEC = 86400     # مدت زمان تحریم سلاح: ۲۴ ساعت (۸۶,۴۰۰ ثانیه)
LOAN_REPAYMENT_RATIO = 1.20       # ضریب بازپرداخت وام زیرساخت (۱۲۰٪ هزینه ساخت از محل درآمد ساعتی)
LOAN_INSTALLMENT_SHARE = 0.50     # سهم درآمد ساعتی برای بازپرداخت خودکار اقساط وام (۵۰٪ درآمد ساعتی)

# ==============================================================================
# ۳.۵. مشخصات زیرساخت‌های دولتی و اقتصادی (درآمد ساعتی در حد سلاح متوسط)
# ==============================================================================
STATE_BUILDINGS = {
    "b1": {
        "name": "🏭 کارخانه تولید قطعات صنعتی",
        "cost": 1000,
        "hourly_income": 150,
        "max_level": 10,
        "desc": "تولید انبوه کالا و قطعات پایه برای خزانه دولت"
    },
    "b2": {
        "name": "⛏️ معدن استخراج طلا و فلزات",
        "cost": 1800,
        "hourly_income": 280,
        "max_level": 8,
        "desc": "استخراج مستمر منابع معدنی با درآمد ساعتی پایدار"
    },
    "b3": {
        "name": "🛢️ پالایشگاه نفت و پتروشیمی",
        "cost": 2800,
        "hourly_income": 450,
        "max_level": 6,
        "desc": "فروش فرآورده‌های نفتی در سطح سلاح‌های متوسط"
    },
    "b4": {
        "name": "⚡ نیروگاه و مرکز فناوری پیشرفته",
        "cost": 4200,
        "hourly_income": 700,
        "max_level": 5,
        "desc": "تأمین انرژی و صادرات فناوری با سود ساعتی بالا"
    }
}
QUARTER_HOUR_SEC = 900             # بازه یک ربع: ۱۵ دقیقه (۹۰۰ ثانیه)
MAX_INCOME_ACCUMULATE_QUARTERS = 48  # حداکثر انباشت درآمد: ۴۸ ربع (معادل ۱۲ ساعت)

# ==============================================================================
# ۴. سیستم دیتابیس ابری متصل به GitHub (برای ماندگاری دائمی اطلاعات)
# ==============================================================================
db = {
    "users": {},          # اطلاعات بازیکنان: {str(user_id): {...}}
    "countries": {},      # وضعیت کشورها: {"🇮🇷 ایران": {"owner": user_id, "pop": 4000000, "destroyed": False}}
    "war_logs": [],       # تاریخچه جنگ‌ها
    "promo_codes": {},    # کدهای جایزه
    "alliances": {},      # اتحادها: {"ALL-1": {"name": "...", "leader": uid, "members": [uid], "invites": [uid], "treasury": 0}}
    "un_resolutions": [], # قطعنامه‌ها و مصوبات سازمان ملل
    "next_uid": 1001,     # شمارنده شناسه اختصاصی
    "next_ally_id": 1     # شمارنده شناسه اتحاد
}

github_file_sha = None
save_pending = False
last_github_push_ts = 0.0
LOCAL_BACKUP_FILE = "local_backup_db.json"

def init_default_countries():
    """مقداردهی اولیه وضعیت تمامی کشورها در صورت عدم وجود در دیتابیس"""
    for c_name in ALL_COUNTRIES:
        if c_name not in db["countries"]:
            db["countries"][c_name] = {
                "owner": None,
                "pop": INITIAL_POPULATION,
                "destroyed": False,
                "last_attacked_ts": 0
            }

def save_local_backup():
    """ذخیره نسخه پشتیبان محلی روی دیسک برای جلوگیری از از دست رفتن داده در لحظه ری‌استارت"""
    try:
        with db_lock:
            payload = json.dumps(db, ensure_ascii=False, indent=2)
        with open(LOCAL_BACKUP_FILE, "w", encoding="utf-8") as f:
            f.write(payload)
    except Exception as e:
        print(f"⚠️ خطا در ذخیره بکاپ محلی: {e}")

def load_local_backup_if_needed():
    """بارگذاری بکاپ محلی در صورت وجود"""
    if os.path.exists(LOCAL_BACKUP_FILE):
        try:
            with open(LOCAL_BACKUP_FILE, "r", encoding="utf-8") as f:
                loaded = json.loads(f.read())
            if isinstance(loaded, dict) and loaded.get("users"):
                with db_lock:
                    db.update(loaded)
                print("💾 بکاپ محلی بارگذاری شد.")
        except Exception as e:
            print(f"⚠️ خطا در خواندن بکاپ محلی: {e}")

def _fetch_latest_sha(headers):
    global github_file_sha
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    r_get = requests.get(url, headers=headers, timeout=15)
    if r_get.status_code == 200:
        github_file_sha = r_get.json().get("sha")
        return github_file_sha
    return None

def load_db_from_github():
    """بارگذاری اطلاعات ذخیره شده از فایل database.json در مخزن گیت‌هاب"""
    global db, github_file_sha
    load_local_backup_if_needed()

    if not GITHUB_TOKEN or not GITHUB_REPO:
        print("⚠️ هشدار: توکن یا مخزن گیت‌هاب تنظیم نشده است. اطلاعات در بکاپ محلی و حافظه ذخیره می‌شوند.")
        init_default_countries()
        return

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            github_file_sha = data["sha"]
            content = base64.b64decode(data["content"]).decode("utf-8")
            loaded = json.loads(content)
            with db_lock:
                db.update(loaded)
                init_default_countries()
            save_local_backup()
            print("✅ دیتابیس با موفقیت از GitHub بارگذاری شد.")
        elif resp.status_code == 404:
            print("ℹ️ فایل دیتابیس در GitHub یافت نشد؛ در حال ایجاد فایل جدید...")
            init_default_countries()
            push_db_to_github(force=True)
        else:
            print(f"❌ خطا در خواندن از GitHub: {resp.status_code} - {resp.text}")
            init_default_countries()
    except Exception as e:
        print(f"❌ استثناء در اتصال به GitHub: {e}")
        init_default_countries()

def push_db_to_github(force=False):
    """ارسال و بروزرسانی دیتابیس در مخزن گیت‌هاب با بازآوری خودکار SHA و تلاش مجدد"""
    global github_file_sha, last_github_push_ts
    save_local_backup()

    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False

    with github_api_lock:
        with db_lock:
            json_str = json.dumps(db, ensure_ascii=False, indent=2)

        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github.v3+json"
        }
        encoded_content = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")

        if not github_file_sha:
            _fetch_latest_sha(headers)

        for attempt in range(3):
            payload = {
                "message": f"Auto-backup game state at {get_iran_now().strftime('%Y-%m-%d %H:%M:%S')} IRST",
                "content": encoded_content
            }
            if github_file_sha:
                payload["sha"] = github_file_sha

            try:
                resp = requests.put(url, headers=headers, json=payload, timeout=20)
                if resp.status_code in [200, 201]:
                    github_file_sha = resp.json().get("content", {}).get("sha") or github_file_sha
                    last_github_push_ts = time.time()
                    print("☁️ دیتابیس در GitHub همگام‌سازی شد.")
                    return True
                elif resp.status_code in [409, 422]:
                    _fetch_latest_sha(headers)
                    time.sleep(1)
                else:
                    print(f"❌ خطا در ذخیره در GitHub (تلاش {attempt + 1}/3): {resp.status_code} - {resp.text}")
                    time.sleep(2)
            except Exception as e:
                print(f"⚠️ خطا در ارتباط با GitHub (تلاش {attempt + 1}/3): {e}")
                time.sleep(2)
    return False

def trigger_save(immediate=False):
    """علامت‌گذاری نیاز به ذخیره در چرخه ۵ دقیقه‌ای یا ارسال فوری توسط ادمین"""
    global save_pending
    save_local_backup()
    save_pending = True
    if immediate:
        threading.Thread(target=push_db_to_github, kwargs={"force": True}, daemon=True).start()

def background_sync_worker():
    """هر ۵ دقیقه (۳۰۰ ثانیه) یک‌بار در صورت تغییر اطلاعات، بکاپ را به گیت‌هاب ارسال می‌کند"""
    global save_pending
    while True:
        time.sleep(300)
        if save_pending:
            save_pending = False
            push_db_to_github(force=False)

def keep_alive_worker():
    """ارسال درخواست دوره‌ای به آدرس وب‌سرور Render تا سرویس در پلن رایگان خاموش نشود"""
    port = int(os.environ.get("PORT", 10000))
    local_url = f"http://127.0.0.1:{port}/health"
    external_url = RENDER_EXTERNAL_URL.rstrip("/") + "/health" if RENDER_EXTERNAL_URL else ""
    while True:
        time.sleep(240)  # هر ۴ دقیقه یک‌بار
        try:
            requests.get(local_url, timeout=5)
        except Exception:
            pass
        if external_url:
            try:
                requests.get(external_url, timeout=8)
            except Exception:
                pass

def quarter_hour_business_worker():
    """هر ۱۵ دقیقه (یک ربع) درآمد کسب‌وکارها را به صورت خودکار محاسبه و اقساط وام را کسر می‌کند"""
    while True:
        time.sleep(QUARTER_HOUR_SEC)
        try:
            any_changed = False
            with db_lock:
                for _, u_data in db.get("users", {}).items():
                    if not u_data.get("country"):
                        continue
                    hourly = calc_hourly_income(u_data)
                    if hourly <= 0:
                        continue
                    earned, elapsed_q, loan_paid = calc_pending_state_income(u_data)
                    if elapsed_q >= 1 and (earned > 0 or loan_paid > 0):
                        u_data["coins"] = u_data.get("coins", 0) + earned
                        u_data["last_income_ts"] = time.time()
                        any_changed = True
                if any_changed:
                    trigger_save()
        except Exception as e:
            print(f"⚠️ خطا در پردازش ربع‌ساعتی کسب‌وکارها: {e}")

# ==============================================================================
# ۵. توابع کمکی مدیریت کاربران و منوها
# ==============================================================================
def get_today_str():
    """تاریخ روز جاری به وقت رسمی ایران (GMT+3:30) برای ریست جوایز و سقف‌های روزانه"""
    return get_iran_now().strftime("%Y-%m-%d")

def is_user_banned(user_data):
    """بررسی وضعیت بن دائمی یا موقت کاربر"""
    until_ts = user_data.get("banned_until")
    if until_ts is None:
        return False, ""
    if until_ts == 0:
        return True, "بن دائمی"
    rem = until_ts - time.time()
    if rem > 0:
        mins = max(1, int((rem + 59) // 60))
        hours = mins // 60
        rem_mins = mins % 60
        if hours > 0:
            return True, f"بن موقت ({hours} ساعت و {rem_mins} دقیقه باقی‌مانده)"
        return True, f"بن موقت ({mins} دقیقه باقی‌مانده)"
    user_data["banned_until"] = None
    user_data["ban_reason"] = ""
    return False, ""

def parse_ban_duration(raw_str):
    """تبدیل رشته مدت بن (مثل 30m، 2h، 1d، perm) به ثانیه"""
    s = (raw_str or "").strip().lower()
    if s in ["perm", "permanent", "دائمی", "0"]:
        return None
    if len(s) >= 2 and s[-1] in ["m", "h", "d"] and s[:-1].isdigit():
        val = int(s[:-1])
        if val <= 0:
            return None
        unit = s[-1]
        if unit == "m":
            return val * 60
        if unit == "h":
            return val * 3600
        if unit == "d":
            return val * 86400
    if s.isdigit() and int(s) > 0:
        return int(s) * 60
    return "INVALID"

def ensure_user(tg_user):
    uid = str(tg_user.id)
    with db_lock:
        if uid not in db["users"]:
            custom_id = f"USR-{db['next_uid']}"
            db["next_uid"] += 1
            db["users"][uid] = {
                "custom_id": custom_id,
                "name": tg_user.first_name or "فرمانده",
                "username": f"@{tg_user.username}" if tg_user.username else "ندارد",
                "country": None,
                "alliance_id": None,
                "coins": INITIAL_COINS,
                "inventory": {w_key: 0 for w_key in WEAPONS},
                "kills": 0,
                "total_damage": 0,
                "last_daily": "",
                "buildings": {b_key: 0 for b_key in STATE_BUILDINGS},
                "last_income_ts": time.time(),
                "daily_coin_loot": {
                    "date": get_today_str(),
                    "count": 0
                },
                "banned_until": None,
                "ban_reason": "",
                "daily_transfers": {
                    "date": get_today_str(),
                    "coins": 0,
                    "weapons": {w_key: 0 for w_key in WEAPONS}
                }
            }
            trigger_save(immediate=True)
            return db["users"][uid], True

        if "banned_until" not in db["users"][uid]:
            db["users"][uid]["banned_until"] = None
            db["users"][uid]["ban_reason"] = ""
        if "daily_coin_loot" not in db["users"][uid]:
            db["users"][uid]["daily_coin_loot"] = {"date": get_today_str(), "count": 0}
        if "alliance_id" not in db["users"][uid]:
            db["users"][uid]["alliance_id"] = None
        if "alliances" not in db:
            db["alliances"] = {}
        if "un_resolutions" not in db:
            db["un_resolutions"] = []
        if "next_ally_id" not in db:
            db["next_ally_id"] = 1
        if "buildings" not in db["users"][uid]:
            db["users"][uid]["buildings"] = {b_key: 0 for b_key in STATE_BUILDINGS}
        if "last_income_ts" not in db["users"][uid]:
            db["users"][uid]["last_income_ts"] = time.time()
        return db["users"][uid], False

def ensure_alliance_chat(ainfo):
    """اطمینان از وجود ساختار تاریخچه چت برای اتحاد"""
    if "chat_messages" not in ainfo or not isinstance(ainfo["chat_messages"], list):
        ainfo["chat_messages"] = []
    return ainfo["chat_messages"]

def append_alliance_chat_message(ainfo, sender_user, sender_uid, text_content, kind="text"):
    """ثبت پیام جدید در تاریخچه چت اتحاد (نگهداری آخرین ۳۰ پیام)"""
    chat_list = ensure_alliance_chat(ainfo)
    sender_label = sender_user.get("country") or sender_user.get("name") or "فرمانده"
    packet = {
        "sender_uid": sender_uid,
        "sender_label": sender_label,
        "sender_custom_id": sender_user.get("custom_id", ""),
        "kind": kind,
        "text": text_content,
        "time_str": get_iran_time_str()
    }
    chat_list.append(packet)
    ainfo["chat_messages"] = chat_list[-30:]
    return packet

def calc_hourly_income(user_data):
    """محاسبه مجموع درآمد ساعتی زیرساخت‌های دولتی بازیکن"""
    buildings = user_data.get("buildings", {})
    total = 0
    for b_key, b_info in STATE_BUILDINGS.items():
        lvl = buildings.get(b_key, 0)
        total += lvl * b_info["hourly_income"]
    return total

def calc_pending_state_income(user_data):
    """محاسبه درآمد انباشته‌شده بر اساس تعداد ربع‌ساعت‌های گذشته (هر ۱۵ دقیقه) و کسر خودکار قسط وام"""
    hourly = calc_hourly_income(user_data)
    if hourly <= 0:
        return 0, 0, 0
    last_ts = user_data.get("last_income_ts", time.time())
    elapsed_quarters = max(0, int((time.time() - last_ts) // QUARTER_HOUR_SEC))
    capped_quarters = min(MAX_INCOME_ACCUMULATE_QUARTERS, elapsed_quarters)
    if capped_quarters <= 0:
        return 0, 0, 0

    quarter_income = hourly / 4.0
    gross_earned = int(quarter_income * capped_quarters)

    loan = user_data.get("infra_loan")
    loan_paid = 0
    if isinstance(loan, dict) and loan.get("remaining", 0) > 0 and gross_earned > 0:
        installment = min(loan["remaining"], max(1, int(gross_earned * LOAN_INSTALLMENT_SHARE)))
        loan["remaining"] -= installment
        loan_paid = installment
        if loan["remaining"] <= 0:
            user_data["infra_loan"] = None

    net_earned = max(0, gross_earned - loan_paid)
    return net_earned, capped_quarters, loan_paid

def get_active_loan_info(user_data):
    """دریافت اطلاعات وام فعال ساخت زیرساخت (در صورت وجود)"""
    loan = user_data.get("infra_loan")
    if isinstance(loan, dict) and loan.get("remaining", 0) > 0:
        return loan
    return None

def perform_soft_season_reset():
    """ریست کامل نقشه، کشورها، زرادخانه، زیرساخت‌ها و اتحادها با حفظ فقط کوین بازیکنان"""
    with db_lock:
        for c_name in ALL_COUNTRIES:
            db["countries"][c_name] = {
                "owner": None,
                "pop": INITIAL_POPULATION,
                "destroyed": False,
                "last_attacked_ts": 0
            }

        for uid_k, u_data in db.get("users", {}).items():
            saved_coins = u_data.get("coins", INITIAL_COINS)
            u_data["country"] = None
            u_data["alliance_id"] = None
            u_data["coins"] = saved_coins
            u_data["inventory"] = {w_key: 0 for w_key in WEAPONS}
            u_data["kills"] = 0
            u_data["total_damage"] = 0
            u_data["last_daily"] = ""
            u_data["buildings"] = {b_key: 0 for b_key in STATE_BUILDINGS}
            u_data["last_income_ts"] = time.time()
            u_data["infra_loan"] = None
            u_data["sanctions"] = {}
            u_data["daily_coin_loot"] = {"date": get_today_str(), "count": 0}
            u_data["daily_transfers"] = {
                "date": get_today_str(),
                "coins": 0,
                "weapons": {w_key: 0 for w_key in WEAPONS}
            }

        db["alliances"] = {}
        db["un_resolutions"] = []
        db["next_ally_id"] = 1
        db["war_logs"] = [
            f"🔄 **شروع فصل جدید نبرد جهانی!** تمامی کشورها با جمعیت ۴۰ میلیون نفر آزاد شدند و تنها کوین فرماندهان حفظ گردید.\n🕒 {get_iran_time_str()}"
        ]
        trigger_save(immediate=True)
    return len(db.get("users", {}))

def build_admin_panel_markup():
    """ساخت منوی شیشه‌ای پنل مدیریت ادمین"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🎟 ساخت کد جایزه", callback_data="adm:newcode"),
        types.InlineKeyboardButton("📣 اطلاعیه عمومی کد", callback_data="adm:sendcode"),
        types.InlineKeyboardButton("🎖 پیام فرماندهی کل", callback_data="adm:message"),
        types.InlineKeyboardButton("🚀 دادن موشک / سلاح", callback_data="adm:givem"),
        types.InlineKeyboardButton("🔨 بن کردن بازیکن", callback_data="adm:ban"),
        types.InlineKeyboardButton("✅ رفع بن (Unban)", callback_data="adm:unban"),
        types.InlineKeyboardButton("☁️ بکاپ فوری گیت‌هاب", callback_data="adm:backup"),
        types.InlineKeyboardButton("🔄 ریست فصل (حفظ فقط کوین)", callback_data="adm:reset_ask")
    )
    markup.add(types.InlineKeyboardButton("🔙 بستن پنل ادمین", callback_data="back_main"))
    return markup

def check_and_reset_daily_transfers(user_data):
    today = get_today_str()
    if "daily_transfers" not in user_data or user_data["daily_transfers"].get("date") != today:
        user_data["daily_transfers"] = {
            "date": today,
            "coins": 0,
            "weapons": {w_key: 0 for w_key in WEAPONS}
        }

def check_and_reset_daily_coin_loot(user_data):
    """ریست روزانه شمارنده غنیمت سکه از حملات به وقت ایران (سقف ۳۰ بار در روز)"""
    today = get_today_str()
    loot_info = user_data.get("daily_coin_loot")
    if not isinstance(loot_info, dict) or loot_info.get("date") != today:
        user_data["daily_coin_loot"] = {
            "date": today,
            "count": 0
        }

def find_user_by_custom_id(custom_id_str):
    target = custom_id_str.strip().upper()
    if not target.startswith("USR-"):
        target = f"USR-{target}"
    for uid, udata in db["users"].items():
        if udata["custom_id"].upper() == target:
            return uid, udata
    return None, None

def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🌍 کشورگیری"),
        types.KeyboardButton("🗺 کشورهای ثبت‌شده"),
        types.KeyboardButton("⚔️ حمله"),
        types.KeyboardButton("🚫 تحریم سلاح"),
        types.KeyboardButton("🏥 بازسازی کشور"),
        types.KeyboardButton("🏛 دولت و اقتصاد"),
        types.KeyboardButton("🏦 وام کسب‌وکار"),
        types.KeyboardButton("🤝 اتحادها"),
        types.KeyboardButton("🇺🇳 سازمان ملل"),
        types.KeyboardButton("👤 پروفایل کاربر"),
        types.KeyboardButton("🛒 خرید تجهیزات"),
        types.KeyboardButton("📢 صدور بیانیه"),
        types.KeyboardButton("🏆 رتبه‌بندی"),
        types.KeyboardButton("🎁 پاداش روزانه"),
        types.KeyboardButton("📰 گزارش جنگ‌ها"),
        types.KeyboardButton("🎟 کد جایزه"),
        types.KeyboardButton("💸 انتقال سکه و سلاح"),
        types.KeyboardButton("🏳️ خروج از کشور / تسلیم")
    )
    return markup

def get_back_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(types.KeyboardButton("🔙 بازگشت به منوی اصلی"))
    return markup

def requires_country(user_data):
    """بررسی اینکه آیا بازیکن کشوری را به عنوان حاکم ثبت کرده است یا خیر"""
    return bool(user_data.get("country"))

def send_country_required_msg(chat_id):
    """ارسال پیام هشدار یکپارچه برای بازیکنانی که هنوز کشوری نگرفته‌اند"""
    bot.send_message(
        chat_id,
        "🚫 **دسترسی محدود شده است!**\n"
        "تا زمانی که کشوری انتخاب نکرده‌اید، امکان استفاده از این بخش را ندارید.\n"
        "ابتدا از منوی اصلی روی **«🌍 کشورگیری»** بزنید و کشور خود را ثبت کنید.",
        parse_mode="Markdown",
        reply_markup=get_main_menu()
    )

def format_num(n):
    return f"{int(n):,}"

LINK_PATTERN = re.compile(
    r"(https?://|http?://|www\.|t\.me/|telegram\.me/|telegram\.dog/|[a-zA-Z0-9.-]+\.(?:ir|com|net|org|io|me|gg|tv|co|xyz|info|biz|online|site|app|link|pro|ru)(?:/|\b|$))",
    re.IGNORECASE
)

def contains_link(message, text_content=""):
    """بررسی وجود لینک در متن، کپشن یا entities پیام تلگرام"""
    if text_content and LINK_PATTERN.search(text_content):
        return True
    entities = []
    if getattr(message, "entities", None):
        entities.extend(message.entities)
    if getattr(message, "caption_entities", None):
        entities.extend(message.caption_entities)
    for ent in entities:
        if ent.type in ("url", "text_link"):
            return True
    return False

def send_no_link_warning(chat_id, reply_markup=None):
    """ارسال پیام هشدار یکپارچه هنگام تلاش کاربر برای ارسال لینک"""
    bot.send_message(
        chat_id,
        "🚫 **ارسال هرگونه لینک در ربات ممنوع است!**\n"
        "لطفاً پیام خود را بدون لینک و آدرس اینترنتی ارسال کنید.",
        parse_mode="Markdown",
        reply_markup=reply_markup or get_back_menu()
    )

def cleanup_expired_sanctions(user_data):
    """حذف خودکار تحریم‌های منقضی‌شده برای یک بازیکن"""
    sanctions = user_data.get("sanctions")
    if not isinstance(sanctions, dict):
        user_data["sanctions"] = {}
        return {}
    now_ts = time.time()
    expired_keys = [w_k for w_k, exp_ts in sanctions.items() if exp_ts <= now_ts]
    for w_k in expired_keys:
        del sanctions[w_k]
    return sanctions

def is_weapon_sanctioned(user_data, weapon_key):
    """بررسی اینکه آیا سلاح مشخص‌شده برای این بازیکن در تحریم فعال است یا خیر"""
    sanctions = cleanup_expired_sanctions(user_data)
    exp_ts = sanctions.get(weapon_key, 0)
    if exp_ts > time.time():
        rem_hours = max(1, int((exp_ts - time.time() + 3599) // 3600))
        return True, rem_hours
    return False, 0

# ==============================================================================
# ۶. دستورات کاربری و مدیریت ادمین
# ==============================================================================
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_states.pop(message.from_user.id, None)
    user_data, is_new = ensure_user(message.from_user)

    if is_new:
        try:
            admin_msg = (
                "🆕 **بازیکن جدید وارد میدان نبرد شد!**\n"
                f"👤 نام: {user_data['name']}\n"
                f"🔗 یوزرنیم: {user_data['username']}\n"
                f"🆔 شناسه اختصاصی: `{user_data['custom_id']}`\n"
                f"🔢 آیدی عددی: `{message.from_user.id}`\n"
                f"🕒 {get_iran_time_str()}"
            )
            bot.send_message(ADMIN_ID, admin_msg, parse_mode="Markdown")
        except Exception:
            pass

    country_status = user_data["country"] if user_data["country"] else "❌ هنوز کشوری انتخاب نکرده‌اید"
    text = (
        f"🎖 سلام فرمانده **{user_data['name']}** به بازی استراتژیک **نبرد جهانی** خوش آمدید!\n\n"
        f"🔑 **شناسه اختصاصی شما:** `{user_data['custom_id']}`\n"
        f"🏴 **کشور فعلی:** {country_status}\n"
        f"💰 **موجودی اولیه:** {format_num(user_data['coins'])} کوین\n"
        f"🕒 **ساعت رسمی سرور:** {get_iran_time_str()}\n\n"
        f"از منوی زیر فرمان خود را صادر کنید 👇"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=get_main_menu())

@bot.message_handler(commands=['admin'])
def handle_admin_panel(message):
    """باز کردن پنل مدیریت ادمین با دستور /admin"""
    if message.from_user.id != ADMIN_ID:
        return
    user_states.pop(message.from_user.id, None)
    with db_lock:
        total_users = len(db.get("users", {}))
        claimed_countries = sum(
            1 for c_info in db.get("countries", {}).values()
            if c_info.get("owner") and not c_info.get("destroyed")
        )
        total_allies = len(db.get("alliances", {}))

    panel_text = (
        "👑 **پنل مدیریت کل بازی جنگ جهانی**\n"
        "➖➖➖➖➖➖➖➖➖➖\n"
        f"👥 کل بازیکنان ثبت‌شده: **{total_users}** نفر\n"
        f"🏴 کشورهای اشغال‌شده: **{claimed_countries}** کشور\n"
        f"🛡️ اتحادهای فعال: **{total_allies}** اتحاد\n"
        f"👨‍👩‍👧‍👦 جمعیت پایه کشورها: **{format_num(INITIAL_POPULATION)}** نفر\n"
        f"🕒 {get_iran_time_str()}\n\n"
        "یکی از ابزارهای مدیریتی زیر را انتخاب کنید 👇"
    )
    bot.send_message(
        message.chat.id,
        panel_text,
        parse_mode="Markdown",
        reply_markup=build_admin_panel_markup()
    )

@bot.message_handler(commands=['backup'])
def admin_force_backup(message):
    """دستور ادمین برای گرفتن بکاپ فوری در گیت‌هاب و بررسی وضعیت"""
    if message.from_user.id != ADMIN_ID:
        return
    ok = push_db_to_github(force=True)
    if ok:
        bot.reply_to(
            message,
            f"✅ **بکاپ فوری با موفقیت در GitHub ذخیره شد!**\n"
            f"📁 مخزن: `{GITHUB_REPO}` (`{GITHUB_FILE_PATH}`)\n"
            f"🕒 {get_iran_time_str()}",
            parse_mode="Markdown"
        )
    else:
        bot.reply_to(
            message,
            "⚠️ بکاپ محلی ذخیره شد، اما ارسال به GitHub ناموفق بود. `GITHUB_TOKEN` و `GITHUB_REPO` را در Render بررسی کنید.",
            parse_mode="Markdown"
        )

@bot.message_handler(commands=['newcode'])
def admin_new_code(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) not in [4, 6]:
        weapons_help = "\n".join([f"`{k}` = {v['name']}" for k, v in WEAPONS.items()])
        bot.reply_to(
            message,
            "⚠️ **فرمت صحیح دستور:**\n"
            "• کد سکه‌ای:\n`/newcode نام_کد مقدار_کوین سقف_نفرات`\n"
            "• کد سکه و سلاح:\n`/newcode نام_کد مقدار_کوین سقف_نفرات کد_سلاح تعداد_سلاح`\n\n"
            "مثال:\n`/newcode WARPACK 1000 30 ir5 2`\n\n"
            f"📌 **کد سلاح‌ها و موشک‌های ایرانی:**\n{weapons_help}",
            parse_mode="Markdown"
        )
        return

    code_name = parts[1].upper()
    try:
        coins = int(parts[2])
        max_uses = int(parts[3])
        if coins < 0 or max_uses <= 0:
            raise ValueError()
    except ValueError:
        bot.reply_to(message, "❌ مقدار کوین (۰ یا بیشتر) و سقف نفرات (بزرگ‌تر از ۰) باید عدد صحیح باشند.")
        return

    weapon_key = None
    weapon_qty = 0
    if len(parts) == 6:
        w_candidate = parts[4].lower()
        if w_candidate not in WEAPONS:
            bot.reply_to(
                message,
                f"❌ کد سلاح `{parts[4]}` معتبر نیست! از کدهای موجود مثل `w1` تا `w10` یا `ir1` تا `ir6` استفاده کنید.",
                parse_mode="Markdown"
            )
            return
        try:
            weapon_qty = int(parts[5])
            if weapon_qty <= 0:
                raise ValueError()
        except ValueError:
            bot.reply_to(message, "❌ تعداد سلاح باید عدد صحیح و مثبت باشد.")
            return
        weapon_key = w_candidate

    with db_lock:
        db["promo_codes"][code_name] = {
            "coins": coins,
            "weapon": weapon_key,
            "weapon_qty": weapon_qty,
            "max_uses": max_uses,
            "used_by": []
        }
        trigger_save()

    reward_lines = []
    if coins > 0:
        reward_lines.append(f"💰 سکه: **{format_num(coins)}** کوین")
    if weapon_key and weapon_qty > 0:
        reward_lines.append(f"🚀 سلاح: **{weapon_qty} عدد {WEAPONS[weapon_key]['name']}**")
    if not reward_lines:
        reward_lines.append("🎁 جایزه ویژه")

    bot.reply_to(
        message,
        "✅ **کد جایزه ساخته شد!**\n"
        f"🎟 کد: `{code_name}`\n" +
        "\n".join(reward_lines) +
        f"\n👥 ظرفیت: {max_uses} نفر",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['sendcode', 'announcecode', 'promomsg'])
def admin_announce_promo(message):
    """ارسال عمومی اطلاعیه کد جایزه/تخفیف همراه با توضیحات برای تمام بازیکنان"""
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.reply_to(
            message,
            "⚠️ **فرمت صحیح دستور:**\n"
            "`/sendcode نام_کد توضیحات کد تخفیف`\n\n"
            "مثال:\n"
            "`/sendcode TSAR2026 ویژه ۲۰ نفر اول؛ شامل ۱۰۰۰ کوین و ۲ بمب هیدروشیمی!`",
            parse_mode="Markdown"
        )
        return

    code_name = parts[1].strip().upper()
    description = parts[2].strip()

    announcement_text = (
        "🎟 **اطلاعیه ویژه کد جایزه / تخفیف!**\n"
        "➖➖➖➖➖➖➖➖➖➖\n"
        f"🔑 **کد:** `{code_name}`\n"
        f"📝 **توضیحات:** {description}\n"
        f"🕒 {get_iran_time_str()}\n\n"
        "برای دریافت جایزه، از منوی اصلی روی **«🎟 کد جایزه»** بزنید و کد را وارد نمایید."
    )

    with db_lock:
        recipient_ids = list(db["users"].keys())

    def send_promo_broadcast(targets, msg_body):
        for target_uid_str in targets:
            try:
                bot.send_message(int(target_uid_str), msg_body, parse_mode="Markdown")
                time.sleep(0.05)
            except Exception:
                pass

    if recipient_ids:
        threading.Thread(
            target=send_promo_broadcast,
            args=(recipient_ids, announcement_text),
            daemon=True
        ).start()

    bot.reply_to(
        message,
        f"✅ اطلاعیه کد `{code_name}` در حال ارسال برای **{len(recipient_ids)}** بازیکن است.",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['ban'])
def admin_ban_user(message):
    """بن دائمی یا موقت کاربر با شناسه اختصاصی (USR-1002) یا آیدی عددی"""
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split(maxsplit=3)
    if len(parts) < 2:
        bot.reply_to(
            message,
            "⚠️ **فرمت صحیح دستور /ban:**\n"
            "• بن دائمی:\n`/ban USR-1002 perm دلیل_اختیاری`\n"
            "• بن موقت (دقیقه `m`، ساعت `h`، روز `d`):\n`/ban USR-1002 30m دلیل_اختیاری`\n"
            "`/ban USR-1002 2h دلیل_اختیاری`\n"
            "`/ban USR-1002 1d دلیل_اختیاری`",
            parse_mode="Markdown"
        )
        return

    target_raw = parts[1].strip()
    target_uid, target_data = find_user_by_custom_id(target_raw)
    if not target_data and target_raw.isdigit() and target_raw in db["users"]:
        target_uid = target_raw
        target_data = db["users"][target_uid]

    if not target_data or not target_uid:
        bot.reply_to(message, "❌ کاربری با این شناسه یا آیدی عددی یافت نشد.")
        return

    if int(target_uid) == ADMIN_ID:
        bot.reply_to(message, "❌ نمی‌توانید حساب ادمین را بن کنید.")
        return

    duration_arg = parts[2] if len(parts) >= 3 else "perm"
    parsed_sec = parse_ban_duration(duration_arg)

    if parsed_sec == "INVALID":
        reason = " ".join(parts[2:]).strip() if len(parts) >= 3 else "تخلف از قوانین بازی"
        until_ts = 0
        duration_label = "دائمی"
    elif parsed_sec is None:
        reason = parts[3].strip() if len(parts) >= 4 else "تخلف از قوانین بازی"
        until_ts = 0
        duration_label = "دائمی"
    else:
        reason = parts[3].strip() if len(parts) >= 4 else "تخلف از قوانین بازی"
        until_ts = time.time() + parsed_sec
        duration_label = duration_arg.lower()

    with db_lock:
        target_data["banned_until"] = until_ts
        target_data["ban_reason"] = reason
        trigger_save()

    bot.reply_to(
        message,
        f"🔨 کاربر **{target_data['name']}** (`{target_data['custom_id']}`) بن شد!\n"
        f"⏳ مدت بن: **{duration_label}**\n"
        f"📝 دلیل: {reason}",
        parse_mode="Markdown"
    )

    try:
        bot.send_message(
            int(target_uid),
            f"🚫 **حساب شما در بازی مسدود شد!**\n"
            f"⏳ مدت مسدودیت: **{duration_label}**\n"
            f"📝 دلیل: {reason}",
            parse_mode="Markdown"
        )
    except Exception:
        pass

@bot.message_handler(commands=['unban'])
def admin_unban_user(message):
    """رفع بن کاربر با شناسه اختصاصی یا آیدی عددی"""
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, "⚠️ فرمت صحیح: `/unban USR-1002`", parse_mode="Markdown")
        return

    target_raw = parts[1].strip()
    target_uid, target_data = find_user_by_custom_id(target_raw)
    if not target_data and target_raw.isdigit() and target_raw in db["users"]:
        target_uid = target_raw
        target_data = db["users"][target_uid]

    if not target_data:
        bot.reply_to(message, "❌ کاربر یافت نشد.")
        return

    with db_lock:
        target_data["banned_until"] = None
        target_data["ban_reason"] = ""
        trigger_save()

    bot.reply_to(
        message,
        f"✅ مسدودیت کاربر **{target_data['name']}** (`{target_data['custom_id']}`) برداشته شد.",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['givem'])
def admin_give_missile(message):
    """دستور ادمین برای دادن تعداد مشخصی موشک یا سلاح به یک کاربر"""
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split()
    if len(parts) != 4:
        weapons_list = "\n".join([f"`{k}` ⬅️ {v['name']}" for k, v in WEAPONS.items()])
        bot.reply_to(
            message,
            "⚠️ **فرمت صحیح دستور /givem:**\n"
            "`/givem شناسه_کاربر کد_موشک_یا_سلاح تعداد`\n\n"
            "**مثال:**\n"
            "`/givem USR-1002 ir5 3`\n"
            "`/givem USR-1002 ir6 2`\n\n"
            f"📌 **لیست کد موشک‌ها و سلاح‌ها:**\n{weapons_list}",
            parse_mode="Markdown"
        )
        return

    target_raw = parts[1].strip()
    w_key = parts[2].strip().lower()
    try:
        qty = int(parts[3].strip())
        if qty <= 0:
            raise ValueError()
    except ValueError:
        bot.reply_to(message, "❌ تعداد موشک باید عدد صحیح و بزرگ‌تر از صفر باشد.")
        return

    if w_key not in WEAPONS:
        bot.reply_to(
            message,
            f"❌ کد موشک/سلاح `{parts[2]}` نامعتبر است! (مثال موشک ایرانی: `ir1` تا `ir6`)",
            parse_mode="Markdown"
        )
        return

    target_uid, target_data = find_user_by_custom_id(target_raw)
    if not target_data and target_raw.isdigit() and target_raw in db["users"]:
        target_uid = target_raw
        target_data = db["users"][target_uid]

    if not target_data or not target_uid:
        bot.reply_to(message, "❌ کاربری با این شناسه (`USR-...`) یا آیدی عددی یافت نشد.", parse_mode="Markdown")
        return

    w_info = WEAPONS[w_key]
    with db_lock:
        inv = target_data.setdefault("inventory", {k: 0 for k in WEAPONS})
        inv[w_key] = inv.get(w_key, 0) + qty
        new_total = inv[w_key]
        trigger_save()

    bot.reply_to(
        message,
        f"✅ **{qty} عدد {w_info['name']}** (`{w_key}`) به **{target_data['name']}** (`{target_data['custom_id']}`) داده شد!\n"
        f"📦 موجودی فعلی این سلاح نزد کاربر: **{new_total}** عدد",
        parse_mode="Markdown"
    )

    try:
        bot.send_message(
            int(target_uid),
            f"🚀 **محموله ویژه از طرف فرماندهی کل!**\n"
            f"تعداد **{qty} عدد {w_info['name']}** به زرادخانه شما اضافه شد.\n"
            f"📦 موجودی فعلی شما از این سلاح: **{new_total}** عدد",
            parse_mode="Markdown"
        )
    except Exception:
        pass

@bot.message_handler(commands=['message', 'msg'])
def admin_command_message(message):
    """ارسال پیام رسمی از طرف فرماندهی کل به همه بازیکنان یا یک بازیکن خاص"""
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.reply_to(
            message,
            "⚠️ **فرمت صحیح دستور /message:**\n"
            "• ارسال پیام از طرف فرماندهی به **همه بازیکنان**:\n"
            "`/message all متن پیام فرماندهی`\n\n"
            "• ارسال پیام از طرف فرماندهی به **یک بازیکن خاص**:\n"
            "`/message USR-1002 متن پیام فرماندهی`",
            parse_mode="Markdown"
        )
        return

    target_spec = parts[1].strip()
    body_text = parts[2].strip()

    formatted_msg = (
        "🎖 **پیام رسمی از طرف فرماندهی کل**\n"
        "➖➖➖➖➖➖➖➖➖➖\n"
        f"{body_text}\n"
        "➖➖➖➖➖➖➖➖➖➖\n"
        f"🕒 {get_iran_time_str()}"
    )

    if target_spec.lower() in ["all", "همه"]:
        with db_lock:
            recipient_ids = list(db["users"].keys())
            db["war_logs"].insert(0, f"🎖 **ابلاغیه فرماندهی کل:** {body_text}\n🕒 {get_iran_time_str()}")
            db["war_logs"] = db["war_logs"][:30]
            trigger_save()

        def broadcast_hq_msg(targets, msg_text):
            for uid_s in targets:
                try:
                    bot.send_message(int(uid_s), msg_text, parse_mode="Markdown")
                    time.sleep(0.05)
                except Exception:
                    pass

        if recipient_ids:
            threading.Thread(
                target=broadcast_hq_msg,
                args=(recipient_ids, formatted_msg),
                daemon=True
            ).start()

        bot.reply_to(
            message,
            f"✅ پیام فرماندهی در حال ارسال برای **{len(recipient_ids)}** بازیکن است.",
            parse_mode="Markdown"
        )
        return

    target_uid, target_data = find_user_by_custom_id(target_spec)
    if not target_data and target_spec.isdigit() and target_spec in db["users"]:
        target_uid = target_spec
        target_data = db["users"][target_uid]

    if not target_data or not target_uid:
        bot.reply_to(message, "❌ بازیکنی با این شناسه (`USR-...`) یا آیدی عددی یافت نشد.", parse_mode="Markdown")
        return

    try:
        bot.send_message(int(target_uid), formatted_msg, parse_mode="Markdown")
        bot.reply_to(
            message,
            f"✅ پیام از طرف فرماندهی به **{target_data['name']}** (`{target_data['custom_id']}`) ارسال شد.",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.reply_to(message, f"❌ ارسال پیام ناموفق بود: {e}")

# ==============================================================================
# ۷. صفحه‌بندی انتخاب کشور (برای کشورگیری و انتخاب هدف حمله)
# ==============================================================================
def build_country_keyboard(page, mode="claim", exclude_country=None):
    filtered = []
    for c_name in ALL_COUNTRIES:
        c_info = db["countries"].get(c_name, {"owner": None, "pop": INITIAL_POPULATION, "destroyed": False})
        if mode == "claim":
            if c_info["owner"] is None and not c_info["destroyed"]:
                filtered.append(c_name)
        elif mode == "attack":
            owner_id = c_info.get("owner")
            if owner_id and not c_info.get("destroyed") and c_name != exclude_country:
                filtered.append((c_name, c_name))

    per_page = 18
    total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))

    start = page * per_page
    end = start + per_page
    items = filtered[start:end]

    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = []
    for item in items:
        if mode == "claim":
            c_name = item
            idx = ALL_COUNTRIES.index(c_name)
            buttons.append(types.InlineKeyboardButton(c_name, callback_data=f"c_sel:{mode}:{idx}"))
        else:
            c_name, label = item
            idx = ALL_COUNTRIES.index(c_name)
            buttons.append(types.InlineKeyboardButton(label, callback_data=f"c_sel:{mode}:{idx}"))

    if buttons:
        markup.add(*buttons)

    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ صفحه قبل", callback_data=f"c_page:{mode}:{page - 1}"))
    nav_buttons.append(types.InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav_buttons.append(types.InlineKeyboardButton("صفحه بعد ➡️", callback_data=f"c_page:{mode}:{page + 1}"))
    markup.add(*nav_buttons)

    markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
    return markup

# ==============================================================================
# ۸. مدیریت دکمه‌های شیشه‌ای (Inline Callbacks)
# ==============================================================================
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    uid = str(call.from_user.id)
    user_data, _ = ensure_user(call.from_user)
    if call.from_user.id != ADMIN_ID:
        banned, ban_info = is_user_banned(user_data)
        if banned:
            bot.answer_callback_query(call.id, f"🚫 حساب شما مسدود است ({ban_info}).", show_alert=True)
            return
    data = call.data

    if data == "noop":
        bot.answer_callback_query(call.id)
        return

    if data == "back_main":
        user_states.pop(call.from_user.id, None)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(call.message.chat.id, "🏠 به منوی اصلی بازگشتید:", reply_markup=get_main_menu())
        return

    if data.startswith("adm:"):
        if call.from_user.id != ADMIN_ID:
            bot.answer_callback_query(call.id, "⛔ دسترسی غیرمجاز!", show_alert=True)
            return

        sub_cmd = data.split(":", 1)[1]
        bot.answer_callback_query(call.id)

        if sub_cmd == "backup":
            ok = push_db_to_github(force=True)
            status_txt = "✅ بکاپ فوری در GitHub ذخیره شد!" if ok else "⚠️ بکاپ محلی ذخیره شد (خطا در اتصال GitHub)."
            bot.send_message(call.message.chat.id, status_txt)
            return

        if sub_cmd == "reset_ask":
            confirm_markup = types.InlineKeyboardMarkup(row_width=2)
            confirm_markup.add(
                types.InlineKeyboardButton("✅ بله، ریست کن (فقط کوین بماند)", callback_data="adm:reset_confirm"),
                types.InlineKeyboardButton("❌ انصراف", callback_data="back_main")
            )
            bot.edit_message_text(
                "⚠️ **هشدار ریست فصل بازی!**\n"
                "➖➖➖➖➖➖➖➖➖➖\n"
                "با تایید این گزینه:\n"
                "• تمام کشورها آزاد شده و جمعیت همه به **۴۰,۰۰۰,۰۰۰ نفر** برمی‌گردد.\n"
                "• زرادخانه سلاح‌ها، زیرساخت‌ها، وام‌ها، تحریم‌ها، اتحادها و قطعنامه‌ها پاک می‌شوند.\n"
                "• **فقط موجودی کوین (سکه) همه بازیکنان دست‌نخورده باقی می‌ماند.**\n\n"
                "آیا مطمئن هستید؟",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="Markdown",
                reply_markup=confirm_markup
            )
            return

        if sub_cmd == "reset_confirm":
            affected_users = perform_soft_season_reset()
            bot.edit_message_text(
                f"✅ **ریست فصل با موفقیت انجام شد!**\n"
                f"👥 تعداد حساب‌های به‌روزشده: **{affected_users}** بازیکن\n"
                f"💰 موجودی کوین تمام بازیکنان حفظ شد.\n"
                f"🌍 تمامی کشورها با جمعیت **۴۰,۰۰۰,۰۰۰ نفر** آماده کشورگیری مجدد هستند.",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="Markdown"
            )
            return

        prompts_map = {
            "newcode": (
                "adm_newcode",
                "🎟 **ساخت کد جایزه جدید**\n"
                "اطلاعات را با فاصله وارد کنید:\n"
                "• فقط سکه: `نام_کد مقدار_کوین سقف_نفرات`\n"
                "• سکه + سلاح: `نام_کد مقدار_کوین سقف_نفرات کد_سلاح تعداد`\n"
                "مثال: `WAR2026 1500 30 ir5 2`"
            ),
            "sendcode": (
                "adm_sendcode",
                "📣 **ارسال اطلاعیه عمومی کد جایزه**\n"
                "نام کد و توضیحات را بنویسید:\n"
                "مثال: `WAR2026 ویژه ۳۰ نفر اول؛ شامل ۱۵۰۰ کوین و ۲ موشک فتاح!`"
            ),
            "message": (
                "adm_message",
                "🎖 **ارسال پیام رسمی فرماندهی کل**\n"
                "مقصد (`all` برای همه یا شناسه `USR-1002`) و متن پیام را بنویسید:\n"
                "مثال: `all فصل جدید با جمعیت ۴۰ میلیون نفر آغاز شد!`"
            ),
            "givem": (
                "adm_givem",
                "🚀 **اعطای موشک یا سلاح به بازیکن**\n"
                "فرمت: `شناسه_کاربر کد_سلاح تعداد`\n"
                "مثال: `USR-1002 ir6 3`\n"
                "(کد موشک‌های ایرانی: `ir1` تا `ir6` | سلاح‌ها: `w1` تا `w10`)"
            ),
            "ban": (
                "adm_ban",
                "🔨 **مسدود کردن بازیکن (Ban)**\n"
                "فرمت: `شناسه_کاربر مدت دلیل`\n"
                "مثال: `USR-1002 2h تبلیغات` یا `USR-1002 perm تقلب`"
            ),
            "unban": (
                "adm_unban",
                "✅ **رفع مسدودیت بازیکن (Unban)**\n"
                "شناسه اختصاصی (`USR-1002`) یا آیدی عددی کاربر را وارد کنید:"
            )
        }
        if sub_cmd in prompts_map:
            st_action, prompt_msg = prompts_map[sub_cmd]
            user_states[call.from_user.id] = {"action": st_action}
            try:
                bot.delete_message(call.message.chat.id, call.message.message_id)
            except Exception:
                pass
            bot.send_message(call.message.chat.id, prompt_msg, parse_mode="Markdown", reply_markup=get_back_menu())
        return

    if not requires_country(user_data) and not (data.startswith("c_sel:") and data.split(":")[1] == "claim") and not (data.startswith("c_page:") and data.split(":")[1] == "claim"):
        bot.answer_callback_query(call.id, "❌ ابتدا باید یک کشور انتخاب کنید!", show_alert=True)
        return

    if data.startswith("c_page:"):
        _, mode, page_str = data.split(":")
        page = int(page_str)
        markup = build_country_keyboard(page, mode=mode, exclude_country=user_data.get("country"))
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
        except Exception:
            try:
                bot.send_message(call.message.chat.id, "🌍 لیست کشورها به‌روزرسانی شد:", reply_markup=markup)
            except Exception:
                pass
        bot.answer_callback_query(call.id)
        return

    if data.startswith("c_sel:"):
        _, mode, idx_str = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]

        if mode == "claim":
            with db_lock:
                if user_data["country"] is not None:
                    bot.answer_callback_query(call.id, "❌ شما هم‌اکنون یک کشور دارید!", show_alert=True)
                    return

                c_info = db["countries"][c_name]
                existing_owner = c_info.get("owner")
                if existing_owner is not None or c_info.get("destroyed"):
                    bot.answer_callback_query(call.id, "❌ این کشور قبلاً توسط بازیکن دیگری ثبت شده است!", show_alert=True)
                    try:
                        refreshed_markup = build_country_keyboard(0, mode="claim")
                        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=refreshed_markup)
                    except Exception:
                        pass
                    return

                c_info["owner"] = uid
                user_data["country"] = c_name
                trigger_save()

            try:
                bot.delete_message(call.message.chat.id, call.message.message_id)
            except Exception:
                pass
            bot.send_message(
                call.message.chat.id,
                f"🎉 تبریک فرمانده! شما رسماً حاکم کشور **{c_name}** شدید!\n\n"
                f"👥 جمعیت کشور: {format_num(INITIAL_POPULATION)} نفر\n"
                f"💰 خزانه فعلی: {format_num(user_data['coins'])} کوین\n\n"
                f"اکنون از بخش «🛒 خرید تجهیزات» سلاح بخرید و به دشمنان حمله کنید!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif mode == "attack":
            if user_data["country"] is None:
                bot.answer_callback_query(call.id, "❌ ابتدا باید کشور بگیرید!", show_alert=True)
                return
            c_info = db["countries"][c_name]
            if c_info["destroyed"]:
                bot.answer_callback_query(call.id, "❌ این کشور قبلاً نابود شده است!", show_alert=True)
                return

            owner_text = "🏳 بی‌طرف (بدون بازیکن)"
            if c_info.get("owner") and c_info["owner"] in db["users"]:
                owner_u = db["users"][c_info["owner"]]
                owner_text = f"👤 {owner_u['name']} (`{owner_u['custom_id']}`)"

            markup = types.InlineKeyboardMarkup(row_width=1)
            has_weapon = False
            for w_key, w_info in WEAPONS.items():
                count = user_data["inventory"].get(w_key, 0)
                if count > 0:
                    has_weapon = True
                    btn_text = f"{w_info['name']} | موجودی: {count} | آسیب: {format_num(w_info['damage'])}"
                    markup.add(types.InlineKeyboardButton(btn_text, callback_data=f"atk_w:{idx_str}:{w_key}"))

            if not has_weapon:
                bot.answer_callback_query(call.id, "❌ انبار سلاح شما خالی است! ابتدا از فروشگاه سلاح بخرید.", show_alert=True)
                return

            markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
            bot.edit_message_text(
                f"🎯 هدف انتخاب شده: **{c_name}**\n"
                f"🏴 حاکم فعلی: {owner_text}\n"
                f"👥 جمعیت فعلی هدف: **{format_num(c_info['pop'])}** نفر\n\n"
                f"🚀 سلاح مورد نظر برای حمله را انتخاب کنید:",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="Markdown",
                reply_markup=markup
            )
            return

    if data.startswith("sanc_t:"):
        """انتخاب کشور/بازیکن هدف برای تحریم یکی از سلاح‌هایش"""
        _, idx_str = data.split(":")
        target_c = ALL_COUNTRIES[int(idx_str)]
        c_info = db["countries"].get(target_c, {})
        target_uid = c_info.get("owner")

        if not target_uid or target_uid not in db["users"]:
            bot.answer_callback_query(call.id, "❌ این کشور حاکم فعالی ندارد!", show_alert=True)
            return

        if target_uid == uid:
            bot.answer_callback_query(call.id, "❌ نمی‌توانید کشور خودتان را تحریم کنید!", show_alert=True)
            return

        target_user = db["users"][target_uid]
        cleanup_expired_sanctions(target_user)

        markup = types.InlineKeyboardMarkup(row_width=1)
        for w_key, w_info in WEAPONS.items():
            is_sanc, rem_h = is_weapon_sanctioned(target_user, w_key)
            if is_sanc:
                btn_txt = f"🔒 {w_info['name']} (تحریم‌شده - {rem_h} ساعت باقی)"
                markup.add(types.InlineKeyboardButton(btn_txt, callback_data="noop"))
            else:
                btn_txt = f"🚫 تحریم {w_info['name']} ({format_num(SANCTION_WEAPON_COST)} کوین)"
                markup.add(types.InlineKeyboardButton(btn_txt, callback_data=f"sanc_w:{idx_str}:{w_key}"))

        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.edit_message_text(
            f"🚫 **اعمال تحریم تسلیحاتی علیه {target_c}**\n"
            f"👤 فرمانده هدف: **{target_user['name']}** (`{target_user['custom_id']}`)\n"
            f"💸 هزینه هر تحریم (۲۴ ساعت): **{format_num(SANCTION_WEAPON_COST)}** کوین\n"
            f"💰 موجودی شما: **{format_num(user_data['coins'])}** کوین\n\n"
            f"سلاح مورد نظر برای تحریم را انتخاب کنید:",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="Markdown",
            reply_markup=markup
        )
        return

    if data.startswith("sanc_w:"):
        """اجرای نهایی تحریم سلاح انتخاب‌شده علیه حریف در ازای ۳۰,۰۰۰ کوین"""
        _, idx_str, w_key = data.split(":")
        target_c = ALL_COUNTRIES[int(idx_str)]

        if w_key not in WEAPONS:
            bot.answer_callback_query(call.id, "❌ سلاح نامعتبر است!", show_alert=True)
            return

        w_info = WEAPONS[w_key]
        with db_lock:
            c_info = db["countries"].get(target_c, {})
            target_uid = c_info.get("owner")
            if not target_uid or target_uid not in db["users"]:
                bot.answer_callback_query(call.id, "❌ این کشور حاکم فعالی ندارد!", show_alert=True)
                return

            if target_uid == uid:
                bot.answer_callback_query(call.id, "❌ امکان تحریم خودتان وجود ندارد!", show_alert=True)
                return

            if user_data["coins"] < SANCTION_WEAPON_COST:
                bot.answer_callback_query(
                    call.id,
                    f"❌ سکه کافی ندارید! تحریم سلاح {format_num(SANCTION_WEAPON_COST)} کوین هزینه دارد.",
                    show_alert=True
                )
                return

            target_user = db["users"][target_uid]
            already_sanc, rem_h = is_weapon_sanctioned(target_user, w_key)
            if already_sanc:
                bot.answer_callback_query(
                    call.id,
                    f"⚠️ این سلاح هم‌اکنون تا {rem_h} ساعت دیگر برای این حریف تحریم است!",
                    show_alert=True
                )
                return

            user_data["coins"] -= SANCTION_WEAPON_COST
            target_user.setdefault("sanctions", {})[w_key] = time.time() + SANCTION_DURATION_SEC

            sanctioner_label = user_data.get("country") or user_data["name"]
            log_msg = (
                f"🚫 **تحریم تسلیحاتی بین‌المللی!**\n"
                f"**{sanctioner_label}** (`{user_data['custom_id']}`) سلاح **{w_info['name']}** را علیه **{target_c}** (`{target_user['custom_id']}`) به مدت ۲۴ ساعت تحریم کرد!\n"
                f"🕒 {get_iran_time_str()}"
            )
            db["war_logs"].insert(0, log_msg)
            db["war_logs"] = db["war_logs"][:30]
            trigger_save()

        bot.answer_callback_query(
            call.id,
            f"✅ سلاح {w_info['name']} برای {target_c} به مدت ۲۴ ساعت تحریم شد!",
            show_alert=True
        )
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🚫 **تحریم تسلیحاتی با موفقیت اعمال شد!**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🎯 هدف تحریم: **{target_c}** (`{target_user['custom_id']}`)\n"
            f"🚀 سلاح تحریم‌شده: **{w_info['name']}**\n"
            f"⏳ مدت تحریم: **۲۴ ساعت**\n"
            f"💸 هزینه پرداختی: **{format_num(SANCTION_WEAPON_COST)}** کوین\n"
            f"💰 موجودی باقی‌مانده: **{format_num(user_data['coins'])}** کوین",
            parse_mode="Markdown",
            reply_markup=get_main_menu()
        )
        try:
            bot.send_message(
                int(target_uid),
                f"🚫 **هشدار تحریم تسلیحاتی!**\n"
                f"از سوی **{sanctioner_label}** (`{user_data['custom_id']}`) سلاح **{w_info['name']}** به مدت **۲۴ ساعت** برای کشور شما (**{target_c}**) تحریم شد!\n"
                f"در طول مدت تحریم، امکان استفاده، خرید یا دریافت این سلاح برای شما مسدود است.",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        return

    if data.startswith("loan_b:"):
        """اعطای وام اختصاصی ساخت زیرساخت درآمدزا بدون پرداخت پول نقد آزاد به بازیکن"""
        _, b_key = data.split(":")
        if b_key not in STATE_BUILDINGS:
            bot.answer_callback_query(call.id, "❌ زیرساخت نامعتبر است!", show_alert=True)
            return

        b_info = STATE_BUILDINGS[b_key]
        with db_lock:
            if get_active_loan_info(user_data):
                bot.answer_callback_query(
                    call.id,
                    "⚠️ شما هم‌اکنون یک وام زیرساخت تسویه‌نشده دارید! ابتدا اقساط آن را تسویه کنید.",
                    show_alert=True
                )
                return

            buildings = user_data.setdefault("buildings", {k: 0 for k in STATE_BUILDINGS})
            cur_lvl = buildings.get(b_key, 0)
            if cur_lvl >= b_info["max_level"]:
                bot.answer_callback_query(
                    call.id,
                    f"⚠️ این زیرساخت به حداکثر سطح ({b_info['max_level']}) رسیده است!",
                    show_alert=True
                )
                return

            pending_coins, _, loan_paid = calc_pending_state_income(user_data)
            if pending_coins > 0:
                user_data["coins"] += pending_coins
            user_data["last_income_ts"] = time.time()

            buildings[b_key] = cur_lvl + 1
            total_debt = int(b_info["cost"] * LOAN_REPAYMENT_RATIO)
            user_data["infra_loan"] = {
                "building_key": b_key,
                "building_name": b_info["name"],
                "principal": b_info["cost"],
                "remaining": total_debt
            }
            trigger_save()

        bot.answer_callback_query(
            call.id,
            f"✅ وام ساخت {b_info['name']} تصویب و به بهره‌برداری رسید!",
            show_alert=True
        )
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass

        extra_note = ""
        if pending_coins > 0 or loan_paid > 0:
            extra_note = f"\nℹ️ درآمد قبلی محاسبه شد: +{format_num(pending_coins)} کوین خالص | {format_num(loan_paid)} کوین بابت قسط."

        bot.send_message(
            call.message.chat.id,
            f"🏦 **وام اختصاصی ساخت کسب‌وکار / زیرساخت تصویب شد!**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🏗️ زیرساخت ساخته‌شده: **{b_info['name']}** (سطح {cur_lvl + 1}/{b_info['max_level']})\n"
            f"💵 پول نقد آزاد پرداخت نشد؛ منبع درآمد مستقیماً برای شما احداث شد.\n"
            f"📈 درآمد جدید: **+{format_num(b_info['hourly_income'])} کوین/ساعت** ({format_num(int(b_info['hourly_income'] / 4))} کوین در هر یک ربع)\n"
            f"💳 کل بدهی وام (۱۲۰٪ با کارمزد): **{format_num(total_debt)}** کوین\n"
            f"⚙️ هر ۱۵ دقیقه (یک ربع)، ۵۰٪ از درآمد همان ربع به‌صورت خودکار صرف قسط وام می‌شود تا تمام شود."
            f"{extra_note}",
            parse_mode="Markdown",
            reply_markup=get_main_menu()
        )
        return

    if data.startswith("atk_w:"):
        _, idx_str, w_key = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]
        w_info = WEAPONS[w_key]

        is_sanc, rem_h = is_weapon_sanctioned(user_data, w_key)
        if is_sanc:
            bot.answer_callback_query(
                call.id,
                f"🚫 این سلاح برای شما تحریم است! ({rem_h} ساعت تا پایان تحریم باقی است)",
                show_alert=True
            )
            return

        available = user_data["inventory"].get(w_key, 0)
        if available <= 0:
            bot.answer_callback_query(call.id, "❌ موجودی این سلاح تمام شده است!", show_alert=True)
            return

        user_states[call.from_user.id] = {
            "action": "attack_count",
            "target_country": c_name,
            "weapon_key": w_key
        }
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"⚔️ آماده شلیک به **{c_name}**\n"
            f"🚀 سلاح انتخابی: **{w_info['name']}**\n"
            f"📦 موجودی شما: **{available}** عدد\n"
            f"💥 آسیب هر فروند: **{format_num(w_info['damage'])}** نفر\n\n"
            f"🔢 تعداد سلاحی که می‌خواهید شلیک کنید را به عدد وارد نمایید:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data.startswith("buy_w:"):
        _, w_key = data.split(":")
        w_info = WEAPONS[w_key]

        is_sanc, rem_h = is_weapon_sanctioned(user_data, w_key)
        if is_sanc:
            bot.answer_callback_query(
                call.id,
                f"🚫 امکان خرید {w_info['name']} به دلیل تحریم فعال ({rem_h} ساعت باقی‌مانده) وجود ندارد!",
                show_alert=True
            )
            return

        max_can_buy = user_data["coins"] // w_info["price"]
        if max_can_buy <= 0:
            bot.answer_callback_query(
                call.id,
                f"❌ سکه کافی ندارید! قیمت این سلاح {format_num(w_info['price'])} کوین است.",
                show_alert=True
            )
            return

        user_states[call.from_user.id] = {
            "action": "buy_count",
            "weapon_key": w_key
        }
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🛒 خرید **{w_info['name']}**\n"
            f"💰 قیمت هر عدد: **{format_num(w_info['price'])}** کوین\n"
            f"💥 قدرت تخریب: **{format_num(w_info['damage'])}** نفر\n"
            f"💳 موجودی شما: **{format_num(user_data['coins'])}** کوین (حداکثر قابل خرید: {max_can_buy} عدد)\n\n"
            f"🔢 چه تعدادی می‌خواهید بخرید؟ (عدد وارد کنید):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data == "confirm_surrender":
        with db_lock:
            c_name = user_data["country"]
            if not c_name:
                bot.answer_callback_query(call.id, "❌ شما کشوری ندارید!", show_alert=True)
                return

            db["countries"][c_name]["owner"] = None
            db["countries"][c_name]["pop"] = INITIAL_POPULATION
            db["countries"][c_name]["destroyed"] = False

            user_data["country"] = None
            user_data["inventory"] = {w_key: 0 for w_key in WEAPONS}
            user_data["buildings"] = {b_key: 0 for b_key in STATE_BUILDINGS}

            log_entry = (
                f"🏳️ **تسلیم و سقوط دولت!**\n"
                f"فرمانده `{user_data['custom_id']}` از حکومت **{c_name}** کناره‌گیری کرد و تمام تجهیزاتش نابود شد.\n"
                f"🕒 زمان: {get_iran_time_str()}"
            )
            db["war_logs"].insert(0, log_entry)
            db["war_logs"] = db["war_logs"][:30]
            trigger_save()

        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🏳️ شما از کشور **{c_name}** خارج شدید و تسلیم شدید.\n"
            f"💥 طبق قوانین جنگ، **تمامی تجهیزات نظامی شما نابود شد** و کشور آزاد گردید.\n"
            f"می‌توانید دوباره از بخش «🌍 کشورگیری» کشور جدیدی انتخاب کنید.",
            parse_mode="Markdown",
            reply_markup=get_main_menu()
        )
        return

    if data == "tr_coins":
        user_states[call.from_user.id] = {"action": "tr_coins_target"}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "💰 **انتقال سکه (کوین)**\n"
            "لطفاً **شناسه اختصاصی** بازیکن مقصد را وارد کنید (مثلاً `USR-1002`):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data == "tr_weapons":
        markup = types.InlineKeyboardMarkup(row_width=1)
        has_any = False
        for w_key, w_info in WEAPONS.items():
            cnt = user_data["inventory"].get(w_key, 0)
            if cnt > 0:
                has_any = True
                markup.add(types.InlineKeyboardButton(
                    f"{w_info['name']} (موجودی: {cnt} | سقف روزانه: {w_info['daily_limit']})",
                    callback_data=f"tr_w_sel:{w_key}"
                ))
        if not has_any:
            bot.answer_callback_query(call.id, "❌ شما هیچ سلاحی در انبار برای انتقال ندارید!", show_alert=True)
            return
        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.edit_message_text(
            "🚀 سلاحی که قصد انتقال آن را دارید انتخاب کنید:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=markup
        )
        return

    if data.startswith("tr_w_sel:"):
        _, w_key = data.split(":")
        user_states[call.from_user.id] = {"action": "tr_weapon_target", "weapon_key": w_key}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🚀 انتقال **{WEAPONS[w_key]['name']}**\n"
            f"لطفاً **شناسه اختصاصی** بازیکن مقصد را وارد کنید (مثلاً `USR-1002`):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    # --- کال‌بک‌های سیستم اتحادها ---
    if data == "ally_create":
        if user_data.get("alliance_id"):
            bot.answer_callback_query(call.id, "❌ شما هم‌اکنون عضو یک اتحاد هستید!", show_alert=True)
            return
        if user_data["coins"] < ALLIANCE_CREATE_COST:
            bot.answer_callback_query(
                call.id,
                f"❌ برای تأسیس اتحاد به {format_num(ALLIANCE_CREATE_COST)} کوین نیاز دارید!",
                show_alert=True
            )
            return
        user_states[call.from_user.id] = {"action": "ally_create_name"}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🛡️ **تأسیس اتحاد جدید** (هزینه: {format_num(ALLIANCE_CREATE_COST)} کوین)\n"
            "نام اتحاد خود را وارد کنید (مثلاً: پیمان عقاب‌ها):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data == "ally_list":
        with db_lock:
            allies = list(db.get("alliances", {}).items())
        if not allies:
            bot.answer_callback_query(call.id, "ℹ️ هنوز هیچ اتحادی در جهان تأسیس نشده است.", show_alert=True)
            return
        lines = ["🛡️ **فهرست اتحادهای فعال جهان:**\n➖➖➖➖➖➖➖➖➖➖"]
        join_markup = types.InlineKeyboardMarkup(row_width=1)
        for aid, ainfo in allies:
            ainfo.setdefault("requests", [])
            leader_u = db["users"].get(ainfo["leader"], {})
            leader_c = leader_u.get("country") or leader_u.get("name", "نامشخص")
            lines.append(
                f"🔹 **{ainfo['name']}** (`{aid}`)\n"
                f"   👑 رهبر: {leader_c} | 👥 اعضا: {len(ainfo['members'])}/{ALLIANCE_MAX_MEMBERS} | 💰 خزانه: {format_num(ainfo.get('treasury', 0))}"
            )
            if not user_data.get("alliance_id") and len(ainfo["members"]) < ALLIANCE_MAX_MEMBERS:
                if uid in ainfo["requests"]:
                    join_markup.add(types.InlineKeyboardButton(
                        f"⏳ درخواست ارسال شد ({ainfo['name']})",
                        callback_data="noop"
                    ))
                else:
                    join_markup.add(types.InlineKeyboardButton(
                        f"➕ درخواست عضویت در {ainfo['name']}",
                        callback_data=f"ally_req_join:{aid}"
                    ))
        join_markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.send_message(call.message.chat.id, "\n".join(lines), parse_mode="Markdown", reply_markup=join_markup)
        bot.answer_callback_query(call.id)
        return

    if data.startswith("ally_req_join:"):
        aid = data.split(":", 1)[1]
        with db_lock:
            if user_data.get("alliance_id"):
                bot.answer_callback_query(call.id, "❌ شما هم‌اکنون عضو یک اتحاد هستید!", show_alert=True)
                return
            ainfo = db.get("alliances", {}).get(aid)
            if not ainfo:
                bot.answer_callback_query(call.id, "❌ این اتحاد وجود ندارد!", show_alert=True)
                return
            if len(ainfo["members"]) >= ALLIANCE_MAX_MEMBERS:
                bot.answer_callback_query(call.id, "❌ ظرفیت این اتحاد تکمیل است!", show_alert=True)
                return
            ainfo.setdefault("requests", [])
            if uid in ainfo["requests"]:
                bot.answer_callback_query(call.id, "⚠️ شما قبلاً برای این اتحاد درخواست داده‌اید!", show_alert=True)
                return
            ainfo["requests"].append(uid)
            leader_id = ainfo["leader"]
            ally_name = ainfo["name"]
            trigger_save()

        bot.answer_callback_query(call.id, f"✅ درخواست عضویت شما برای اتحاد «{ally_name}» ارسال شد!", show_alert=True)
        try:
            req_markup = types.InlineKeyboardMarkup(row_width=2)
            req_markup.add(
                types.InlineKeyboardButton("✅ تایید عضویت", callback_data=f"ally_approve:{aid}:{uid}"),
                types.InlineKeyboardButton("❌ رد درخواست", callback_data=f"ally_reject:{aid}:{uid}")
            )
            applicant_label = user_data.get("country") or user_data["name"]
            bot.send_message(
                int(leader_id),
                f"📩 **درخواست عضویت جدید در اتحاد «{ally_name}»**\n"
                f"👤 متقاضی: **{applicant_label}** (`{user_data['custom_id']}`)\n"
                f"آیا عضویت این فرمانده را تایید می‌کنید؟",
                parse_mode="Markdown",
                reply_markup=req_markup
            )
        except Exception:
            pass
        return

    if data.startswith("ally_approve:"):
        _, aid, req_uid = data.split(":", 2)
        with db_lock:
            ainfo = db.get("alliances", {}).get(aid)
            if not ainfo or ainfo.get("leader") != uid:
                bot.answer_callback_query(call.id, "❌ فقط رهبر اتحاد می‌تواند درخواست‌ها را تایید کند!", show_alert=True)
                return
            ainfo.setdefault("requests", [])
            if req_uid not in ainfo["requests"]:
                bot.answer_callback_query(call.id, "ℹ️ این درخواست قبلاً بررسی شده است.", show_alert=True)
                return
            ainfo["requests"].remove(req_uid)
            req_user = db["users"].get(req_uid)
            if not req_user:
                trigger_save()
                bot.answer_callback_query(call.id, "❌ کاربر متقاضی یافت نشد.", show_alert=True)
                return
            if req_user.get("alliance_id"):
                trigger_save()
                bot.answer_callback_query(call.id, "⚠️ این بازیکن هم‌اکنون عضو اتحاد دیگری شده است.", show_alert=True)
                return
            if len(ainfo["members"]) >= ALLIANCE_MAX_MEMBERS:
                trigger_save()
                bot.answer_callback_query(call.id, "❌ ظرفیت اتحاد تکمیل شده است!", show_alert=True)
                return
            ainfo["members"].append(req_uid)
            req_user["alliance_id"] = aid
            trigger_save()

        bot.edit_message_text(
            f"✅ عضویت **{req_user.get('country') or req_user['name']}** (`{req_user['custom_id']}`) در اتحاد **«{ainfo['name']}»** تایید شد!",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="Markdown"
        )
        try:
            bot.send_message(
                int(req_uid),
                f"🎉 **درخواست عضویت شما تایید شد!**\nشما به اتحاد **«{ainfo['name']}»** (`{aid}`) پیوستید.",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        return

    if data.startswith("ally_reject:"):
        _, aid, req_uid = data.split(":", 2)
        with db_lock:
            ainfo = db.get("alliances", {}).get(aid)
            if not ainfo or ainfo.get("leader") != uid:
                bot.answer_callback_query(call.id, "❌ فقط رهبر اتحاد می‌تواند درخواست‌ها را رد کند!", show_alert=True)
                return
            ainfo.setdefault("requests", [])
            if req_uid in ainfo["requests"]:
                ainfo["requests"].remove(req_uid)
                trigger_save()

        bot.edit_message_text(
            "❌ درخواست عضویت این کاربر رد شد.",
            call.message.chat.id,
            call.message.message_id
        )
        try:
            bot.send_message(
                int(req_uid),
                f"ℹ️ درخواست عضویت شما در اتحاد **«{ainfo['name']}»** توسط رهبر اتحاد رد شد.",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        return

    if data == "ally_invite":
        aid = user_data.get("alliance_id")
        if not aid or aid not in db["alliances"]:
            bot.answer_callback_query(call.id, "❌ شما عضو اتحادی نیستید!", show_alert=True)
            return
        ainfo = db["alliances"][aid]
        if ainfo["leader"] != uid:
            bot.answer_callback_query(call.id, "❌ فقط رهبر اتحاد می‌تواند عضو جدید دعوت کند!", show_alert=True)
            return
        if len(ainfo["members"]) >= ALLIANCE_MAX_MEMBERS:
            bot.answer_callback_query(call.id, "❌ ظرفیت اتحاد تکمیل است!", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "ally_invite_uid"}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "📨 **دعوت به اتحاد**\nشناسه اختصاصی فرمانده مورد نظر را وارد کنید (مثلاً `USR-1002`):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data.startswith("ally_accept:"):
        aid = data.split(":", 1)[1]
        with db_lock:
            if user_data.get("alliance_id"):
                bot.answer_callback_query(call.id, "❌ شما هم‌اکنون عضو یک اتحاد هستید!", show_alert=True)
                return
            ainfo = db.get("alliances", {}).get(aid)
            if not ainfo or uid not in ainfo.get("invites", []):
                bot.answer_callback_query(call.id, "❌ این دعوت‌نامه منقضی یا نامعتبر است!", show_alert=True)
                return
            if len(ainfo["members"]) >= ALLIANCE_MAX_MEMBERS:
                bot.answer_callback_query(call.id, "❌ ظرفیت اتحاد تکمیل شده است!", show_alert=True)
                return
            ainfo["invites"].remove(uid)
            ainfo["members"].append(uid)
            user_data["alliance_id"] = aid
            trigger_save()

        bot.edit_message_text(
            f"✅ شما رسماً به اتحاد **{ainfo['name']}** (`{aid}`) پیوستید!",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="Markdown"
        )
        try:
            bot.send_message(
                int(ainfo["leader"]),
                f"🤝 فرمانده **{user_data['country'] or user_data['name']}** (`{user_data['custom_id']}`) دعوت شما را پذیرفت و وارد اتحاد **{ainfo['name']}** شد!",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        return

    if data == "ally_donate":
        aid = user_data.get("alliance_id")
        if not aid or aid not in db["alliances"]:
            bot.answer_callback_query(call.id, "❌ شما عضو اتحادی نیستید!", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "ally_donate_amount"}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"💰 **واریز به خزانه اتحاد**\nموجودی شما: **{format_num(user_data['coins'])}** کوین\nمبلغ مورد نظر برای کمک به خزانه اتحاد را وارد کنید:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data == "ally_chat":
        aid = user_data.get("alliance_id")
        if not aid or aid not in db["alliances"]:
            bot.answer_callback_query(call.id, "❌ شما عضو اتحادی نیستید!", show_alert=True)
            return
        with db_lock:
            ainfo = db["alliances"][aid]
            recent_msgs = list(ensure_alliance_chat(ainfo)[-10:])
            ally_title = ainfo["name"]

        history_lines = [
            f"💬 **اتاق چت محرمانه اتحاد [{ally_title}]** (`{aid}`)",
            "➖➖➖➖➖➖➖➖➖➖"
        ]
        if recent_msgs:
            for item in recent_msgs:
                if item.get("kind") == "sticker":
                    content_preview = f"🎭 [استیکر: {item.get('text', '')}]"
                elif item.get("kind") == "photo":
                    content_preview = f"🖼 [تصویر] {item.get('text', '')}".strip()
                else:
                    content_preview = item.get("text", "")
                history_lines.append(
                    f"👤 **{item.get('sender_label', 'فرمانده')}** (`{item.get('sender_custom_id', '')}`):\n"
                    f"   {content_preview}\n"
                    f"   🕒 {item.get('time_str', '')}"
                )
        else:
            history_lines.append("ℹ️ هنوز پیامی در چت این اتحاد ثبت نشده است.")

        history_lines.append(
            "\n✍️ **پیام جدید خود را بنویسید** (متن، استیکر یا عکس با کپشن) تا در چت اتحاد ثبت و برای سایر اعضا ارسال شود:"
        )

        user_states[call.from_user.id] = {"action": "ally_chat_msg"}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "\n".join(history_lines),
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "ally_leave":
        aid = user_data.get("alliance_id")
        if not aid or aid not in db["alliances"]:
            bot.answer_callback_query(call.id, "❌ شما عضو اتحادی نیستید!", show_alert=True)
            return
        with db_lock:
            ainfo = db["alliances"][aid]
            ally_name = ainfo["name"]
            if uid in ainfo["members"]:
                ainfo["members"].remove(uid)
            user_data["alliance_id"] = None
            if not ainfo["members"]:
                del db["alliances"][aid]
                msg_res = f"🏳️ شما اتحاد **{ally_name}** را ترک کردید و به دلیل نبود عضو، اتحاد منحل شد."
            else:
                if ainfo["leader"] == uid:
                    ainfo["leader"] = ainfo["members"][0]
                msg_res = f"🏳️ شما از اتحاد **{ally_name}** خارج شدید."
            trigger_save()
        bot.edit_message_text(msg_res, call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        return

    # --- کال‌بک‌های سیستم سازمان ملل ---
    if data == "un_new_res":
        if user_data["coins"] < UN_RESOLUTION_COST:
            bot.answer_callback_query(
                call.id,
                f"❌ ثبت قطعنامه در سازمان ملل {format_num(UN_RESOLUTION_COST)} کوین هزینه دارد!",
                show_alert=True
            )
            return
        user_states[call.from_user.id] = {"action": "un_write_res"}
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🇺🇳 **ثبت قطعنامه در شورای امنیت سازمان ملل**\n"
            f"💸 هزینه ثبت: **{format_num(UN_RESOLUTION_COST)}** کوین\n\n"
            "متن قطعنامه یا پیشنهاد صلح/تحریم خود را بنویسید تا به رأی‌گیری جهانی گذاشته شود:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if data.startswith("un_vote:"):
        _, res_idx_str, vote_type = data.split(":")
        res_idx = int(res_idx_str)
        with db_lock:
            res_list = db.get("un_resolutions", [])
            if res_idx < 0 or res_idx >= len(res_list):
                bot.answer_callback_query(call.id, "❌ این قطعنامه یافت نشد!", show_alert=True)
                return
            res_item = res_list[res_idx]
            if uid in res_item["yes_votes"] or uid in res_item["no_votes"]:
                bot.answer_callback_query(call.id, "⚠️ شما قبلاً به این قطعنامه رأی داده‌اید!", show_alert=True)
                return
            if vote_type == "yes":
                res_item["yes_votes"].append(uid)
            else:
                res_item["no_votes"].append(uid)
            trigger_save()

        bot.answer_callback_query(
            call.id,
            f"✅ رأی شما ثبت شد! (موافق: {len(res_item['yes_votes'])} | مخالف: {len(res_item['no_votes'])})",
            show_alert=True
        )
        return

    # --- کال‌بک‌های سیستم دولت و اقتصاد (ساخت زیرساخت و برداشت درآمد ساعتی) ---
    if data.startswith("build_st:"):
        _, b_key = data.split(":")
        if b_key not in STATE_BUILDINGS:
            bot.answer_callback_query(call.id, "❌ زیرساخت نامعتبر است!", show_alert=True)
            return
        b_info = STATE_BUILDINGS[b_key]
        with db_lock:
            buildings = user_data.setdefault("buildings", {k: 0 for k in STATE_BUILDINGS})
            cur_lvl = buildings.get(b_key, 0)
            if cur_lvl >= b_info["max_level"]:
                bot.answer_callback_query(call.id, f"⚠️ این زیرساخت به حداکثر سطح ({b_info['max_level']}) رسیده است!", show_alert=True)
                return
            if user_data["coins"] < b_info["cost"]:
                bot.answer_callback_query(
                    call.id,
                    f"❌ سکه کافی ندارید! هزینه ساخت: {format_num(b_info['cost'])} کوین",
                    show_alert=True
                )
                return

            pending_coins, _, _ = calc_pending_state_income(user_data)
            if pending_coins > 0:
                user_data["coins"] += pending_coins
            user_data["last_income_ts"] = time.time()

            user_data["coins"] -= b_info["cost"]
            buildings[b_key] = cur_lvl + 1
            new_hourly = calc_hourly_income(user_data)
            trigger_save()

        bot.answer_callback_query(
            call.id,
            f"✅ {b_info['name']} ساخته شد! (سطح {cur_lvl + 1})",
            show_alert=True
        )
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bonus_note = f"\n💰 درآمد معوق قبلی ({format_num(pending_coins)} کوین) نیز به خزانه واریز شد." if pending_coins > 0 else ""
        bot.send_message(
            call.message.chat.id,
            f"🏗️ **پروژه دولتی بهره‌برداری شد!**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🏢 زیرساخت: **{b_info['name']}** (سطح {cur_lvl + 1}/{b_info['max_level']})\n"
            f"📈 درآمد جدید این بخش: **+{format_num(b_info['hourly_income'])} کوین/ساعت**\n"
            f"💵 کل درآمد ساعتی دولت شما: **{format_num(new_hourly)} کوین/ساعت**\n"
            f"💳 موجودی خزانه: **{format_num(user_data['coins'])}** کوین"
            f"{bonus_note}",
            parse_mode="Markdown",
            reply_markup=get_main_menu()
        )
        return

    if data == "collect_state_income":
        with db_lock:
            hourly = calc_hourly_income(user_data)
            if hourly <= 0:
                bot.answer_callback_query(call.id, "❌ هنوز هیچ کارخانه یا زیرساختی نساخته‌اید!", show_alert=True)
                return
            earned, hrs, loan_paid = calc_pending_state_income(user_data)
            if earned <= 0 and loan_paid <= 0:
                bot.answer_callback_query(call.id, "⏳ هنوز درآمد قابل برداشتی جمع نشده است! کمی صبر کنید.", show_alert=True)
                return
            user_data["coins"] += earned
            user_data["last_income_ts"] = time.time()
            rem_loan = get_active_loan_info(user_data)
            trigger_save()

        bot.answer_callback_query(call.id, f"💰 +{format_num(earned)} کوین به خزانه واریز شد!", show_alert=True)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        loan_note = ""
        if loan_paid > 0:
            rem_txt = f"{format_num(rem_loan['remaining'])} کوین" if rem_loan else "۰ کوین (تسویه کامل شد 🎉)"
            loan_note = f"\n🏦 قسط کسرشده بابت وام: **{format_num(loan_paid)} کوین** (باقی‌مانده وام: **{rem_txt}**)"
        elapsed_mins = hrs * 15
        bot.send_message(
            call.message.chat.id,
            f"🏦 **درآمد کسب‌وکار برداشت شد!**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"💰 مبلغ خالص واریزی به خزانه: **+{format_num(earned)} کوین**\n"
            f"⏱ بازه محاسبه: **{hrs} ربع** ({elapsed_mins} دقیقه | نرخ: {format_num(hourly)} کوین/ساعت)"
            f"{loan_note}\n"
            f"💳 موجودی جدید خزانه: **{format_num(user_data['coins'])}** کوین",
            parse_mode="Markdown",
            reply_markup=get_main_menu()
        )
        return

# ==============================================================================
# ۹. مدیریت پیام‌های متنی و دکمه‌های منوی اصلی
# ==============================================================================
@bot.message_handler(content_types=['text', 'sticker', 'photo'], func=lambda message: True)
def handle_text_messages(message):
    tg_id = message.from_user.id
    uid = str(tg_id)
    text = (message.text or message.caption or "").strip()
    user_data, _ = ensure_user(message.from_user)

    if tg_id != ADMIN_ID and contains_link(message, text):
        in_state = tg_id in user_states
        send_no_link_warning(message.chat.id, get_back_menu() if in_state else get_main_menu())
        return

    if tg_id != ADMIN_ID:
        banned, ban_info = is_user_banned(user_data)
        if banned:
            reason_txt = user_data.get("ban_reason") or "تخلف از قوانین بازی"
            bot.send_message(
                message.chat.id,
                f"🚫 **شما از بازی مسدود شده‌اید!**\n"
                f"⏳ وضعیت: **{ban_info}**\n"
                f"📝 دلیل: {reason_txt}",
                parse_mode="Markdown"
            )
            return

    if text == "🔙 بازگشت به منوی اصلی":
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "🏠 به منوی اصلی بازگشتید:", reply_markup=get_main_menu())
        return

    if tg_id in user_states:
        state = user_states[tg_id]
        action = state.get("action")

        if tg_id == ADMIN_ID and action.startswith("adm_"):
            user_states.pop(tg_id, None)
            fake_msg = message
            if action == "adm_newcode":
                fake_msg.text = f"/newcode {text}"
                admin_new_code(fake_msg)
            elif action == "adm_sendcode":
                fake_msg.text = f"/sendcode {text}"
                admin_announce_promo(fake_msg)
            elif action == "adm_message":
                fake_msg.text = f"/message {text}"
                admin_command_message(fake_msg)
            elif action == "adm_givem":
                fake_msg.text = f"/givem {text}"
                admin_give_missile(fake_msg)
            elif action == "adm_ban":
                fake_msg.text = f"/ban {text}"
                admin_ban_user(fake_msg)
            elif action == "adm_unban":
                fake_msg.text = f"/unban {text}"
                admin_unban_user(fake_msg)
            bot.send_message(message.chat.id, "👑 بازگشت به منو:", reply_markup=get_main_menu())
            return

        if action == "buy_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            count = int(text)
            w_key = state["weapon_key"]
            w_info = WEAPONS[w_key]
            total_cost = count * w_info["price"]

            with db_lock:
                if user_data["coins"] < total_cost:
                    bot.send_message(
                        message.chat.id,
                        f"❌ موجودی شما کافی نیست!\nهزینه کل: {format_num(total_cost)} کوین | موجودی شما: {format_num(user_data['coins'])} کوین",
                        reply_markup=get_back_menu()
                    )
                    return
                user_data["coins"] -= total_cost
                user_data["inventory"][w_key] = user_data["inventory"].get(w_key, 0) + count
                trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ خرید با موفقیت انجام شد!\n\n"
                f"🚀 سلاح: **{w_info['name']}**\n"
                f"🔢 تعداد خریداری‌شده: **{count}** عدد\n"
                f"💸 مبلغ پرداختی: **{format_num(total_cost)}** کوین\n"
                f"💰 موجودی باقی‌مانده: **{format_num(user_data['coins'])}** کوین",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif action == "attack_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return

            count = int(text)
            w_key = state["weapon_key"]
            target_c = state["target_country"]
            w_info = WEAPONS[w_key]

            with db_lock:
                c_info = db["countries"][target_c]
                if c_info["destroyed"]:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ این کشور هم‌اکنون نابود شده است!", reply_markup=get_main_menu())
                    return

                defender_uid_check = c_info.get("owner")
                my_ally = user_data.get("alliance_id")
                if my_ally and defender_uid_check and defender_uid_check in db["users"]:
                    if db["users"][defender_uid_check].get("alliance_id") == my_ally:
                        user_states.pop(tg_id, None)
                        bot.send_message(
                            message.chat.id,
                            "🛡️ **حمله لغو شد!** این کشور هم‌پیمان شما در یک اتحاد است و نمی‌توانید به متحد خود حمله کنید.",
                            parse_mode="Markdown",
                            reply_markup=get_main_menu()
                        )
                        return

                available = user_data["inventory"].get(w_key, 0)
                if count > available:
                    bot.send_message(
                        message.chat.id,
                        f"❌ شما فقط **{available}** عدد از این سلاح دارید! عدد کمتری وارد کنید:",
                        parse_mode="Markdown",
                        reply_markup=get_back_menu()
                    )
                    return

                is_sanc, rem_h = is_weapon_sanctioned(user_data, w_key)
                if is_sanc:
                    user_states.pop(tg_id, None)
                    bot.send_message(
                        message.chat.id,
                        f"🚫 **حمله لغو شد!** سلاح **{w_info['name']}** برای شما تحریم است ({rem_h} ساعت باقی‌مانده).",
                        parse_mode="Markdown",
                        reply_markup=get_main_menu()
                    )
                    return

                user_data["inventory"][w_key] -= count

                raw_damage = count * w_info["damage"]
                actual_damage = min(c_info["pop"], raw_damage)
                c_info["pop"] -= actual_damage
                c_info["last_attacked_ts"] = time.time()
                user_data["total_damage"] += actual_damage

                check_and_reset_daily_coin_loot(user_data)
                loot_count_today = user_data["daily_coin_loot"]["count"]
                if loot_count_today < DAILY_LOOT_COIN_LIMIT:
                    coin_loot = random.randint(40, 150) + (actual_damage // 400)
                    user_data["coins"] += coin_loot
                    user_data["daily_coin_loot"]["count"] = loot_count_today + 1
                    loot_status_text = f"+{format_num(coin_loot)} ({loot_count_today + 1}/{DAILY_LOOT_COIN_LIMIT} امروز)"
                else:
                    coin_loot = 0
                    loot_status_text = f"0 (سقف {DAILY_LOOT_COIN_LIMIT} بار امروز پر شده است)"

                random_loot_msg = ""
                if random.random() < 0.30:
                    rand_w_key = random.choice(["w1", "w2", "w3", "w4", "w5", "ir1", "ir2"])
                    rand_qty = random.randint(1, 3)
                    user_data["inventory"][rand_w_key] = user_data["inventory"].get(rand_w_key, 0) + rand_qty
                    random_loot_msg = f"\n🎁 **غنیمت ویژه نبرد:** {rand_qty} عدد {WEAPONS[rand_w_key]['name']} به دست آوردید!"

                destroyed_msg = ""
                defender_uid = c_info["owner"]
                if c_info["pop"] <= 0:
                    c_info["pop"] = 0
                    c_info["destroyed"] = True
                    c_info["owner"] = None
                    user_data["kills"] += 1

                    user_data["inventory"]["w10"] = user_data["inventory"].get("w10", 0) + 10
                    destroyed_msg = (
                        f"\n\n💥☠️ **کشور {target_c} به طور کامل نابود شد و از نقشه محو گردید!**\n"
                        f"🏆 **جایزه فتح:** **۱۰ عدد {WEAPONS['w10']['name']}** به زرادخانه شما اضافه شد!"
                    )

                    if defender_uid and defender_uid in db["users"]:
                        db["users"][defender_uid]["country"] = None
                        db["users"][defender_uid]["inventory"] = {k: 0 for k in WEAPONS}
                        db["users"][defender_uid]["buildings"] = {k: 0 for k in STATE_BUILDINGS}

                attacker_country = user_data["country"] or "نیروی مستقل"
                war_report = (
                    f"⚔️ **حمله سنگین نظامی!**\n"
                    f"🚩 مهاجم: **{attacker_country}** (`{user_data['custom_id']}`)\n"
                    f"🎯 هدف: **{target_c}**\n"
                    f"🚀 سلاح: {count}× {w_info['name']}\n"
                    f"💀 تلفات وارد شده: **{format_num(actual_damage)}** نفر\n"
                    f"👥 جمعیت باقی‌مانده هدف: **{format_num(c_info['pop'])}** نفر\n"
                    f"💰 غنیمت کوین: {loot_status_text}"
                    f"{' | ☠️ نابودی کامل کشور!' if c_info['destroyed'] else ''}\n"
                    f"🕒 {get_iran_time_str()}"
                )
                db["war_logs"].insert(0, war_report)
                db["war_logs"] = db["war_logs"][:30]
                all_player_ids = [uid_str for uid_str in db["users"].keys() if uid_str != uid]
                trigger_save()

            def broadcast_war_report(targets, report_msg, exclude_defender_id):
                for target_uid_str in targets:
                    if exclude_defender_id and target_uid_str == exclude_defender_id:
                        continue
                    try:
                        bot.send_message(int(target_uid_str), report_msg, parse_mode="Markdown")
                        time.sleep(0.05)
                    except Exception:
                        pass

            if all_player_ids:
                threading.Thread(
                    target=broadcast_war_report,
                    args=(all_player_ids, war_report, defender_uid),
                    daemon=True
                ).start()

            if defender_uid and defender_uid != uid:
                try:
                    alert_msg = (
                        f"🚨 **هشدار حمله به کشور شما ({target_c})!**\n\n"
                        f"🚩 کشور مهاجم: **{attacker_country}** (`{user_data['custom_id']}`)\n"
                        f"🚀 سلاح استفاده‌شده: {count}× {w_info['name']}\n"
                        f"💀 تلفات شما: **{format_num(actual_damage)}** نفر\n"
                        f"👥 جمعیت باقی‌مانده: **{format_num(c_info['pop'])}** نفر\n"
                        f"🕒 {get_iran_time_str()}"
                    )
                    if c_info["destroyed"]:
                        alert_msg += "\n\n☠️ **متأسفانه کشور شما به طور کامل نابود شد و تمام تجهیزاتتان از بین رفت!**"
                    bot.send_message(int(defender_uid), alert_msg, parse_mode="Markdown")
                except Exception:
                    pass

            user_states.pop(tg_id, None)
            result_msg = (
                f"🔥 **گزارش عملیات نظامی**\n"
                f"➖➖➖➖➖➖➖➖➖➖\n"
                f"🎯 کشور هدف: **{target_c}**\n"
                f"🚀 تسلیحات شلیک‌شده: {count} عدد {w_info['name']}\n"
                f"💀 تلفات دشمن: **{format_num(actual_damage)}** نفر\n"
                f"👥 جمعیت باقی‌مانده هدف: **{format_num(c_info['pop'])}** نفر\n"
                f"💰 غنیمت جنگی: **{loot_status_text}** کوین"
                f"{random_loot_msg}"
                f"{destroyed_msg}"
            )
            bot.send_message(message.chat.id, result_msg, parse_mode="Markdown", reply_markup=get_main_menu())
            return

        elif action == "write_statement":
            if len(text) < 5:
                bot.send_message(message.chat.id, "❌ متن بیانیه خیلی کوتاه است! حداقل ۵ کاراکتر بنویسید:", reply_markup=get_back_menu())
                return

            with db_lock:
                user_data["coins"] += STATEMENT_REWARD_COINS
                c_title = user_data["country"] if user_data["country"] else f"فرمانده {user_data['name']}"

                statement_log = (
                    f"📢 **بیانیه رسمی از سوی {c_title}** (`{user_data['custom_id']}`):\n"
                    f"«{text}»\n"
                    f"🕒 {get_iran_time_str()}"
                )
                db["war_logs"].insert(0, statement_log)
                db["war_logs"] = db["war_logs"][:30]
                recipient_ids = [uid_str for uid_str in db["users"].keys() if uid_str != uid]
                trigger_save()

            def broadcast_statement(targets, msg_text):
                for target_uid_str in targets:
                    try:
                        bot.send_message(int(target_uid_str), msg_text, parse_mode="Markdown")
                        time.sleep(0.05)
                    except Exception:
                        pass

            if recipient_ids:
                threading.Thread(
                    target=broadcast_statement,
                    args=(recipient_ids, statement_log),
                    daemon=True
                ).start()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ بیانیه رسمی شما در اخبار جهانی منتشر شد!\n"
                f"💰 پاداش دیپلماسی: **+{STATEMENT_REWARD_COINS} کوین** به خزانه شما اضافه شد.",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif action == "rebuild_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return

            batches = int(text)
            with db_lock:
                c_name = user_data.get("country")
                if not c_name or c_name not in db["countries"]:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ شما کشور فعالی برای بازسازی ندارید!", reply_markup=get_main_menu())
                    return

                c_info = db["countries"][c_name]
                elapsed_since_attack = time.time() - c_info.get("last_attacked_ts", 0)
                if elapsed_since_attack < REBUILD_ATTACK_COOLDOWN:
                    user_states.pop(tg_id, None)
                    rem_sec = int(REBUILD_ATTACK_COOLDOWN - elapsed_since_attack)
                    rem_mins = max(1, (rem_sec + 59) // 60)
                    bot.send_message(
                        message.chat.id,
                        f"⏳ **منطقه جنگی ناامن است!**\n"
                        f"به کشور شما به تازگی حمله شده و تا **{rem_mins} دقیقه** دیگر امکان بازسازی و ترمیم جمعیت وجود ندارد.",
                        parse_mode="Markdown",
                        reply_markup=get_main_menu()
                    )
                    return

                current_pop = c_info.get("pop", 0)
                missing_pop = max(0, INITIAL_POPULATION - current_pop)
                max_batches_by_pop = (missing_pop + REBUILD_POP_GAIN - 1) // REBUILD_POP_GAIN if missing_pop > 0 else 0

                if max_batches_by_pop <= 0:
                    user_states.pop(tg_id, None)
                    bot.send_message(
                        message.chat.id,
                        f"✅ جمعیت کشور **{c_name}** هم‌اکنون در حداکثر ظرفیت ({format_num(INITIAL_POPULATION)} نفر) است و نیازی به بازسازی ندارد!",
                        parse_mode="Markdown",
                        reply_markup=get_main_menu()
                    )
                    return

                if batches > max_batches_by_pop:
                    bot.send_message(
                        message.chat.id,
                        f"❌ برای رسیدن به جمعیت کامل ({format_num(INITIAL_POPULATION)} نفر) حداکثر **{max_batches_by_pop}** بار بازسازی نیاز است! عدد کمتری وارد کنید:",
                        parse_mode="Markdown",
                        reply_markup=get_back_menu()
                    )
                    return

                total_cost = batches * REBUILD_COST_COINS
                if user_data["coins"] < total_cost:
                    bot.send_message(
                        message.chat.id,
                        f"❌ موجودی شما کافی نیست!\n"
                        f"💸 هزینه {batches} بار بازسازی: **{format_num(total_cost)}** کوین\n"
                        f"💰 موجودی شما: **{format_num(user_data['coins'])}** کوین",
                        parse_mode="Markdown",
                        reply_markup=get_back_menu()
                    )
                    return

                added_pop = min(missing_pop, batches * REBUILD_POP_GAIN)
                user_data["coins"] -= total_cost
                c_info["pop"] = current_pop + added_pop
                c_info["destroyed"] = False
                trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"🏥 **بازسازی کشور با موفقیت انجام شد!**\n"
                f"➖➖➖➖➖➖➖➖➖➖\n"
                f"🏴 کشور: **{c_name}**\n"
                f"👥 جمعیت بازگشته: **+{format_num(added_pop)}** نفر\n"
                f"📊 جمعیت جدید کشور: **{format_num(c_info['pop'])}** نفر\n"
                f"💸 هزینه پرداختی: **{format_num(total_cost)}** کوین\n"
                f"💰 موجودی باقی‌مانده: **{format_num(user_data['coins'])}** کوین",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif action == "enter_promo":
            code = text.upper()
            with db_lock:
                promo = db["promo_codes"].get(code)
                if not promo:
                    bot.send_message(message.chat.id, "❌ کد جایزه نامعتبر است! دوباره تلاش کنید:", reply_markup=get_back_menu())
                    return
                if uid in promo["used_by"]:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "⚠️ شما قبلاً از این کد جایزه استفاده کرده‌اید!", reply_markup=get_main_menu())
                    return
                if len(promo["used_by"]) >= promo["max_uses"]:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ ظرفیت استفاده از این کد جایزه به پایان رسیده است!", reply_markup=get_main_menu())
                    return

                promo["used_by"].append(uid)
                earned_coins = promo.get("coins", 0)
                w_key = promo.get("weapon")
                w_qty = promo.get("weapon_qty", 0)

                if earned_coins > 0:
                    user_data["coins"] += earned_coins

                earned_weapon_text = ""
                if w_key and w_key in WEAPONS and w_qty > 0:
                    user_data["inventory"][w_key] = user_data["inventory"].get(w_key, 0) + w_qty
                    earned_weapon_text = f"\n🚀 سلاح دریافتی: **{w_qty} عدد {WEAPONS[w_key]['name']}**"

                trigger_save()

            user_states.pop(tg_id, None)
            coins_line = f"\n💰 مبلغ **{format_num(earned_coins)} کوین** به حساب شما واریز گردید." if earned_coins > 0 else ""
            bot.send_message(
                message.chat.id,
                f"🎉 کد جایزه `{code}` با موفقیت فعال شد!"
                f"{coins_line}"
                f"{earned_weapon_text}",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif action == "tr_coins_target":
            target_uid, target_data = find_user_by_custom_id(text)
            if not target_data:
                bot.send_message(message.chat.id, "❌ بازیکنی با این شناسه یافت نشد! دوباره وارد کنید:", reply_markup=get_back_menu())
                return
            if target_uid == uid:
                bot.send_message(message.chat.id, "❌ نمی‌توانید به خودتان سکه انتقال دهید!", reply_markup=get_back_menu())
                return

            check_and_reset_daily_transfers(user_data)
            rem_limit = DAILY_COIN_TRANSFER_LIMIT - user_data["daily_transfers"]["coins"]
            if rem_limit <= 0:
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, "❌ سقف انتقال سکه روزانه شما به پایان رسیده است!", reply_markup=get_main_menu())
                return

            user_states[tg_id] = {"action": "tr_coins_amount", "target_uid": target_uid}
            bot.send_message(
                message.chat.id,
                f"👤 گیرنده: **{target_data['name']}** (`{target_data['custom_id']}`)\n"
                f"💰 موجودی شما: {format_num(user_data['coins'])} کوین\n"
                f"⚖️ سقف مجاز انتقال باقی‌مانده امروز: **{format_num(rem_limit)}** کوین\n\n"
                f"🔢 مقدار سکه برای انتقال را وارد کنید:",
                parse_mode="Markdown",
                reply_markup=get_back_menu()
            )
            return

        elif action == "tr_coins_amount":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            amount = int(text)
            target_uid = state["target_uid"]

            with db_lock:
                check_and_reset_daily_transfers(user_data)
                rem_limit = DAILY_COIN_TRANSFER_LIMIT - user_data["daily_transfers"]["coins"]
                if amount > rem_limit:
                    bot.send_message(
                        message.chat.id,
                        f"❌ مبلغ وارد شده بیشتر از سقف مجاز روزانه شماست! حداکثر مجاز امروز: **{format_num(rem_limit)}** کوین",
                        parse_mode="Markdown",
                        reply_markup=get_back_menu()
                    )
                    return
                if amount > user_data["coins"]:
                    bot.send_message(message.chat.id, "❌ موجودی سکه شما کافی نیست!", reply_markup=get_back_menu())
                    return

                target_data = db["users"][target_uid]
                user_data["coins"] -= amount
                target_data["coins"] += amount
                user_data["daily_transfers"]["coins"] += amount
                trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ مبلغ **{format_num(amount)} کوین** با موفقیت به `{target_data['custom_id']}` منتقل شد!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            try:
                bot.send_message(
                    int(target_uid),
                    f"💰 **واریز وجه!**\nفرمانده `{user_data['custom_id']}` مبلغ **{format_num(amount)} کوین** برای شما ارسال کرد.",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
            return

        elif action == "tr_weapon_target":
            target_uid, target_data = find_user_by_custom_id(text)
            if not target_data:
                bot.send_message(message.chat.id, "❌ بازیکنی با این شناسه یافت نشد! دوباره وارد کنید:", reply_markup=get_back_menu())
                return
            if target_uid == uid:
                bot.send_message(message.chat.id, "❌ نمی‌توانید به خودتان سلاح انتقال دهید!", reply_markup=get_back_menu())
                return

            w_key = state["weapon_key"]
            w_info = WEAPONS[w_key]
            check_and_reset_daily_transfers(user_data)
            used_today = user_data["daily_transfers"]["weapons"].get(w_key, 0)
            rem_limit = w_info["daily_limit"] - used_today
            avail = user_data["inventory"].get(w_key, 0)

            if rem_limit <= 0 or avail <= 0:
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, "❌ امکان انتقال این سلاح وجود ندارد (موجودی یا سقف روزانه تمام شده است).", reply_markup=get_main_menu())
                return

            user_states[tg_id] = {
                "action": "tr_weapon_amount",
                "weapon_key": w_key,
                "target_uid": target_uid
            }
            bot.send_message(
                message.chat.id,
                f"🚀 انتقال **{w_info['name']}** به `{target_data['custom_id']}`\n"
                f"📦 موجودی شما: **{avail}** | ⚖️ سقف باقی‌مانده امروز: **{rem_limit}**\n"
                f"🔢 تعداد را وارد کنید:",
                parse_mode="Markdown",
                reply_markup=get_back_menu()
            )
            return

        elif action == "tr_weapon_amount":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            qty = int(text)
            w_key = state["weapon_key"]
            target_uid = state["target_uid"]
            w_info = WEAPONS[w_key]

            with db_lock:
                check_and_reset_daily_transfers(user_data)
                used_today = user_data["daily_transfers"]["weapons"].get(w_key, 0)
                rem_limit = w_info["daily_limit"] - used_today

                if qty > rem_limit:
                    bot.send_message(
                        message.chat.id,
                        f"❌ تعداد بیشتر از سقف روزانه است! حداکثر مجاز امروز برای این سلاح: **{rem_limit}** عدد",
                        parse_mode="Markdown",
                        reply_markup=get_back_menu()
                    )
                    return
                if qty > user_data["inventory"].get(w_key, 0):
                    bot.send_message(message.chat.id, "❌ موجودی این سلاح در انبار شما کافی نیست!", reply_markup=get_back_menu())
                    return

                target_data = db["users"][target_uid]
                target_sanc, t_rem_h = is_weapon_sanctioned(target_data, w_key)
                if target_sanc:
                    user_states.pop(tg_id, None)
                    bot.send_message(
                        message.chat.id,
                        f"🚫 انتقال لغو شد! سلاح **{w_info['name']}** برای گیرنده (`{target_data['custom_id']}`) به مدت {t_rem_h} ساعت تحریم است.",
                        parse_mode="Markdown",
                        reply_markup=get_main_menu()
                    )
                    return

                user_data["inventory"][w_key] -= qty
                target_data["inventory"][w_key] = target_data["inventory"].get(w_key, 0) + qty
                user_data["daily_transfers"]["weapons"][w_key] = used_today + qty
                trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ تعداد **{qty} عدد {w_info['name']}** با موفقیت به `{target_data['custom_id']}` منتقل شد!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            try:
                bot.send_message(
                    int(target_uid),
                    f"📦 **محموله نظامی دریافت شد!**\nفرمانده `{user_data['custom_id']}` تعداد **{qty} عدد {w_info['name']}** به زرادخانه شما فرستاد.",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
            return

        elif action == "ally_create_name":
            if len(text) < 3 or len(text) > 35:
                bot.send_message(message.chat.id, "❌ نام اتحاد باید بین ۳ تا ۳۵ کاراکتر باشد:", reply_markup=get_back_menu())
                return
            with db_lock:
                if user_data.get("alliance_id"):
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ شما هم‌اکنون عضو اتحاد هستید!", reply_markup=get_main_menu())
                    return
                if user_data["coins"] < ALLIANCE_CREATE_COST:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ موجودی سکه شما کافی نیست!", reply_markup=get_main_menu())
                    return
                ally_id = f"ALL-{db['next_ally_id']}"
                db["next_ally_id"] += 1
                user_data["coins"] -= ALLIANCE_CREATE_COST
                user_data["alliance_id"] = ally_id
                db["alliances"][ally_id] = {
                    "name": text,
                    "leader": uid,
                    "members": [uid],
                    "invites": [],
                    "treasury": 0
                }
                db["war_logs"].insert(0, f"🛡️ **تأسیس اتحاد جدید:** «{text}» (`{ally_id}`) توسط {user_data['country']} تشکیل شد!\n🕒 {get_iran_time_str()}")
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"🎉 اتحاد **{text}** با شناسه `{ally_id}` با موفقیت تأسیس شد!\n"
                f"اکنون از بخش «🤝 اتحادها» می‌توانید فرماندهان دیگر را دعوت کنید.",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif action == "ally_invite_uid":
            target_uid, target_data = find_user_by_custom_id(text)
            if not target_data or not target_uid:
                bot.send_message(message.chat.id, "❌ فرمانده‌ای با این شناسه یافت نشد! دوباره وارد کنید:", reply_markup=get_back_menu())
                return
            if target_uid == uid:
                bot.send_message(message.chat.id, "❌ نمی‌توانید خودتان را دعوت کنید!", reply_markup=get_back_menu())
                return
            if target_data.get("alliance_id"):
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, "❌ این فرمانده هم‌اکنون عضو اتحاد دیگری است!", reply_markup=get_main_menu())
                return

            aid = user_data.get("alliance_id")
            with db_lock:
                ainfo = db.get("alliances", {}).get(aid)
                if not ainfo:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ اتحاد یافت نشد!", reply_markup=get_main_menu())
                    return
                if target_uid not in ainfo["invites"]:
                    ainfo["invites"].append(target_uid)
                    trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ دعوت‌نامه رسمی اتحاد برای **{target_data['name']}** (`{target_data['custom_id']}`) ارسال شد!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            try:
                inv_markup = types.InlineKeyboardMarkup()
                inv_markup.add(types.InlineKeyboardButton("✅ پذیرش و عضویت در اتحاد", callback_data=f"ally_accept:{aid}"))
                bot.send_message(
                    int(target_uid),
                    f"🛡️ **دعوت‌نامه رسمی اتحاد!**\n"
                    f"فرمانده **{user_data['country'] or user_data['name']}** (`{user_data['custom_id']}`) شما را به اتحاد **{ainfo['name']}** (`{aid}`) دعوت کرده است.",
                    parse_mode="Markdown",
                    reply_markup=inv_markup
                )
            except Exception:
                pass
            return

        elif action == "ally_donate_amount":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            amt = int(text)
            aid = user_data.get("alliance_id")
            with db_lock:
                if user_data["coins"] < amt:
                    bot.send_message(message.chat.id, "❌ موجودی سکه شما کافی نیست!", reply_markup=get_back_menu())
                    return
                ainfo = db.get("alliances", {}).get(aid)
                if not ainfo:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ اتحاد یافت نشد!", reply_markup=get_main_menu())
                    return
                user_data["coins"] -= amt
                ainfo["treasury"] = ainfo.get("treasury", 0) + amt
                trigger_save()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ مبلغ **{format_num(amt)} کوین** به خزانه اتحاد **{ainfo['name']}** واریز شد!\n"
                f"💰 موجودی جدید خزانه اتحاد: **{format_num(ainfo['treasury'])}** کوین",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        elif action == "ally_chat_msg":
            msg_kind = "text"
            msg_payload = text
            sticker_file_id = None
            photo_file_id = None

            if message.content_type == "sticker" and message.sticker:
                msg_kind = "sticker"
                sticker_file_id = message.sticker.file_id
                msg_payload = message.sticker.emoji or "استیکر"
            elif message.content_type == "photo" and message.photo:
                msg_kind = "photo"
                photo_file_id = message.photo[-1].file_id
                msg_payload = text or "تصویر میدانی"
            else:
                if len(text) < 1:
                    bot.send_message(message.chat.id, "❌ لطفاً پیام متنی، استیکر یا تصویر ارسال کنید:", reply_markup=get_back_menu())
                    return

            aid = user_data.get("alliance_id")
            with db_lock:
                ainfo = db.get("alliances", {}).get(aid)
                if not ainfo:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ اتحاد یافت نشد!", reply_markup=get_main_menu())
                    return
                append_alliance_chat_message(ainfo, user_data, uid, msg_payload, kind=msg_kind)
                member_ids = [m for m in ainfo["members"] if m != uid]
                ally_title = ainfo["name"]
                trigger_save()

            sender_label = user_data["country"] or user_data["name"]
            chat_packet = (
                f"💬 **چت اتحاد [{ally_title}]**\n"
                f"👤 از طرف: **{sender_label}** (`{user_data['custom_id']}`)\n"
                f"🕒 {get_iran_time_str()}"
            )
            if msg_kind == "text":
                chat_packet = (
                    f"💬 **چت اتحاد [{ally_title}]**\n"
                    f"👤 از طرف: **{sender_label}** (`{user_data['custom_id']}`)\n"
                    f"💭 «{msg_payload}»\n"
                    f"🕒 {get_iran_time_str()}"
                )

            for m_uid in member_ids:
                try:
                    target_chat_id = int(m_uid)
                    if msg_kind == "sticker" and sticker_file_id:
                        bot.send_message(target_chat_id, chat_packet, parse_mode="Markdown")
                        bot.send_sticker(target_chat_id, sticker_file_id)
                    elif msg_kind == "photo" and photo_file_id:
                        caption_txt = f"{chat_packet}\n📝 {msg_payload}" if text else chat_packet
                        bot.send_photo(target_chat_id, photo_file_id, caption=caption_txt, parse_mode="Markdown")
                    else:
                        bot.send_message(target_chat_id, chat_packet, parse_mode="Markdown")
                except Exception:
                    pass

            bot.send_message(
                message.chat.id,
                f"✅ پیام شما در چت اتحاد [{ally_title}] ثبت و برای **{len(member_ids)}** هم‌پیمان ارسال شد.\n"
                "می‌توانید پیام بعدی را بفرستید یا روی **«🔙 بازگشت به منوی اصلی»** بزنید.",
                parse_mode="Markdown",
                reply_markup=get_back_menu()
            )
            return

        elif action == "un_write_res":
            if len(text) < 8:
                bot.send_message(message.chat.id, "❌ متن قطعنامه کوتاه است! حداقل ۸ کاراکتر بنویسید:", reply_markup=get_back_menu())
                return
            with db_lock:
                if user_data["coins"] < UN_RESOLUTION_COST:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ موجودی سکه شما برای ثبت قطعنامه کافی نیست!", reply_markup=get_main_menu())
                    return
                user_data["coins"] -= UN_RESOLUTION_COST
                proposer_country = user_data["country"] or user_data["name"]
                res_obj = {
                    "proposer": proposer_country,
                    "proposer_uid": user_data["custom_id"],
                    "text": text,
                    "yes_votes": [uid],
                    "no_votes": [],
                    "created_at": get_iran_time_str()
                }
                db["un_resolutions"].insert(0, res_obj)
                db["un_resolutions"] = db["un_resolutions"][:15]
                db["war_logs"].insert(0, f"🇺🇳 **قطعنامه جدید در سازمان ملل** از سوی **{proposer_country}**: «{text}»\n🕒 {get_iran_time_str()}")
                db["war_logs"] = db["war_logs"][:30]
                all_ids = [u for u in db["users"].keys() if u != uid]
                trigger_save()

            un_broadcast_msg = (
                "🇺🇳 **جلسه اضطراری شورای امنیت سازمان ملل**\n"
                "➖➖➖➖➖➖➖➖➖➖\n"
                f"🏳️ پیشنهاددهنده: **{proposer_country}** (`{user_data['custom_id']}`)\n"
                f"📜 متن قطعنامه:\n«{text}»\n"
                f"🕒 {get_iran_time_str()}\n\n"
                "برای ثبت رأی موافق یا مخالف وارد بخش **«🇺🇳 سازمان ملل»** شوید."
            )

            def broadcast_un(targets, msg_t):
                for t_uid in targets:
                    try:
                        bot.send_message(int(t_uid), msg_t, parse_mode="Markdown")
                        time.sleep(0.05)
                    except Exception:
                        pass

            if all_ids:
                threading.Thread(target=broadcast_un, args=(all_ids, un_broadcast_msg), daemon=True).start()

            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                "✅ قطعنامه شما در سازمان ملل ثبت شد و به رأی‌گیری جهانی گذاشته شد!",
                reply_markup=get_main_menu()
            )
            return

    # --- دکمه‌های منوی اصلی ---
    if text == "🌍 کشورگیری":
        if user_data["country"] is not None:
            c_info = db["countries"][user_data["country"]]
            bot.send_message(
                message.chat.id,
                f"⚠️ شما هم‌اکنون حاکم کشور **{user_data['country']}** هستید (جمعیت: {format_num(c_info['pop'])} نفر).\n"
                f"برای انتخاب کشور جدید، ابتدا باید از بخش «🏳️ خروج از کشور / تسلیم» خارج شوید.",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return
        markup = build_country_keyboard(0, mode="claim")
        bot.send_message(
            message.chat.id,
            "🌍 **انتخاب کشور**\nیکی از کشورهای آزاد جهان را برای فرمانروایی انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=markup
        )
        return

    if not requires_country(user_data):
        send_country_required_msg(message.chat.id)
        return

    if text == "🗺 کشورهای ثبت‌شده":
        with db_lock:
            claimed_lines = []
            for c_name in ALL_COUNTRIES:
                c_info = db["countries"].get(c_name, {})
                owner_id = c_info.get("owner")
                if owner_id and not c_info.get("destroyed"):
                    owner_u = db["users"].get(owner_id, {})
                    owner_cid = owner_u.get("custom_id", "نامشخص")
                    claimed_lines.append(f"{c_name} | 🆔 `{owner_cid}`")

        if not claimed_lines:
            bot.send_message(
                message.chat.id,
                "🗺 هنوز هیچ کشوری توسط بازیکنان ثبت نشده است!",
                reply_markup=get_main_menu()
            )
            return

        header = f"🗺 **کشورهای ثبت‌شده ({len(claimed_lines)} کشور):**\n➖➖➖➖➖➖➖➖➖➖\n"
        body = "\n".join(claimed_lines)
        full_msg = header + body
        if len(full_msg) <= 4000:
            bot.send_message(message.chat.id, full_msg, parse_mode="Markdown", reply_markup=get_main_menu())
        else:
            bot.send_message(message.chat.id, full_msg[:4000], parse_mode="Markdown")
            bot.send_message(message.chat.id, full_msg[4000:], parse_mode="Markdown", reply_markup=get_main_menu())
        return

    elif text == "⚔️ حمله":
        has_any_enemy = False
        for c_name in ALL_COUNTRIES:
            c_info = db["countries"].get(c_name, {})
            if c_info.get("owner") and not c_info.get("destroyed") and c_name != user_data["country"]:
                has_any_enemy = True
                break

        if not has_any_enemy:
            bot.send_message(
                message.chat.id,
                "🏳️ در حال حاضر هیچ کشور ثبت‌شده دیگری برای حمله وجود ندارد!",
                reply_markup=get_main_menu()
            )
            return

        markup = build_country_keyboard(0, mode="attack", exclude_country=user_data["country"])
        bot.send_message(
            message.chat.id,
            "⚔️ **اتاق جنگ**\nکشور مورد نظر برای حمله را انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "🚫 تحریم سلاح":
        sanc_targets = []
        for c_name in ALL_COUNTRIES:
            c_info = db["countries"].get(c_name, {})
            owner_id = c_info.get("owner")
            if owner_id and owner_id != uid and owner_id in db["users"] and not c_info.get("destroyed"):
                sanc_targets.append(c_name)

        if not sanc_targets:
            bot.send_message(
                message.chat.id,
                "🏳️ در حال حاضر حریف فعالی برای اعمال تحریم تسلیحاتی وجود ندارد!",
                reply_markup=get_main_menu()
            )
            return

        markup = types.InlineKeyboardMarkup(row_width=2)
        btns = []
        for c_name in sanc_targets[:36]:
            idx = ALL_COUNTRIES.index(c_name)
            btns.append(types.InlineKeyboardButton(c_name, callback_data=f"sanc_t:{idx}"))
        markup.add(*btns)
        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))

        bot.send_message(
            message.chat.id,
            f"🚫 **سامانه تحریم تسلیحاتی حریفان**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"💸 هزینه تحریم هر سلاح به مدت ۲۴ ساعت: **{format_num(SANCTION_WEAPON_COST)}** کوین (۳۰ کا)\n"
            f"💰 موجودی شما: **{format_num(user_data['coins'])}** کوین\n\n"
            f"کشور/بازیکن حریف را برای انتخاب سلاح تحریمی برگزینید:",
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "🏥 بازسازی کشور":
        c_name = user_data["country"]
        c_info = db["countries"][c_name]
        elapsed_since_attack = time.time() - c_info.get("last_attacked_ts", 0)
        if elapsed_since_attack < REBUILD_ATTACK_COOLDOWN:
            rem_sec = int(REBUILD_ATTACK_COOLDOWN - elapsed_since_attack)
            rem_mins = max(1, (rem_sec + 59) // 60)
            bot.send_message(
                message.chat.id,
                f"⏳ **مرکز بازسازی موقتاً غیرفعال است!**\n"
                f"به کشور **{c_name}** حمله شده است؛ به دلیل وضعیت جنگی، تا **{rem_mins} دقیقه** دیگر امکان ترمیم و بازسازی وجود ندارد.",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        current_pop = c_info.get("pop", 0)
        missing_pop = max(0, INITIAL_POPULATION - current_pop)

        if missing_pop <= 0:
            bot.send_message(
                message.chat.id,
                f"🏥 **مرکز بازسازی و امداد ملی ({c_name})**\n"
                f"➖➖➖➖➖➖➖➖➖➖\n"
                f"✅ جمعیت کشور شما هم‌اکنون کامل است (**{format_num(current_pop)}** نفر) و نیازی به بازسازی ندارید!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        max_batches = (missing_pop + REBUILD_POP_GAIN - 1) // REBUILD_POP_GAIN
        affordable_batches = user_data["coins"] // REBUILD_COST_COINS
        user_states[tg_id] = {"action": "rebuild_count"}
        bot.send_message(
            message.chat.id,
            f"🏥 **مرکز بازسازی و امداد ملی ({c_name})**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"👥 جمعیت فعلی: **{format_num(current_pop)}** از {format_num(INITIAL_POPULATION)} نفر\n"
            f"📉 جمعیت از دست رفته: **{format_num(missing_pop)}** نفر\n"
            f"💊 تعرفه هر مرحله بازسازی: **{REBUILD_COST_COINS} کوین** = **+{format_num(REBUILD_POP_GAIN)} نفر**\n"
            f"💰 موجودی شما: **{format_num(user_data['coins'])}** کوین (توان خرید تا {affordable_batches} مرحله | حداکثر مورد نیاز: {max_batches} مرحله)\n\n"
            f"🔢 چند مرحله بازسازی انجام شود؟ (عدد وارد کنید):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )

    elif text == "🏛 دولت و اقتصاد":
        c_name = user_data["country"]
        buildings = user_data.setdefault("buildings", {k: 0 for k in STATE_BUILDINGS})
        hourly = calc_hourly_income(user_data)
        quarter_rate = int(hourly / 4)
        pending_coins, elapsed_quarters, _ = calc_pending_state_income(user_data)

        markup = types.InlineKeyboardMarkup(row_width=1)
        if hourly > 0:
            markup.add(types.InlineKeyboardButton(
                f"💰 برداشت درآمد انباشته ({format_num(pending_coins)} کوین)",
                callback_data="collect_state_income"
            ))

        lines = [
            f"🏛 **وزارت اقتصاد و زیرساخت‌های دولتی ({c_name})**",
            "➖➖➖➖➖➖➖➖➖➖",
            f"💵 نرخ درآمد: **{format_num(quarter_rate)} کوین در هر یک ربع** ({format_num(hourly)} کوین/ساعت)",
            f"🏦 درآمد جمع‌شده فعلی: **{format_num(pending_coins)} کوین** ({elapsed_quarters} از حداکثر {MAX_INCOME_ACCUMULATE_QUARTERS} ربع)",
            f"💳 موجودی خزانه شما: **{format_num(user_data['coins'])}** کوین\n",
            "🏗️ **زیرساخت‌های قابل ساخت و ارتقا:**"
        ]

        for b_key, b_info in STATE_BUILDINGS.items():
            lvl = buildings.get(b_key, 0)
            q_inc = int(b_info["hourly_income"] / 4)
            lines.append(
                f"{b_info['name']} [سطح {lvl}/{b_info['max_level']}]\n"
                f"   💵 هزینه ساخت: {format_num(b_info['cost'])} کوین | 📈 درآمد: +{format_num(q_inc)} کوین/ربع (+{format_num(b_info['hourly_income'])}/ساعت)"
            )
            if lvl < b_info["max_level"]:
                markup.add(types.InlineKeyboardButton(
                    f"➕ ساخت {b_info['name']} ({format_num(b_info['cost'])} کوین)",
                    callback_data=f"build_st:{b_key}"
                ))

        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.send_message(
            message.chat.id,
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "🏦 وام کسب‌وکار":
        c_name = user_data["country"]
        buildings = user_data.setdefault("buildings", {k: 0 for k in STATE_BUILDINGS})
        active_loan = get_active_loan_info(user_data)

        markup = types.InlineKeyboardMarkup(row_width=1)
        if active_loan:
            loan_msg = (
                f"🏦 **وضعیت وام ساخت کسب‌وکار ({c_name})**\n"
                f"➖➖➖➖➖➖➖➖➖➖\n"
                f"📌 شما هم‌اکنون یک وام فعال دارید؛ تا زمان تسویه کامل آن امکان دریافت وام دوم وجود ندارد.\n\n"
                f"🏗️ زیرساخت احداث‌شده: **{active_loan.get('building_name', 'کسب‌وکار دولتی')}**\n"
                f"💳 مانده اقساط وام: **{format_num(active_loan.get('remaining', 0))} کوین**\n"
                f"⚙️ نحوه تسویه: **هر یک ربع (۱۵ دقیقه)**، **{int(LOAN_INSTALLMENT_SHARE * 100)}٪** از درآمد همان ربع به‌صورت خودکار صرف قسط وام می‌شود تا مانده وام صفر شود."
            )
            markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
            bot.send_message(message.chat.id, loan_msg, parse_mode="Markdown", reply_markup=markup)
            return

        lines = [
            f"🏦 **بانک توسعه کسب‌وکار و زیرساخت ({c_name})**",
            "➖➖➖➖➖➖➖➖➖➖",
            "💡 در این بخش، وام به صورت **پول نقد آزاد** به حساب شما واریز نمی‌شود؛ بلکه بانک مستقیماً کسب‌وکار/زیرساخت درآمدزا را برای شما می‌سازد.",
            f"📊 بازپرداخت وام برابر **۱۲۰٪** هزینه ساخت است و **هر یک ربع (۱۵ دقیقه)**، **۵۰٪** از درآمد همان ربع به‌صورت خودکار صرف قسط می‌شود تا وام کاملاً تمام شود.\n",
            "🏗️ **انتخاب کسب‌وکار / زیرساخت برای احداث با وام:**"
        ]

        has_option = False
        for b_key, b_info in STATE_BUILDINGS.items():
            lvl = buildings.get(b_key, 0)
            if lvl < b_info["max_level"]:
                has_option = True
                repay_amt = int(b_info["cost"] * LOAN_REPAYMENT_RATIO)
                q_inc = int(b_info["hourly_income"] / 4)
                lines.append(
                    f"• {b_info['name']} [سطح {lvl + 1}/{b_info['max_level']}]\n"
                    f"   📈 درآمد: +{format_num(q_inc)} کوین/ربع | 💳 کل اقساط: {format_num(repay_amt)} کوین"
                )
                markup.add(types.InlineKeyboardButton(
                    f"🏗️ ساخت {b_info['name']} با وام (اقساط: {format_num(repay_amt)} کوین)",
                    callback_data=f"loan_b:{b_key}"
                ))

        if not has_option:
            lines.append("✅ تمام زیرساخت‌های درآمدزای شما در حداکثر سطح قرار دارند.")

        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown", reply_markup=markup)

    elif text == "🤝 اتحادها":
        aid = user_data.get("alliance_id")
        markup = types.InlineKeyboardMarkup(row_width=1)

        if aid and aid in db.get("alliances", {}):
            ainfo = db["alliances"][aid]
            is_leader = (ainfo["leader"] == uid)
            leader_u = db["users"].get(ainfo["leader"], {})
            leader_label = leader_u.get("country") or leader_u.get("name", "نامشخص")
            msg_txt = (
                f"🛡️ **اتحاد شما: {ainfo['name']}** (`{aid}`)\n"
                f"➖➖➖➖➖➖➖➖➖➖\n"
                f"👑 رهبر اتحاد: **{leader_label}** (`{leader_u.get('custom_id', '')}`)\n"
                f"👥 تعداد اعضا: **{len(ainfo['members'])}/{ALLIANCE_MAX_MEMBERS}**\n"
                f"💰 خزانه مشترک اتحاد: **{format_num(ainfo.get('treasury', 0))}** کوین"
            )
            markup.add(types.InlineKeyboardButton("💬 ورود به چت اتحاد", callback_data="ally_chat"))
            if is_leader:
                markup.add(types.InlineKeyboardButton("📨 دعوت فرمانده جدید به اتحاد", callback_data="ally_invite"))
            markup.add(
                types.InlineKeyboardButton("💰 واریز به خزانه اتحاد", callback_data="ally_donate"),
                types.InlineKeyboardButton("📋 مشاهده لیست اتحادهای جهان", callback_data="ally_list"),
                types.InlineKeyboardButton("🏳️ خروج از اتحاد", callback_data="ally_leave")
            )
        else:
            msg_txt = (
                "🛡️ **سامانه اتحادهای بین‌المللی**\n"
                "➖➖➖➖➖➖➖➖➖➖\n"
                "شما در حال حاضر عضو هیچ اتحادی نیستید.\n"
                f"با هزینه **{format_num(ALLIANCE_CREATE_COST)} کوین** می‌توانید اتحاد خود را بسازید یا به اتحادهای موجود بپیوندید."
            )
            markup.add(
                types.InlineKeyboardButton(f"🛡️ تأسیس اتحاد جدید ({format_num(ALLIANCE_CREATE_COST)} کوین)", callback_data="ally_create"),
                types.InlineKeyboardButton("📋 مشاهده لیست اتحادهای جهان", callback_data="ally_list")
            )

        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.send_message(message.chat.id, msg_txt, parse_mode="Markdown", reply_markup=markup)

    elif text == "🇺🇳 سازمان ملل":
        res_list = db.get("un_resolutions", [])
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(types.InlineKeyboardButton(f"📜 ثبت قطعنامه جدید ({format_num(UN_RESOLUTION_COST)} کوین)", callback_data="un_new_res"))

        if not res_list:
            msg_body = (
                "🇺🇳 **شورای امنیت سازمان ملل متحد**\n"
                "➖➖➖➖➖➖➖➖➖➖\n"
                "در حال حاضر هیچ قطعنامه فعالی ثبت نشده است.\n"
                "می‌توانید با ثبت قطعنامه، طرح صلح، تحریم یا هشدار جهانی را به رأی کشورهای عضو بگذارید."
            )
        else:
            lines = ["🇺🇳 **شورای امنیت سازمان ملل متحد (آخرین قطعنامه‌ها)**\n➖➖➖➖➖➖➖➖➖➖"]
            for idx, r_item in enumerate(res_list[:5]):
                yes_c = len(r_item.get("yes_votes", []))
                no_c = len(r_item.get("no_votes", []))
                lines.append(
                    f"📌 **قطعنامه #{idx + 1}** از سوی **{r_item['proposer']}**:\n"
                    f"«{r_item['text']}»\n"
                    f"✅ موافق: {yes_c} | ❌ مخالف: {no_c} | 🕒 {r_item.get('created_at', '')}\n"
                )
                markup.add(
                    types.InlineKeyboardButton(f"✅ موافق #{idx + 1}", callback_data=f"un_vote:{idx}:yes"),
                    types.InlineKeyboardButton(f"❌ مخالف #{idx + 1}", callback_data=f"un_vote:{idx}:no")
                )
            msg_body = "\n".join(lines)

        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.send_message(message.chat.id, msg_body, parse_mode="Markdown", reply_markup=markup)

    elif text == "👤 پروفایل کاربر":
        c_name = user_data["country"]
        pop = db["countries"][c_name]["pop"]
        c_text = f"{c_name} (جمعیت: {format_num(pop)} نفر)"

        aid = user_data.get("alliance_id")
        ally_text = db["alliances"][aid]["name"] if (aid and aid in db.get("alliances", {})) else "بدون اتحاد"

        inv_lines = []
        for w_key, w_info in WEAPONS.items():
            cnt = user_data["inventory"].get(w_key, 0)
            if cnt > 0:
                inv_lines.append(f"  • {w_info['name']}: **{cnt}** عدد")
        inv_text = "\n".join(inv_lines) if inv_lines else "  ❌ بدون سلاح"

        check_and_reset_daily_coin_loot(user_data)
        loot_used = user_data["daily_coin_loot"]["count"]
        hourly_income = calc_hourly_income(user_data)

        active_sanctions = cleanup_expired_sanctions(user_data)
        sanc_lines = []
        for w_k, exp_ts in active_sanctions.items():
            if exp_ts > time.time() and w_k in WEAPONS:
                rem_h = max(1, int((exp_ts - time.time() + 3599) // 3600))
                sanc_lines.append(f"  🚫 {WEAPONS[w_k]['name']} ({rem_h} ساعت باقی)")
        sanc_text = "\n".join(sanc_lines) if sanc_lines else "  ✅ بدون تحریم فعال"

        active_loan = get_active_loan_info(user_data)
        loan_text = (
            f"  💳 {active_loan.get('building_name', 'وام زیرساخت')}: **{format_num(active_loan.get('remaining', 0))} کوین** باقی‌مانده"
            if active_loan else "  ✅ بدون وام فعال"
        )

        profile_msg = (
            f"👤 **پرونده فرماندهی**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🎖 نام فرمانده: **{user_data['name']}**\n"
            f"🆔 شناسه اختصاصی: `{user_data['custom_id']}`\n"
            f"🏴 کشور تحت کنترل: **{c_text}**\n"
            f"🛡️ اتحاد: **{ally_text}**\n"
            f"💰 موجودی خزانه: **{format_num(user_data['coins'])}** کوین\n"
            f"🏛 درآمد ساعتی دولت: **{format_num(hourly_income)}** کوین/ساعت\n"
            f"🏦 وضعیت وام کسب‌وکار:\n{loan_text}\n"
            f"⚔️ غنیمت سکه امروز: **{loot_used}/{DAILY_LOOT_COIN_LIMIT}** بار\n"
            f"☠️ کشورهای فتح/نابود شده: **{user_data['kills']}**\n"
            f"💥 کل تلفات واردشده به دشمنان: **{format_num(user_data['total_damage'])}** نفر\n"
            f"🕒 زمان سرور: {get_iran_time_str()}\n\n"
            f"🚫 **وضعیت تحریم‌های شما:**\n{sanc_text}\n\n"
            f"🚀 **زرادخانه تسلیحات:**\n{inv_text}"
        )
        bot.send_message(message.chat.id, profile_msg, parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "🛒 خرید تجهیزات":
        markup = types.InlineKeyboardMarkup(row_width=1)
        shop_lines = [
            f"🛒 **فروشگاه تسلیحات نظامی**\n💰 موجودی شما: **{format_num(user_data['coins'])}** کوین\n➖➖➖➖➖➖➖➖➖➖"
        ]
        for w_key, w_info in WEAPONS.items():
            shop_lines.append(
                f"{w_info['name']}\n   💵 قیمت: {format_num(w_info['price'])} کوین | 💥 آسیب: {format_num(w_info['damage'])} نفر"
            )
            markup.add(types.InlineKeyboardButton(
                f"خرید {w_info['name']} ({format_num(w_info['price'])} کوین)",
                callback_data=f"buy_w:{w_key}"
            ))
        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))
        bot.send_message(
            message.chat.id,
            "\n".join(shop_lines),
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "📢 صدور بیانیه":
        user_states[tg_id] = {"action": "write_statement"}
        bot.send_message(
            message.chat.id,
            f"📢 **صدور بیانیه رسمی جهانی**\n"
            f"متن بیانیه، تهدید یا اعلام اتحاد خود را بنویسید تا در اخبار کل جهان منتشر شود.\n"
            f"🎁 پاداش صدور بیانیه: **+{STATEMENT_REWARD_COINS} کوین**",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )

    elif text == "🏆 رتبه‌بندی":
        sorted_users = sorted(
            db["users"].values(),
            key=lambda u: (u["kills"], u["total_damage"], u["coins"]),
            reverse=True
        )[:10]

        lines = ["🏆 **۱۰ ابرقدرت برتر جهان**\n➖➖➖➖➖➖➖➖➖➖"]
        medals = ["🥇", "🥈", "🥉"]
        for i, u in enumerate(sorted_users):
            rank_icon = medals[i] if i < 3 else f"{i + 1}."
            c_label = u["country"] if u["country"] else "بدون کشور"
            lines.append(
                f"{rank_icon} **{u['name']}** (`{u['custom_id']}`) - {c_label}\n"
                f"   ☠️ فتح: {u['kills']} | 💥 آسیب: {format_num(u['total_damage'])} | 💰 {format_num(u['coins'])}"
            )
        bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "🎁 پاداش روزانه":
        today = get_today_str()
        with db_lock:
            if user_data.get("last_daily") == today:
                bot.send_message(
                    message.chat.id,
                    "⏳ شما پاداش روزانه امروز خود را دریافت کرده‌اید! فردا (به وقت ایران) دوباره مراجعه کنید.",
                    reply_markup=get_main_menu()
                )
                return
            user_data["last_daily"] = today
            user_data["coins"] += DAILY_REWARD_COINS
            trigger_save()

        bot.send_message(
            message.chat.id,
            f"🎁 **پاداش روزانه دریافت شد!**\n"
            f"💰 مبلغ **{DAILY_REWARD_COINS} کوین** به خزانه شما اضافه شد.\n"
            f"💳 موجودی فعلی: **{format_num(user_data['coins'])}** کوین",
            parse_mode="Markdown",
            reply_markup=get_main_menu()
        )

    elif text == "📰 گزارش جنگ‌ها":
        logs = db.get("war_logs", [])
        if not logs:
            bot.send_message(message.chat.id, "📰 هنوز هیچ نبرد یا رویداد مهمی در جهان ثبت نشده است.", reply_markup=get_main_menu())
            return
        msg_logs = "📰 **آخرین اخبار و گزارش‌های جنگ جهانی**\n➖➖➖➖➖➖➖➖➖➖\n\n" + "\n\n".join(logs[:10])
        bot.send_message(message.chat.id, msg_logs, parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "🎟 کد جایزه":
        user_states[tg_id] = {"action": "enter_promo"}
        bot.send_message(
            message.chat.id,
            "🎟 لطفاً **کد جایزه** خود را وارد کنید:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )

    elif text == "💸 انتقال سکه و سلاح":
        check_and_reset_daily_transfers(user_data)
        rem_coins = DAILY_COIN_TRANSFER_LIMIT - user_data["daily_transfers"]["coins"]
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(
            types.InlineKeyboardButton(f"💰 انتقال سکه (باقی‌مانده امروز: {format_num(rem_coins)} کوین)", callback_data="tr_coins"),
            types.InlineKeyboardButton("🚀 انتقال تجهیزات و سلاح", callback_data="tr_weapons"),
            types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main")
        )
        bot.send_message(
            message.chat.id,
            f"💸 **سامانه انتقال منابع به سایر فرماندهان**\n"
            f"🆔 شناسه شما: `{user_data['custom_id']}`\n"
            f"⚖️ سقف انتقال سکه روزانه: {format_num(DAILY_COIN_TRANSFER_LIMIT)} کوین\n"
            f"⚖️ سقف انتقال سلاح روزانه: بسته به قدرت سلاح (بین ۱ تا ۲۵ عدد)\n\n"
            f"نوع انتقال را انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "🏳️ خروج از کشور / تسلیم":
        if user_data["country"] is None:
            bot.send_message(message.chat.id, "❌ شما در حال حاضر هیچ کشوری ندارید!", reply_markup=get_main_menu())
            return
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✅ بله، تسلیم می‌شوم (نابودی تمام تجهیزات)", callback_data="confirm_surrender"),
            types.InlineKeyboardButton("❌ انصراف", callback_data="back_main")
        )
        bot.send_message(
            message.chat.id,
            f"⚠️ **هشدار بسیار مهم!**\n"
            f"آیا مطمئن هستید که می‌خواهید از کشور **{user_data['country']}** خارج شوید و تسلیم شوید؟\n\n"
            f"🔴 با خروج از کشور، **تمام سلاح‌ها و تجهیزات نظامی شما به طور کامل نابود خواهند شد** و کشور آزاد می‌شود!",
            parse_mode="Markdown",
            reply_markup=markup
        )

    else:
        bot.send_message(message.chat.id, "❓ دستور نامشخص است. لطفاً از دکمه‌های منو استفاده کنید:", reply_markup=get_main_menu())

# ==============================================================================
# ۱۰. وب‌سرور Flask و دریافت فوق‌سریع آپدیت‌های تلگرام (Webhook / Health)
# ==============================================================================
WEBHOOK_PATH = f"/webhook/{BOT_TOKEN}"

@app.route("/")
def health_check():
    return f"World War Telegram Bot is Running! (Iran Time: {get_iran_time_str()})", 200

@app.route("/health")
def deep_health_check():
    return {"status": "ok", "iran_time": get_iran_time_str(), "users_count": len(db.get("users", {}))}, 200

@app.route(WEBHOOK_PATH, methods=["POST"])
def telegram_webhook():
    if request.headers.get("content-type") == "application/json":
        json_string = request.get_data().decode("utf-8")
        update = telebot.types.Update.de_json(json_string)
        threading.Thread(target=bot.process_new_updates, args=([update],), daemon=True).start()
        return "", 200
    abort(403)

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, use_reloader=False, threaded=True)

# ==============================================================================
# ۱۱. نقطه شروع اجرای برنامه
# ==============================================================================
if __name__ == "__main__":
    load_db_from_github()
    threading.Thread(target=background_sync_worker, daemon=True).start()
    threading.Thread(target=quarter_hour_business_worker, daemon=True).start()
    threading.Thread(target=keep_alive_worker, daemon=True).start()

    print("🚀 ربات بازی جنگ جهانی با موفقیت روشن شد!")

    # اگر آدرس بیرونی Render تنظیم شده باشد از Webhook استفاده می‌شود (بدون هیچ‌گونه قطعی و تداخل 409)
    if RENDER_EXTERNAL_URL.startswith("http"):
        webhook_full_url = RENDER_EXTERNAL_URL.rstrip("/") + WEBHOOK_PATH
        try:
            bot.remove_webhook()
            time.sleep(0.5)
            bot.set_webhook(url=webhook_full_url, drop_pending_updates=True)
            print(f"🌐 حالت Webhook روی {RENDER_EXTERNAL_URL} فعال شد.")
        except Exception as e:
            print(f"⚠️ خطا در ثبت Webhook: {e}")
        run_flask()
    else:
        # در صورت نبود RENDER_EXTERNAL_URL، اجرای وب‌سرور در پس‌زمینه و Polling پایدار
        threading.Thread(target=run_flask, daemon=True).start()
        try:
            bot.remove_webhook()
            time.sleep(1)
        except Exception:
            pass

        while True:
            try:
                bot.polling(none_stop=True, interval=0.5, timeout=15, long_polling_timeout=10)
            except Exception as e:
                print(f"⚠️ خطای موقت در polling: {e}")
                time.sleep(3)
