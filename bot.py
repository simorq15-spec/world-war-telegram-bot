import os
import re
import json
import time
import base64
import random
import threading
from datetime import datetime, timedelta
import requests
from flask import Flask, request
import telebot
from telebot import types, apihelper

# ==============================================================================
# ۱. تنظیمات و متغیرهای محیطی (Render Environment Variables)
# ==============================================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "123456789"))

# پشتیبانی از چند ادمین (با کاما جدا کنید، مثال: 123456789,987654321)
_raw_admins = os.environ.get("ADMIN_IDS", str(ADMIN_ID))
ADMIN_IDS = {int(x.strip()) for x in _raw_admins.split(",") if x.strip().isdigit()}
ADMIN_IDS.add(ADMIN_ID)

def is_admin(user_id):
    return int(user_id) in ADMIN_IDS

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "")  # فرمت: username/repo_name
GITHUB_FILE_PATH = os.environ.get("GITHUB_FILE_PATH", "database.json")
RENDER_EXTERNAL_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")

# تنظیم timeout امن برای جلوگیری از هنگ کردن اتصال تلگرام
apihelper.CONNECT_TIMEOUT = 15
apihelper.READ_TIMEOUT = 25

# استفاده از threaded=False برای جلوگیری از Deadlock روی RLock در Render
bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
app = Flask(__name__)

db_lock = threading.RLock()
user_states = {}

# ==============================================================================
# ۲. لیست کامل ۱۹۵ کشور جهان (با پرچم و نام فارسی)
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
    "🇿🇦 آفریقای جنوبی", "🇰🇪 کنیا", "🇺🇬 اوگاندا", "🇸🇩 سودان", "🇩🇿 الجزایر",
    "🇲🇦 مراکش", "🇦🇴 آنگولا", "🇬🇭 غنا", "🇲🇿 موزامبیک", "🇲🇬 ماداگاسکار",
    "🇨🇮 ساحل عاج", "🇨🇲 کامرون", "🇳🇪 نیجر", "🇲🇱 مالی", "🇧🇫 بورکینافاسو",
    "🇲🇼 مالاوی", "🇿🇲 زامبیا", "🇸🇳 سنگال", "🇹🇩 چاد", "🇸🇴 سومالی",
    "🇿🇼 زیمبابوه", "🇬🇳 گینه", "🇷🇼 رواندا", "🇧🇯 بنین", "🇧🇮 بوروندی",
    "🇹🇳 تونس", "🇸🇸 سودان جنوبی", "🇹🇬 توگو", "🇸🇱 سیرالئون", "🇱🇾 لیبی",
    "🇨🇬 جمهوری کنگو", "🇱🇷 لیبریا", "🇨🇫 آفریقای مرکزی", "🇲🇷 موریتانی", "🇪🇷 اریتره",
    "🇳🇦 نامیبیا", "🇬🇲 گامبیا", "🇧🇼 بوتسوانا", "🇬🇦 گابن", "🇱🇸 لسوتو",
    "🇬🇼 گینه بیسائو", "🇬🇶 گینه استوایی", "🇲🇺 موریس", "🇸🇿 اسواتینی", "🇩🇯 جیبوتی",
    "🇰🇲 کومور", "🇨🇻 کیپ ورد", "🇸🇹 سائوتومه و پرنسیپ", "🇸🇨 سیشل", "🇦🇺 استرالیا",
    "🇳🇿 نیوزیلند", "🇵🇬 پاپوآ گینه نو", "🇫🇯 فیجی", "🇸🇧 جزایر سلیمان", "🇻🇺 وانواتو",
    "🇼🇸 ساموآ", "🇰🇮 کیریباتی", "🇹🇴 تونگا", "🇫🇲 میکرونزی", "🇵🇼 پالائو",
    "🇲🇭 جزایر مارشال", "🇹🇻 تووالو", "🇳🇷 نائورو"
]

# ==============================================================================
# ۳. تسلیحات (جهانی + موشک‌های ایرانی با قیمت و قدرت متعادل‌شده)
# ==============================================================================
WEAPONS = {
    "w1": {"name": "💣 خمپاره ۶۰ میلی‌متری M224", "price": 120, "damage": 650, "daily_limit": 25},
    "w2": {"name": "💥 بمب خوشه‌ای MK-20 راکای", "price": 320, "damage": 1750, "daily_limit": 18},
    "w3": {"name": "🚀 موشک تاکتیکی MGM-140 ATACMS", "price": 750, "damage": 4400, "daily_limit": 12},
    "w4": {"name": "🛩 پهپاد رزمی MQ-9 ریپر", "price": 1350, "damage": 8200, "daily_limit": 10},
    "w5": {"name": "🛡️ توپخانه خودکششی PzH 2000", "price": 2100, "damage": 13000, "daily_limit": 7},
    "w6": {"name": "✈️ بمب‌افکن راهبردی B-2 Spirit", "price": 3200, "damage": 20500, "daily_limit": 5},
    "w7": {"name": "☄️ موشک بالستیک قاره‌پیما RS-28 سرمات", "price": 4600, "damage": 29500, "daily_limit": 3},
    "w8": {"name": "🚢 زیردریایی هسته‌ای کلاس اوهایو", "price": 6200, "damage": 39500, "daily_limit": 2},
    "w9": {"name": "⚡ جنگ‌افزار لیزری مداری و هایپرسونیک", "price": 7200, "damage": 45000, "daily_limit": 2},
    "w10": {"name": "☢️ کلاهک هیدروشیمی TSAR-X", "price": 8500, "damage": 54000, "daily_limit": 1},
    # موشک‌های ایرانی (قیمت در محدوده ~۳ کا و قدرت متعادل‌تر از بمب هیدروشیمی)
    "ir1": {"name": "🇮🇷🚀 فاتح-۱۱۰ / ذوالفقار", "price": 2600, "damage": 15500, "daily_limit": 8},
    "ir2": {"name": "🇮🇷🚀 قدر و عماد", "price": 2900, "damage": 18500, "daily_limit": 5},
    "ir3": {"name": "🇮🇷🚀 حاج‌قاسم", "price": 3200, "damage": 21500, "daily_limit": 3},
    "ir4": {"name": "🇮🇷🚀 سجیل دو‌مرحله‌ای", "price": 3600, "damage": 24500, "daily_limit": 2},
    "ir5": {"name": "🇮🇷⚡ هایپرسونیک فتاح", "price": 4200, "damage": 28000, "daily_limit": 2},
    "ir6": {"name": "🇮🇷🚀 خرمشهر-۴ (خیبر)", "price": 4800, "damage": 31500, "daily_limit": 1},
}

# زیرساخت‌های اقتصادی (درآمد هر ۱۵ دقیقه = ۹۰۰ ثانیه)
BUSINESSES = {
    "b1": {"name": "🏭 کارخانه صنعتی", "cost": 1500, "income_15m": 120},
    "b2": {"name": "⛏ معدن استراتژیک", "cost": 3500, "income_15m": 300},
    "b3": {"name": "🛢 پالایشگاه نفت و گاز", "cost": 7000, "income_15m": 650},
    "b4": {"name": "⚡ نیروگاه هسته‌ای", "cost": 15000, "income_15m": 1500},
}

# امکانات رفاهی مردم (برای جلوگیری از شورش و سقوط دولت)
WELFARE_ITEMS = {
    "wf1": {"name": "🌳 پارک و فضای سبز", "cost": 800, "boost": 12},
    "wf2": {"name": "🏥 بیمارستان و درمانگاه", "cost": 1800, "boost": 22},
    "wf3": {"name": "🎓 دانشگاه و مرکز علمی", "cost": 3000, "boost": 30},
    "wf4": {"name": "🚇 خط مترو و حمل‌ونقل", "cost": 4500, "boost": 40},
    "wf5": {"name": "🏘 شهرک مسکن ملی", "cost": 6000, "boost": 55},
}

INITIAL_POPULATION = 40000000  # ۴۰ میلیون نفر
INITIAL_COINS = 1000
DAILY_REWARD_COINS = 90
STATEMENT_REWARD_COINS = 25
DAILY_COIN_TRANSFER_LIMIT = 5000
QUARTER_HOUR_SEC = 900  # هر ۱۵ دقیقه

# ==============================================================================
# ۴. سیستم دیتابیس ابری متصل به GitHub (بکاپ هر ۵ دقیقه)
# ==============================================================================
db = {
    "users": {},
    "countries": {},
    "war_logs": [],
    "promo_codes": {},
    "alliances": {},
    "next_uid": 1001,
    "next_aid": 1,
    "last_economy_tick": time.time()
}

github_file_sha = None
save_pending = False
LOCAL_BACKUP_PATH = "local_backup_db.json"

LINK_PATTERN = re.compile(
    r"(https?://\S+|www\.\S+|t\.me/\S+|telegram\.me/\S+|@[a-zA-Z0-9_]{5,}\b|\b[a-zA-Z0-9-]+\.(com|ir|net|org|io|me|gg|xyz|co|info)\b)",
    re.IGNORECASE
)

def contains_link(message):
    if not message:
        return False
    txt = (getattr(message, "text", None) or "") + " " + (getattr(message, "caption", None) or "")
    if LINK_PATTERN.search(txt):
        return True
    for ent in (getattr(message, "entities", None) or []):
        if ent.type in ("url", "text_link"):
            return True
    for ent in (getattr(message, "caption_entities", None) or []):
        if ent.type in ("url", "text_link"):
            return True
    return False

def init_default_countries():
    for c in ALL_COUNTRIES:
        if c not in db["countries"]:
            db["countries"][c] = {
                "owner": None,
                "pop": INITIAL_POPULATION,
                "destroyed": False
            }

def load_db_from_github():
    global db, github_file_sha
    if not GITHUB_TOKEN or not GITHUB_REPO:
        print("⚠️ هشدار: توکن گیت‌هاب تنظیم نشده است.")
        if os.path.exists(LOCAL_BACKUP_PATH):
            try:
                with open(LOCAL_BACKUP_PATH, "r", encoding="utf-8") as f:
                    db.update(json.load(f))
            except Exception:
                pass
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
            db.update(loaded)
            init_default_countries()
            print("✅ دیتابیس با موفقیت از GitHub بارگذاری شد.")
        elif resp.status_code == 404:
            init_default_countries()
            push_db_to_github()
        else:
            init_default_countries()
    except Exception as e:
        print(f"❌ استثناء در اتصال به GitHub: {e}")
        init_default_countries()

def push_db_to_github():
    global github_file_sha
    with db_lock:
        json_str = json.dumps(db, ensure_ascii=False, indent=2)

    try:
        with open(LOCAL_BACKUP_PATH, "w", encoding="utf-8") as f:
            f.write(json_str)
    except Exception:
        pass

    if not GITHUB_TOKEN or not GITHUB_REPO:
        return

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    encoded_content = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")
    payload = {
        "message": f"Auto-backup at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}",
        "content": encoded_content
    }
    if github_file_sha:
        payload["sha"] = github_file_sha

    try:
        resp = requests.put(url, headers=headers, json=payload, timeout=15)
        if resp.status_code in (200, 201):
            github_file_sha = resp.json()["content"]["sha"]
            print("☁️ دیتابیس در GitHub همگام‌سازی شد.")
        elif resp.status_code == 409:
            r_get = requests.get(url, headers=headers, timeout=10)
            if r_get.status_code == 200:
                github_file_sha = r_get.json()["sha"]
                payload["sha"] = github_file_sha
                r_put = requests.put(url, headers=headers, json=payload, timeout=15)
                if r_put.status_code in (200, 201):
                    github_file_sha = r_put.json()["content"]["sha"]
        else:
            print(f"❌ خطا در ذخیره در GitHub: {resp.status_code} - {resp.text}")
    except Exception as e:
        print(f"❌ خطا در ارسال به GitHub: {e}")

def trigger_save():
    global save_pending
    save_pending = True

def background_sync_worker():
    """ارسال بکاپ به گیت‌هاب هر ۵ دقیقه (۳۰۰ ثانیه) یک‌بار"""
    global save_pending
    while True:
        time.sleep(300)
        if save_pending:
            save_pending = False
            push_db_to_github()

def quarter_hour_business_worker():
    """واریز خودکار درآمد ربع‌ساعتی، کسر قسط وام و بررسی رفاه/شورش مردم"""
    while True:
        time.sleep(QUARTER_HOUR_SEC)
        try:
            with db_lock:
                changed = False
                rebel_notifications = []
                for uid_key, udata in list(db.get("users", {}).items()):
                    if not isinstance(udata, dict) or not udata.get("country"):
                        continue

                    # ۱. محاسبه و واریز مستقیم درآمد کسب‌وکارها
                    biz_map = udata.setdefault("businesses", {})
                    total_income = 0
                    for b_key, qty in biz_map.items():
                        if b_key in BUSINESSES:
                            total_income += BUSINESSES[b_key]["income_15m"] * int(qty or 0)

                    # ۲. کسر خودکار قسط وام کسب‌وکار
                    loan_rem = int(udata.get("loan_remaining", 0) or 0)
                    if loan_rem > 0 and total_income > 0:
                        payment = min(total_income, loan_rem)
                        udata["loan_remaining"] = loan_rem - payment
                        net_income = total_income - payment
                        if net_income > 0:
                            udata["coins"] = int(udata.get("coins", 0) or 0) + net_income
                        changed = True
                    elif total_income > 0:
                        udata["coins"] = int(udata.get("coins", 0) or 0) + total_income
                        changed = True

                    # ۳. کاهش تدریجی رفاه مردم و شورش در صورت رسیدن به ۰٪
                    welfare = int(udata.get("welfare", 100))
                    welfare = max(0, welfare - 3)
                    udata["welfare"] = welfare
                    changed = True

                    if welfare <= 0:
                        c_name = udata["country"]
                        if c_name in db["countries"]:
                            db["countries"][c_name]["owner"] = None
                            db["countries"][c_name]["pop"] = INITIAL_POPULATION
                            db["countries"][c_name]["destroyed"] = False
                        udata["country"] = None
                        udata["inventory"] = {k: 0 for k in WEAPONS}
                        udata["welfare"] = 100
                        log_entry = (
                            f"🔥 **شورش مردمی و سقوط حکومت!**\n"
                            f"به دلیل نبود امکانات رفاهی، مردم **{c_name}** علیه فرمانده `{udata.get('custom_id', uid_key)}` شورش کردند و او را بیرون انداختند!"
                        )
                        db["war_logs"].insert(0, log_entry)
                        db["war_logs"] = db["war_logs"][:30]
                        rebel_notifications.append((uid_key, c_name))

                if changed:
                    trigger_save()

            for uid_key, c_name in rebel_notifications:
                try:
                    bot.send_message(
                        int(uid_key),
                        f"🔥 **شورش مردمی در {c_name}!**\nرفاه مردم به `0%` رسید؛ مردم شورش کردند و شما را از کشور بیرون انداختند!",
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass
        except Exception as e:
            print(f"❌ خطا در ترد اقتصاد/رفاه: {e}")

def keep_alive_worker():
    """پینگ سبک برای بیدار نگه داشتن سرویس در Render"""
    while True:
        time.sleep(600)
        if RENDER_EXTERNAL_URL:
            try:
                requests.get(f"{RENDER_EXTERNAL_URL}/health", timeout=10)
            except Exception:
                pass

# ==============================================================================
# ۵. توابع کمکی کاربران و منوها
# ==============================================================================
def get_iran_time_str():
    return (datetime.utcnow() + timedelta(hours=3, minutes=30)).strftime("%Y-%m-%d %H:%M")

def get_today_str():
    return (datetime.utcnow() + timedelta(hours=3, minutes=30)).strftime("%Y-%m-%d")

def format_num(n):
    return f"{int(n or 0):,}"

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
                "coins": INITIAL_COINS,
                "inventory": {w_key: 0 for w_key in WEAPONS},
                "businesses": {},
                "loan_remaining": 0,
                "welfare": 100,
                "alliance_id": None,
                "kills": 0,
                "total_damage": 0,
                "last_daily": "",
                "banned": False,
                "ban_until": 0,
                "ban_reason": "",
                "daily_transfers": {
                    "date": get_today_str(),
                    "coins": 0,
                    "weapons": {w_key: 0 for w_key in WEAPONS}
                }
            }
            trigger_save()
            return db["users"][uid], True

        u = db["users"][uid]
        u.setdefault("businesses", {})
        u.setdefault("loan_remaining", 0)
        u.setdefault("welfare", 100)
        u.setdefault("alliance_id", None)
        u.setdefault("inventory", {w_key: 0 for w_key in WEAPONS})
        for w_key in WEAPONS:
            u["inventory"].setdefault(w_key, 0)
        return u, False

def is_user_banned(user_data):
    if not user_data.get("banned"):
        return False
    ban_until = user_data.get("ban_until", 0)
    if ban_until == 0:
        return True
    if time.time() < ban_until:
        return True
    user_data["banned"] = False
    user_data["ban_until"] = 0
    user_data["ban_reason"] = ""
    trigger_save()
    return False

def find_user_by_identifier(identifier):
    target = str(identifier).strip()
    if target in db["users"]:
        return target, db["users"][target]
    up = target.upper()
    if not up.startswith("USR-"):
        up = f"USR-{up}"
    for uid, udata in db["users"].items():
        if str(udata.get("custom_id", "")).upper() == up:
            return uid, udata
    return None, None

def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🌍 کشورگیری"),
        types.KeyboardButton("🗺 کشورهای ثبت‌شده"),
        types.KeyboardButton("⚔️ حمله"),
        types.KeyboardButton("👤 پروفایل کاربر"),
        types.KeyboardButton("🛒 خرید تجهیزات"),
        types.KeyboardButton("🏛 دولت و اقتصاد"),
        types.KeyboardButton("🏦 وام کسب‌وکار"),
        types.KeyboardButton("🏗 امکانات رفاهی"),
        types.KeyboardButton("🤝 اتحادها"),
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

# ==============================================================================
# ۶. دستورات اسلش (/start و پنل مدیریت /admin)
# ==============================================================================
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_states.pop(message.from_user.id, None)
    user_data, is_new = ensure_user(message.from_user)

    if is_user_banned(user_data):
        bot.send_message(message.chat.id, f"⛔ حساب شما مسدود است.\nدلیل: {user_data.get('ban_reason', 'نامشخص')}")
        return

    if is_new:
        try:
            bot.send_message(
                ADMIN_ID,
                f"🆕 **بازیکن جدید!**\nنام: {user_data['name']}\nشناسه: `{user_data['custom_id']}`\nآیدی: `{message.from_user.id}`",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    c_status = user_data["country"] if user_data["country"] else "❌ انتخاب نشده"
    text = (
        f"🎖 سلام فرمانده **{user_data['name']}** به بازی استراتژیک **نبرد جهانی** خوش آمدید!\n\n"
        f"🔑 **شناسه اختصاصی شما:** `{user_data['custom_id']}`\n"
        f"🏴 **کشور فعلی:** {c_status}\n"
        f"💰 **موجودی:** {format_num(user_data['coins'])} کوین\n"
        f"🕒 **ساعت ایران:** `{get_iran_time_str()}`"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=get_main_menu())

@bot.message_handler(commands=['admin'])
def handle_admin_panel(message):
    if not is_admin(message.from_user.id):
        return
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🎟 ساخت کد جایزه", callback_data="adm:newcode"),
        types.InlineKeyboardButton("📣 اطلاعیه کد", callback_data="adm:sendcode"),
        types.InlineKeyboardButton("📨 پیام فرماندهی", callback_data="adm:message"),
        types.InlineKeyboardButton("🎁 دادن موشک/سلاح", callback_data="adm:givem"),
        types.InlineKeyboardButton("⛔ بن کاربر", callback_data="adm:ban"),
        types.InlineKeyboardButton("✅ آن‌بن کاربر", callback_data="adm:unban"),
        types.InlineKeyboardButton("☁️ بکاپ فوری گیت‌هاب", callback_data="adm:backup"),
        types.InlineKeyboardButton("🔄 ریست فصل (حفظ فقط کوین)", callback_data="adm:reset_confirm"),
    )
    bot.send_message(
        message.chat.id,
        "🛠 **پنل مدیریت ادمین**\nیکی از گزینه‌های زیر را انتخاب کنید:",
        parse_mode="Markdown",
        reply_markup=markup
    )

@bot.message_handler(commands=['backup'])
def handle_manual_backup(message):
    if not is_admin(message.from_user.id):
        return
    push_db_to_github()
    bot.reply_to(message, "☁️ بکاپ فوری در GitHub ارسال شد.")

@bot.message_handler(commands=['unban'])
def handle_unban_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "فرمت صحیح:\n`/unban USR-1002`", parse_mode="Markdown")
        return
    with db_lock:
        uid_found, udata = find_user_by_identifier(parts[1])
        if not udata:
            bot.reply_to(message, "❌ کاربر پیدا نشد.")
            return
        udata["banned"] = False
        udata["ban_until"] = 0
        udata["ban_reason"] = ""
        trigger_save()
    bot.reply_to(message, f"✅ مسدودیت کاربر `{udata['custom_id']}` برداشته شد.", parse_mode="Markdown")

@bot.message_handler(commands=['ban'])
def handle_ban_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=3)
    if len(parts) < 3:
        bot.reply_to(message, "فرمت صحیح:\n`/ban USR-1002 perm|30m|2h|1d دلیل`", parse_mode="Markdown")
        return
    target, dur = parts[1], parts[2].lower()
    reason = parts[3] if len(parts) > 3 else "نقض قوانین"
    with db_lock:
        uid_found, udata = find_user_by_identifier(target)
        if not udata:
            bot.reply_to(message, "❌ کاربر پیدا نشد.")
            return
        ban_until = 0
        if dur != "perm":
            if dur.endswith("m") and dur[:-1].isdigit():
                ban_until = time.time() + int(dur[:-1]) * 60
            elif dur.endswith("h") and dur[:-1].isdigit():
                ban_until = time.time() + int(dur[:-1]) * 3600
            elif dur.endswith("d") and dur[:-1].isdigit():
                ban_until = time.time() + int(dur[:-1]) * 86400
            else:
                bot.reply_to(message, "❌ مدت زمان نامعتبر است.")
                return
        udata["banned"] = True
        udata["ban_until"] = ban_until
        udata["ban_reason"] = reason
        trigger_save()
    bot.reply_to(message, f"⛔ کاربر `{udata['custom_id']}` مسدود شد.\nدلیل: {reason}", parse_mode="Markdown")

@bot.message_handler(commands=['newcode'])
def handle_newcode_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) not in (4, 6):
        bot.reply_to(message, "فرمت:\n`/newcode نام_کد کوین سقف [کد_سلاح تعداد]`", parse_mode="Markdown")
        return
    code_name = parts[1].upper()
    try:
        coins = int(parts[2])
        max_uses = int(parts[3])
        weapon_key = parts[4].lower() if len(parts) == 6 else None
        weapon_qty = int(parts[5]) if len(parts) == 6 else 0
    except ValueError:
        bot.reply_to(message, "❌ مقادیر عددی نامعتبر هستند.")
        return
    if weapon_key and weapon_key not in WEAPONS:
        bot.reply_to(message, "❌ کد سلاح نامعتبر است.")
        return
    with db_lock:
        db["promo_codes"][code_name] = {
            "coins": coins,
            "max_uses": max_uses,
            "weapon_key": weapon_key,
            "weapon_qty": weapon_qty,
            "used_by": []
        }
        trigger_save()
    bot.reply_to(message, f"✅ کد `{code_name}` با موفقیت ساخته شد.", parse_mode="Markdown")

@bot.message_handler(commands=['givem'])
def handle_givem_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) != 4:
        bot.reply_to(message, "فرمت:\n`/givem USR-1002 ir5 2`", parse_mode="Markdown")
        return
    target, w_key = parts[1], parts[2].lower()
    if w_key not in WEAPONS or not parts[3].isdigit():
        bot.reply_to(message, "❌ کد سلاح یا تعداد نامعتبر است.")
        return
    qty = int(parts[3])
    with db_lock:
        uid_found, udata = find_user_by_identifier(target)
        if not udata:
            bot.reply_to(message, "❌ کاربر پیدا نشد.")
            return
        udata["inventory"][w_key] = udata["inventory"].get(w_key, 0) + qty
        trigger_save()
    bot.reply_to(message, f"✅ {qty} عدد {WEAPONS[w_key]['name']} به `{udata['custom_id']}` داده شد.", parse_mode="Markdown")

@bot.message_handler(commands=['message', 'msg'])
def handle_admin_message(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.reply_to(message, "فرمت:\n`/message all|USR-1002 متن پیام`", parse_mode="Markdown")
        return
    target, body = parts[1], parts[2]
    if target.lower() == "all":
        sent = 0
        for uid_key in list(db["users"].keys()):
            try:
                bot.send_message(int(uid_key), f"📨 **پیام فرماندهی کل:**\n{body}", parse_mode="Markdown")
                sent += 1
            except Exception:
                pass
        bot.reply_to(message, f"✅ پیام به {sent} بازیکن ارسال شد.")
    else:
        uid_found, udata = find_user_by_identifier(target)
        if not uid_found:
            bot.reply_to(message, "❌ کاربر پیدا نشد.")
            return
        try:
            bot.send_message(int(uid_found), f"📨 **پیام فرماندهی کل:**\n{body}", parse_mode="Markdown")
            bot.reply_to(message, f"✅ پیام به `{udata['custom_id']}` ارسال شد.", parse_mode="Markdown")
        except Exception:
            bot.reply_to(message, "❌ خطا در ارسال پیام به کاربر.")

@bot.message_handler(commands=['sendcode', 'announcecode', 'promomsg'])
def handle_sendcode(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.reply_to(message, "فرمت:\n`/sendcode نام_کد توضیحات`", parse_mode="Markdown")
        return
    code_name, desc = parts[1].upper(), parts[2]
    sent = 0
    for uid_key in list(db["users"].keys()):
        try:
            bot.send_message(
                int(uid_key),
                f"🎟 **کد جایزه جدید منتشر شد!**\n\nکد: `{code_name}`\n📝 {desc}",
                parse_mode="Markdown"
            )
            sent += 1
        except Exception:
            pass
    bot.reply_to(message, f"✅ اطلاعیه کد برای {sent} بازیکن ارسال شد.")

# ==============================================================================
# ۷. صفحه‌بندی کشورها
# ==============================================================================
def build_country_keyboard(page, mode="claim", exclude_country=None):
    filtered = []
    for c_name in ALL_COUNTRIES:
        c_info = db["countries"].get(c_name, {"owner": None, "pop": INITIAL_POPULATION, "destroyed": False})
        if mode == "claim":
            if c_info["owner"] is None and not c_info["destroyed"]:
                filtered.append(c_name)
        elif mode == "attack":
            if not c_info["destroyed"] and c_info["owner"] is not None and c_name != exclude_country:
                filtered.append((c_name, f"👤 {c_name} ({c_info['pop'] // 1000000}M)"))

    per_page = 18
    total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    items = filtered[page * per_page:(page + 1) * per_page]

    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = []
    for item in items:
        if mode == "claim":
            idx = ALL_COUNTRIES.index(item)
            buttons.append(types.InlineKeyboardButton(item, callback_data=f"c_sel:{mode}:{idx}"))
        else:
            c_name, label = item
            idx = ALL_COUNTRIES.index(c_name)
            buttons.append(types.InlineKeyboardButton(label, callback_data=f"c_sel:{mode}:{idx}"))
    markup.add(*buttons)

    nav = []
    if page > 0:
        nav.append(types.InlineKeyboardButton("⬅️ قبلی", callback_data=f"c_page:{mode}:{page - 1}"))
    nav.append(types.InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(types.InlineKeyboardButton("بعدی ➡️", callback_data=f"c_page:{mode}:{page + 1}"))
    markup.add(*nav)
    markup.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
    return markup

# ==============================================================================
# ۸. مدیریت دکمه‌های شیشه‌ای (Inline Callbacks)
# ==============================================================================
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    uid = str(call.from_user.id)
    user_data, _ = ensure_user(call.from_user)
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
        bot.send_message(call.message.chat.id, "🏠 منوی اصلی:", reply_markup=get_main_menu())
        return

    # پنل ادمین
    if data.startswith("adm:") and is_admin(call.from_user.id):
        act = data.split(":")[1]
        if act == "backup":
            push_db_to_github()
            bot.answer_callback_query(call.id, "☁️ بکاپ فوری ارسال شد!", show_alert=True)
        elif act == "reset_confirm":
            mk = types.InlineKeyboardMarkup()
            mk.add(
                types.InlineKeyboardButton("✅ بله، ریست کن (حفظ فقط کوین)", callback_data="adm:reset_exec"),
                types.InlineKeyboardButton("❌ انصراف", callback_data="back_main")
            )
            bot.edit_message_text(
                "⚠️ **آیا از ریست فصل مطمئن هستید؟**\nتمام کشورها، سلاح‌ها، زیرساخت‌ها و اتحادها ریست می‌شوند و **فقط کوین کاربران باقی می‌ماند**.",
                call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=mk
            )
        elif act == "reset_exec":
            with db_lock:
                for c_name in db["countries"]:
                    db["countries"][c_name] = {"owner": None, "pop": INITIAL_POPULATION, "destroyed": False}
                for u in db["users"].values():
                    u["country"] = None
                    u["inventory"] = {k: 0 for k in WEAPONS}
                    u["businesses"] = {}
                    u["loan_remaining"] = 0
                    u["welfare"] = 100
                    u["alliance_id"] = None
                    u["kills"] = 0
                    u["total_damage"] = 0
                db["alliances"] = {}
                db["war_logs"] = []
                trigger_save()
            bot.edit_message_text("✅ فصل با موفقیت ریست شد! فقط موجودی کوین کاربران حفظ گردید.", call.message.chat.id, call.message.message_id)
        else:
            hints = {
                "newcode": "برای ساخت کد دستور زیر را بفرستید:\n`/newcode نام_کد کوین سقف [کد_سلاح تعداد]`",
                "sendcode": "برای اطلاعیه کد:\n`/sendcode نام_کد توضیحات`",
                "message": "برای پیام فرماندهی:\n`/message all|USR-1002 متن پیام`",
                "givem": "برای دادن سلاح:\n`/givem USR-1002 ir5 2`",
                "ban": "برای بن کاربر:\n`/ban USR-1002 perm|30m|2h|1d دلیل`",
                "unban": "برای آن‌بن کاربر:\n`/unban USR-1002`"
            }
            bot.send_message(call.message.chat.id, hints.get(act, ""), parse_mode="Markdown")
            bot.answer_callback_query(call.id)
        return

    if data.startswith("c_page:"):
        _, mode, page_str = data.split(":")
        mk = build_country_keyboard(int(page_str), mode=mode, exclude_country=user_data["country"])
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=mk)
        bot.answer_callback_query(call.id)
        return

    if data.startswith("c_sel:"):
        _, mode, idx_str = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]
        if mode == "claim":
            with db_lock:
                if user_data["country"] is not None:
                    bot.answer_callback_query(call.id, "❌ شما هم‌اکنون کشور دارید!", show_alert=True)
                    return
                c_info = db["countries"][c_name]
                if c_info["owner"] is not None or c_info["destroyed"]:
                    bot.answer_callback_query(call.id, "❌ این کشور در دسترس نیست!", show_alert=True)
                    return
                c_info["owner"] = uid
                user_data["country"] = c_name
                user_data["welfare"] = 100
                trigger_save()
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.send_message(
                call.message.chat.id,
                f"🎉 تبریک! شما حاکم **{c_name}** شدید!\n👥 جمعیت: {format_num(INITIAL_POPULATION)} نفر",
                parse_mode="Markdown", reply_markup=get_main_menu()
            )
            return
        elif mode == "attack":
            c_info = db["countries"][c_name]
            mk = types.InlineKeyboardMarkup(row_width=1)
            has_w = False
            for w_key, w_info in WEAPONS.items():
                cnt = user_data["inventory"].get(w_key, 0)
                if cnt > 0:
                    has_w = True
                    mk.add(types.InlineKeyboardButton(
                        f"{w_info['name']} | موجودی: {cnt} | آسیب: {format_num(w_info['damage'])}",
                        callback_data=f"atk_w:{idx_str}:{w_key}"
                    ))
            if not has_w:
                bot.answer_callback_query(call.id, "❌ انبار سلاح شما خالی است!", show_alert=True)
                return
            mk.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
            bot.edit_message_text(
                f"🎯 هدف: **{c_name}**\n👥 جمعیت: **{format_num(c_info['pop'])}**\nسلاح را انتخاب کنید:",
                call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=mk
            )
            return

    if data.startswith("atk_w:"):
        _, idx_str, w_key = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]
        user_states[call.from_user.id] = {"action": "attack_count", "target_country": c_name, "weapon_key": w_key}
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(
            call.message.chat.id,
            f"⚔️ حمله به **{c_name}** با **{WEAPONS[w_key]['name']}**\nموجودی شما: {user_data['inventory'].get(w_key, 0)}\nتعداد را وارد کنید:",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        return

    if data.startswith("buy_w:"):
        _, w_key = data.split(":")
        w_info = WEAPONS[w_key]
        if user_data["coins"] < w_info["price"]:
            bot.answer_callback_query(call.id, "❌ کوین کافی ندارید!", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "buy_count", "weapon_key": w_key}
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(
            call.message.chat.id,
            f"🛒 خرید **{w_info['name']}**\nقیمت: {format_num(w_info['price'])} کوین\nتعداد را وارد کنید:",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        return

    if data.startswith("buy_b:"):
        _, b_key = data.split(":")
        b_info = BUSINESSES[b_key]
        with db_lock:
            if user_data["coins"] < b_info["cost"]:
                bot.answer_callback_query(call.id, "❌ کوین کافی ندارید!", show_alert=True)
                return
            user_data["coins"] -= b_info["cost"]
            user_data["businesses"][b_key] = user_data["businesses"].get(b_key, 0) + 1
            trigger_save()
        bot.answer_callback_query(call.id, f"✅ {b_info['name']} ساخته شد!", show_alert=True)
        return

    if data.startswith("loan_b:"):
        _, b_key = data.split(":")
        b_info = BUSINESSES[b_key]
        with db_lock:
            if user_data.get("loan_remaining", 0) > 0:
                bot.answer_callback_query(call.id, "❌ شما هم‌اکنون یک وام فعال دارید!", show_alert=True)
                return
            user_data["businesses"][b_key] = user_data["businesses"].get(b_key, 0) + 1
            user_data["loan_remaining"] = int(b_info["cost"] * 1.2)
            trigger_save()
        bot.edit_message_text(
            f"✅ وام کسب‌وکار فعال شد!\n"
            f"زیرساخت **{b_info['name']}** مستقیماً ساخته شد.\n"
            f"💳 بدهی کل (با کارمزد): **{format_num(user_data['loan_remaining'])}** کوین\n"
            f"درآمد ربع‌ساعتی این زیرساخت به‌صورت خودکار صرف پرداخت قسط می‌شود تا وام تمام شود.",
            call.message.chat.id, call.message.message_id, parse_mode="Markdown"
        )
        return

    if data.startswith("buy_wf:"):
        _, wf_key = data.split(":")
        wf_info = WELFARE_ITEMS[wf_key]
        with db_lock:
            if user_data["coins"] < wf_info["cost"]:
                bot.answer_callback_query(call.id, "❌ کوین کافی ندارید!", show_alert=True)
                return
            user_data["coins"] -= wf_info["cost"]
            user_data["welfare"] = min(100, int(user_data.get("welfare", 100)) + wf_info["boost"])
            trigger_save()
        bot.answer_callback_query(call.id, f"✅ {wf_info['name']} ساخته شد! رفاه: {user_data['welfare']}%", show_alert=True)
        return

    if data == "confirm_surrender":
        with db_lock:
            c_name = user_data["country"]
            if not c_name:
                return
            db["countries"][c_name] = {"owner": None, "pop": INITIAL_POPULATION, "destroyed": False}
            user_data["country"] = None
            user_data["inventory"] = {k: 0 for k in WEAPONS}
            trigger_save()
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(call.message.chat.id, f"🏳️ از **{c_name}** خارج شدید.", parse_mode="Markdown", reply_markup=get_main_menu())
        return

    if data == "tr_coins":
        user_states[call.from_user.id] = {"action": "tr_coins_target"}
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(call.message.chat.id, "شناسه اختصاصی مقصد را وارد کنید (`USR-...`):", parse_mode="Markdown", reply_markup=get_back_menu())
        return

    if data == "ally_chat":
        aid = user_data.get("alliance_id")
        if not aid or aid not in db["alliances"]:
            bot.answer_callback_query(call.id, "❌ عضو هیچ اتحادی نیستید!", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "alliance_chat"}
        recent = db["alliances"][aid].get("chat", [])[-10:]
        history = "\n".join(recent) if recent else "هنوز پیامی ثبت نشده است."
        bot.send_message(
            call.message.chat.id,
            f"💬 **چت اتحاد {db['alliances'][aid]['name']}**\n\n{history}\n\nپیام خود را بفرستید (برای خروج روی بازگشت بزنید):",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "ally_create":
        user_states[call.from_user.id] = {"action": "ally_create_name"}
        bot.send_message(call.message.chat.id, "نام اتحاد جدید را وارد کنید:", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

# ==============================================================================
# ۹. مدیریت پیام‌های متنی و دکمه‌های منو
# ==============================================================================
@bot.message_handler(func=lambda message: True)
def handle_text_messages(message):
    tg_id = message.from_user.id
    uid = str(tg_id)
    text = (message.text or "").strip()
    user_data, _ = ensure_user(message.from_user)

    if is_user_banned(user_data):
        return

    # ممنوعیت ارسال لینک برای کاربران عادی
    if not is_admin(tg_id) and contains_link(message):
        bot.reply_to(message, "⛔ ارسال لینک در این ربات ممنوع است!")
        return

    if text == "🔙 بازگشت به منوی اصلی":
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "🏠 به منوی اصلی بازگشتید:", reply_markup=get_main_menu())
        return

    if tg_id in user_states:
        state = user_states[tg_id]
        action = state.get("action")

        if action == "alliance_chat":
            aid = user_data.get("alliance_id")
            if not aid or aid not in db["alliances"]:
                user_states.pop(tg_id, None)
                return
            entry = f"👤 **{user_data['name']}**: {text}"
            with db_lock:
                db["alliances"][aid].setdefault("chat", []).append(entry)
                db["alliances"][aid]["chat"] = db["alliances"][aid]["chat"][-30:]
                members = list(db["alliances"][aid].get("members", []))
                trigger_save()
            for m_uid in members:
                if m_uid != uid:
                    try:
                        bot.send_message(int(m_uid), f"💬 **[چت اتحاد]** {entry}", parse_mode="Markdown")
                    except Exception:
                        pass
            return

        if action == "ally_create_name":
            with db_lock:
                aid = f"A-{db['next_aid']}"
                db["next_aid"] += 1
                db["alliances"][aid] = {"name": text[:30], "leader": uid, "members": [uid], "chat": []}
                user_data["alliance_id"] = aid
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ اتحاد **{text[:30]}** ساخته شد!", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "buy_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            count = int(text)
            w_key = state["weapon_key"]
            cost = count * WEAPONS[w_key]["price"]
            with db_lock:
                if user_data["coins"] < cost:
                    bot.send_message(message.chat.id, "❌ کوین کافی ندارید!", reply_markup=get_main_menu())
                    user_states.pop(tg_id, None)
                    return
                user_data["coins"] -= cost
                user_data["inventory"][w_key] = user_data["inventory"].get(w_key, 0) + count
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ {count} عدد {WEAPONS[w_key]['name']} خریداری شد!", reply_markup=get_main_menu())
            return

        if action == "attack_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            count = int(text)
            w_key = state["weapon_key"]
            target_c = state["target_country"]
            w_info = WEAPONS[w_key]
            with db_lock:
                if count > user_data["inventory"].get(w_key, 0):
                    bot.send_message(message.chat.id, "❌ موجودی سلاح کافی نیست!", reply_markup=get_back_menu())
                    return
                c_info = db["countries"][target_c]
                user_data["inventory"][w_key] -= count
                dmg = min(c_info["pop"], count * w_info["damage"])
                c_info["pop"] -= dmg
                user_data["total_damage"] += dmg
                loot = random.randint(40, 150) + (dmg // 500)
                user_data["coins"] += loot
                if c_info["pop"] <= 0:
                    c_info["pop"] = 0
                    c_info["destroyed"] = True
                    c_info["owner"] = None
                    user_data["kills"] += 1
                report = f"⚔️ **{user_data['country'] or 'مستقل'}** به **{target_c}** حمله کرد! ({count}× {w_info['name']} | تلفات: {format_num(dmg)})"
                db["war_logs"].insert(0, report)
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"🔥 حمله انجام شد!\n💀 تلفات: {format_num(dmg)}\n💰 غنیمت: +{format_num(loot)}", reply_markup=get_main_menu())
            return

        if action == "statement":
            with db_lock:
                user_data["coins"] += STATEMENT_REWARD_COINS
                db["war_logs"].insert(0, f"📢 **بیانیه {user_data['country'] or user_data['custom_id']}:** {text}")
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ بیانیه منتشر شد! (+{STATEMENT_REWARD_COINS} کوین)", reply_markup=get_main_menu())
            return

        if action == "promo":
            code = text.upper()
            with db_lock:
                p = db["promo_codes"].get(code)
                if not p or uid in p["used_by"] or len(p["used_by"]) >= p["max_uses"]:
                    bot.send_message(message.chat.id, "❌ کد نامعتبر یا منقضی است.", reply_markup=get_main_menu())
                    user_states.pop(tg_id, None)
                    return
                p["used_by"].append(uid)
                user_data["coins"] += p.get("coins", 0)
                if p.get("weapon_key"):
                    wk = p["weapon_key"]
                    user_data["inventory"][wk] = user_data["inventory"].get(wk, 0) + p.get("weapon_qty", 0)
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"🎉 کد `{code}` فعال شد!", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "tr_coins_target":
            t_uid, t_data = find_user_by_identifier(text)
            if not t_data or t_uid == uid:
                bot.send_message(message.chat.id, "❌ کاربر نامعتبر است.", reply_markup=get_back_menu())
                return
            user_states[tg_id] = {"action": "tr_coins_amount", "target_uid": t_uid}
            bot.send_message(message.chat.id, f"مبلغ کوین برای ارسال به `{t_data['custom_id']}` را وارد کنید:", parse_mode="Markdown", reply_markup=get_back_menu())
            return

        if action == "tr_coins_amount":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد معتبر وارد کنید:", reply_markup=get_back_menu())
                return
            amt = int(text)
            t_uid = state["target_uid"]
            with db_lock:
                if user_data["coins"] < amt or amt > DAILY_COIN_TRANSFER_LIMIT:
                    bot.send_message(message.chat.id, "❌ موجودی ناکافی یا بیش از سقف روزانه.", reply_markup=get_main_menu())
                    user_states.pop(tg_id, None)
                    return
                user_data["coins"] -= amt
                db["users"][t_uid]["coins"] += amt
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ {format_num(amt)} کوین با موفقیت منتقل شد.", reply_markup=get_main_menu())
            return

    # دکمه‌های منوی اصلی
    if text == "🌍 کشورگیری":
        if user_data["country"]:
            bot.send_message(message.chat.id, f"شما هم‌اکنون حاکم **{user_data['country']}** هستید.", parse_mode="Markdown")
            return
        bot.send_message(message.chat.id, "کشور خود را انتخاب کنید:", reply_markup=build_country_keyboard(0, mode="claim"))
        return

    if text == "🗺 کشورهای ثبت‌شده":
        lines = ["🗺 **لیست کشورهای ثبت‌شده:**\n"]
        for c_name, c_info in db["countries"].items():
            if c_info.get("owner") and not c_info.get("destroyed"):
                o_uid = c_info["owner"]
                o_cid = db["users"].get(o_uid, {}).get("custom_id", o_uid)
                lines.append(f"• {c_name} — `{o_cid}`")
        if len(lines) == 1:
            lines.append("هنوز کشوری ثبت نشده است.")
        bot.send_message(message.chat.id, "\n".join(lines[:60]), parse_mode="Markdown")
        return

    if text == "⚔️ حمله":
        if not user_data["country"]:
            bot.send_message(message.chat.id, "❌ ابتدا کشور بگیرید!")
            return
        bot.send_message(message.chat.id, "🎯 هدف حمله را انتخاب کنید:", reply_markup=build_country_keyboard(0, mode="attack", exclude_country=user_data["country"]))
        return

    if text == "🛒 خرید تجهیزات":
        mk = types.InlineKeyboardMarkup(row_width=1)
        for w_key, w_info in WEAPONS.items():
            mk.add(types.InlineKeyboardButton(
                f"{w_info['name']} | {format_num(w_info['price'])} کوین | آسیب: {format_num(w_info['damage'])}",
                callback_data=f"buy_w:{w_key}"
            ))
        bot.send_message(message.chat.id, "🛒 **فروشگاه تسلیحات:**", parse_mode="Markdown", reply_markup=mk)
        return

    if text == "🏛 دولت و اقتصاد":
        mk = types.InlineKeyboardMarkup(row_width=1)
        for b_key, b_info in BUSINESSES.items():
            mk.add(types.InlineKeyboardButton(
                f"{b_info['name']} | هزینه: {format_num(b_info['cost'])} | درآمد هر ۱۵ دقیقه: {format_num(b_info['income_15m'])}",
                callback_data=f"buy_b:{b_key}"
            ))
        bot.send_message(message.chat.id, "🏛 **ساخت کسب‌وکار و زیرساخت درآمدزا (واریز خودکار هر ۱۵ دقیقه):**", parse_mode="Markdown", reply_markup=mk)
        return

    if text == "🏦 وام کسب‌وکار":
        loan_rem = int(user_data.get("loan_remaining", 0) or 0)
        mk = types.InlineKeyboardMarkup(row_width=1)
        for b_key, b_info in BUSINESSES.items():
            mk.add(types.InlineKeyboardButton(
                f"وام {b_info['name']} (بدهی با کارمزد: {format_num(int(b_info['cost'] * 1.2))})",
                callback_data=f"loan_b:{b_key}"
            ))
        bot.send_message(
            message.chat.id,
            f"🏦 **وام کسب‌وکار**\nبدهی فعلی شما: **{format_num(loan_rem)}** کوین\n(پول نقد پرداخت نمی‌شود؛ زیرساخت ساخته شده و قسط هر ۱۵ دقیقه خودکار کسر می‌شود):",
            parse_mode="Markdown", reply_markup=mk
        )
        return

    if text == "🏗 امکانات رفاهی":
        welfare = int(user_data.get("welfare", 100))
        mk = types.InlineKeyboardMarkup(row_width=1)
        for wf_key, wf_info in WELFARE_ITEMS.items():
            mk.add(types.InlineKeyboardButton(
                f"{wf_info['name']} | {format_num(wf_info['cost'])} کوین | +{wf_info['boost']}% رفاه",
                callback_data=f"buy_wf:{wf_key}"
            ))
        bot.send_message(
            message.chat.id,
            f"🏗 **امکانات رفاهی مردم**\n📊 رضایت و رفاه فعلی مردم: **{welfare}%**\n⚠️ اگر به `0%` برسد مردم شورش کرده و شما را بیرون می‌اندازند!",
            parse_mode="Markdown", reply_markup=mk
        )
        return

    if text == "🤝 اتحادها":
        mk = types.InlineKeyboardMarkup(row_width=1)
        mk.add(
            types.InlineKeyboardButton("➕ ساخت اتحاد جدید", callback_data="ally_create"),
            types.InlineKeyboardButton("💬 ورود به چت اتحاد", callback_data="ally_chat"),
        )
        bot.send_message(message.chat.id, "🤝 **مدیریت اتحادها:**", parse_mode="Markdown", reply_markup=mk)
        return

    if text == "👤 پروفایل کاربر":
        c_name = user_data["country"] or "ندارد"
        pop = db["countries"].get(c_name, {}).get("pop", 0) if user_data["country"] else 0
        bot.send_message(
            message.chat.id,
            f"👤 **پروفایل فرمانده**\n"
            f"🆔 شناسه: `{user_data['custom_id']}`\n"
            f"🏴 کشور: {c_name}\n"
            f"👥 جمعیت: {format_num(pop)}\n"
            f"💰 کوین: {format_num(user_data['coins'])}\n"
            f"😊 رفاه مردم: {user_data.get('welfare', 100)}%\n"
            f"💳 بدهی وام: {format_num(user_data.get('loan_remaining', 0))}\n"
            f"☠️ فتح: {user_data.get('kills', 0)} | 💥 آسیب کل: {format_num(user_data.get('total_damage', 0))}",
            parse_mode="Markdown"
        )
        return

    if text == "📢 صدور بیانیه":
        user_states[tg_id] = {"action": "statement"}
        bot.send_message(message.chat.id, "متن بیانیه خود را ارسال کنید (بدون لینک):", reply_markup=get_back_menu())
        return

    if text == "🎟 کد جایزه":
        user_states[tg_id] = {"action": "promo"}
        bot.send_message(message.chat.id, "کد جایزه را وارد کنید:", reply_markup=get_back_menu())
        return

    if text == "🎁 پاداش روزانه":
        today = get_today_str()
        if user_data.get("last_daily") == today:
            bot.send_message(message.chat.id, "⏳ پاداش امروز را قبلاً دریافت کرده‌اید.")
            return
        with db_lock:
            user_data["last_daily"] = today
            user_data["coins"] += DAILY_REWARD_COINS
            trigger_save()
        bot.send_message(message.chat.id, f"🎁 {DAILY_REWARD_COINS} کوین پاداش روزانه دریافت کردید!")
        return

    if text == "📰 گزارش جنگ‌ها":
        logs = db.get("war_logs", [])[:15]
        bot.send_message(message.chat.id, "\n\n".join(logs) if logs else "هنوز گزارشی ثبت نشده است.", parse_mode="Markdown")
        return

    if text == "💸 انتقال سکه و سلاح":
        mk = types.InlineKeyboardMarkup()
        mk.add(types.InlineKeyboardButton("💰 انتقال کوین", callback_data="tr_coins"))
        bot.send_message(message.chat.id, "نوع انتقال را انتخاب کنید:", reply_markup=mk)
        return

    if text == "🏳️ خروج از کشور / تسلیم":
        if not user_data["country"]:
            bot.send_message(message.chat.id, "شما کشوری ندارید.")
            return
        mk = types.InlineKeyboardMarkup()
        mk.add(
            types.InlineKeyboardButton("✅ بله، تسلیم می‌شوم", callback_data="confirm_surrender"),
            types.InlineKeyboardButton("❌ انصراف", callback_data="back_main")
        )
        bot.send_message(message.chat.id, f"آیا از ترک کشور **{user_data['country']}** مطمئن هستید؟", parse_mode="Markdown", reply_markup=mk)
        return

    if text == "🏆 رتبه‌بندی":
        try:
            with db_lock:
                # کپی ایمن از لیست کاربران برای جلوگیری از تغییر همزمان و خطای KeyError
                users_list = []
                for uid_key, udata in db.get("users", {}).items():
                    if not isinstance(udata, dict):
                        continue
                    users_list.append({
                        "custom_id": str(udata.get("custom_id", uid_key)),
                        "name": str(udata.get("name", "فرمانده")),
                        "country": udata.get("country") or "بدون کشور",
                        "kills": int(udata.get("kills", 0) or 0),
                        "total_damage": int(udata.get("total_damage", 0) or 0),
                        "coins": int(udata.get("coins", 0) or 0),
                    })

            if not users_list:
                bot.send_message(message.chat.id, "🏆 هنوز هیچ بازیکنی در رتبه‌بندی ثبت نشده است.", reply_markup=get_main_menu())
                return

            # مرتب‌سازی دقیق: ۱. بیشترین کشور فتح‌شده ۲. بیشترین آسیب ۳. بیشترین کوین
            users_list.sort(key=lambda u: (u["kills"], u["total_damage"], u["coins"]), reverse=True)
            top_10 = users_list[:10]

            medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
            lines = ["🏆 **برترین فرماندهان جهان (Top 10)**", "➖➖➖➖➖➖➖➖➖➖"]

            for i, u in enumerate(top_10):
                safe_name = u["name"].replace("_", " ").replace("*", "").replace("`", "").replace("[", "").replace("]", "")
                safe_country = str(u["country"]).replace("_", " ").replace("*", "").replace("`", "")
                medal = medals[i] if i < len(medals) else f"{i + 1}."
                lines.append(
                    f"{medal} {safe_name} (`{u['custom_id']}`)\n"
                    f"   🏴 کشور: {safe_country}\n"
                    f"   ☠️ فتح: {u['kills']} | 💥 آسیب: {format_num(u['total_damage'])} | 💰 کوین: {format_num(u['coins'])}"
                )

            bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown", reply_markup=get_main_menu())
        except Exception as e:
            print(f"❌ خطا در بخش رتبه‌بندی: {e}")
            bot.send_message(message.chat.id, "⚠️ خطایی در دریافت رتبه‌بندی رخ داد؛ لطفاً دوباره تلاش کنید.", reply_markup=get_main_menu())
        return

# ==============================================================================
# ۱۰. وب‌سرور Flask (Webhook + Health Check) و اجرای ربات
# ==============================================================================
@app.route("/")
def health_check():
    return "World War Bot is alive!", 200

@app.route("/health")
def deep_health_check():
    return {"status": "ok", "users": len(db.get("users", {}))}, 200

@app.route(f"/{BOT_TOKEN}", methods=["POST"])
def webhook_receive():
    json_str = request.get_data().decode("UTF-8")
    update = telebot.types.Update.de_json(json_str)
    bot.process_new_updates([update])
    return "!", 200

def run_polling():
    while True:
        try:
            bot.remove_webhook()
            bot.infinity_polling(timeout=20, long_polling_timeout=20, skip_pending=True)
        except Exception as e:
            print(f"⚠️ خطا در polling: {e}")
            time.sleep(5)

if __name__ == "__main__":
    load_db_from_github()
    threading.Thread(target=background_sync_worker, daemon=True).start()
    threading.Thread(target=quarter_hour_business_worker, daemon=True).start()
    threading.Thread(target=keep_alive_worker, daemon=True).start()

    port = int(os.environ.get("PORT", 10000))
    if RENDER_EXTERNAL_URL:
        try:
            bot.remove_webhook()
            bot.set_webhook(url=f"{RENDER_EXTERNAL_URL}/{BOT_TOKEN}")
            print(f"✅ Webhook فعال شد: {RENDER_EXTERNAL_URL}")
        except Exception as e:
            print(f"❌ خطا در تنظیم Webhook، سوییچ به Polling: {e}")
            threading.Thread(target=run_polling, daemon=True).start()
    else:
        threading.Thread(target=run_polling, daemon=True).start()

    app.run(host="0.0.0.0", port=port)
