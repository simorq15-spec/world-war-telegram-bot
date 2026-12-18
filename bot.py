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
_raw_admin_id = os.environ.get("ADMIN_ID", "123456789")
_parsed_primary_admins = [int(x.strip()) for x in str(_raw_admin_id).split(",") if x.strip().isdigit()]
ADMIN_ID = _parsed_primary_admins[0] if _parsed_primary_admins else 123456789

# پشتیبانی از چند ادمین (هم از ADMIN_ID با کاما و هم از ADMIN_IDS)
_raw_admins = os.environ.get("ADMIN_IDS", str(_raw_admin_id))
ADMIN_IDS = {int(x.strip()) for x in _raw_admins.split(",") if x.strip().isdigit()}
ADMIN_IDS.update(_parsed_primary_admins)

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
# ۳. مشخصات زرادخانه، موشک‌های ایرانی، پدافند، کارخانه و اقتصاد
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
    # موشک‌های ایرانی (قیمت در محدوده ~۳ کا و آسیب کمتر نسبت به قبل)
    "ir1": {"name": "🇮🇷🚀 فاتح-۱۱۰ / ذوالفقار", "price": 2600, "damage": 9500, "daily_limit": 8},
    "ir2": {"name": "🇮🇷🚀 قدر و عماد", "price": 2900, "damage": 11500, "daily_limit": 5},
    "ir3": {"name": "🇮🇷🚀 حاج‌قاسم", "price": 3200, "damage": 13500, "daily_limit": 3},
    "ir4": {"name": "🇮🇷🚀 سجیل دو‌مرحله‌ای", "price": 3600, "damage": 15500, "daily_limit": 2},
    "ir5": {"name": "🇮🇷⚡ هایپرسونیک فتاح", "price": 4200, "damage": 18000, "daily_limit": 2},
    "ir6": {"name": "🇮🇷🚀 خرمشهر-۴ (خیبر)", "price": 4800, "damage": 20500, "daily_limit": 1},
}

# سیستم پدافند ۳ سطحی (گران‌قیمت) — موشک‌های ایرانی از پدافند عبور می‌کنند
DEFENSE_SYSTEMS = {
    "light": {"name": "🛡 پدافند ضعیف (علیه سلاح‌های سبک w1-w4)", "cost": 25000, "blocks": {"w1", "w2", "w3", "w4"}, "reduce": 0.65},
    "heavy": {"name": "🛡 پدافند قوی و اتمی (علیه سلاح‌های سنگین w5-w10)", "cost": 65000, "blocks": {"w5", "w6", "w7", "w8", "w9", "w10"}, "reduce": 0.70},
    "anti_spy": {"name": "🕵️‍♂️ سپر ضدجاسوسی", "cost": 35000, "per_level": 20},
}

# کارخانه‌های تولید موشک اختصاصی (با زمان‌بندی تولید)
MISSILE_FACTORIES = {
    "weak": {"name": "🏭 کارخانه موشک ضعیف", "cost": 40000, "weapons": ["w1", "w2", "w3"], "minutes_per_unit": 6},
    "medium": {"name": "🏭 کارخانه موشک متوسط", "cost": 90000, "weapons": ["w4", "w5", "w6"], "minutes_per_unit": 10},
    "strong": {"name": "🏭 کارخانه موشک قوی", "cost": 180000, "weapons": ["w7", "w8", "w9", "w10"], "minutes_per_unit": 15},
}

SPY_BASE_COST = 100000  # هزینه پایه جاسوسی ۱۰۰ هزار کوین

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
    "shop_packages": {},
    "pending_orders": {},
    "payment_card": "تنظیم نشده",
    "next_pkg_id": 1,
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
    """واریز خودکار درآمد ربع‌ساعتی و کسر قسط وام (سیستم شورش حذف شد)"""
    while True:
        time.sleep(QUARTER_HOUR_SEC)
        try:
            with db_lock:
                changed = False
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

                if changed:
                    trigger_save()
        except Exception as e:
            print(f"❌ خطا در ترد اقتصاد: {e}")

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
                "defenses": {"light": 0, "heavy": 0, "anti_spy": 0},
                "factories": {"weak": False, "medium": False, "strong": False},
                "production_jobs": [],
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
        u.setdefault("defenses", {"light": 0, "heavy": 0, "anti_spy": 0})
        u.setdefault("factories", {"weak": False, "medium": False, "strong": False})
        u.setdefault("production_jobs", [])
        u.setdefault("is_plus", False)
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

def get_weapons_code_list():
    lines = ["📋 **لیست کامل کدهای سلاح و موشک:**"]
    for w_key, w_info in WEAPONS.items():
        lines.append(f"`{w_key}` — {w_info['name']}")
    return "\n".join(lines)

def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🌍 کشورگیری"),
        types.KeyboardButton("🗺 کشورهای ثبت‌شده"),
        types.KeyboardButton("⚔️ حمله"),
        types.KeyboardButton("👤 پروفایل کاربر"),
        types.KeyboardButton("🛒 خرید تجهیزات"),
        types.KeyboardButton("💎 فروشگاه ویژه (پولی)"),
        types.KeyboardButton("🏛 دولت و اقتصاد"),
        types.KeyboardButton("🏦 وام کسب‌وکار"),
        types.KeyboardButton("🏗 امکانات رفاهی"),
        types.KeyboardButton("🕵️ جاسوسی و ضدجاسوسی"),
        types.KeyboardButton("🛡 پدافند و دفاعی"),
        types.KeyboardButton("🏭 کارخانه موشک"),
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
        types.InlineKeyboardButton("💳 ساخت پکیج فروشگاهی", callback_data="adm:addpkg"),
        types.InlineKeyboardButton("🗑 حذف پکیج فروشگاهی", callback_data="adm:delpkg"),
        types.InlineKeyboardButton("📋 لیست کد سلاح‌ها", callback_data="adm:wcodes"),
        types.InlineKeyboardButton("📨 پیام فرماندهی", callback_data="adm:message"),
        types.InlineKeyboardButton("🎁 دادن موشک/سلاح", callback_data="adm:givem"),
        types.InlineKeyboardButton("🗑 حذف سلاح کاربر", callback_data="adm:delm"),
        types.InlineKeyboardButton("💰 دادن سکه", callback_data="adm:givec"),
        types.InlineKeyboardButton("➖ حذف/کسر سکه", callback_data="adm:delc"),
        types.InlineKeyboardButton("🌍 ساخت کشور (تکی/دسته‌ای)", callback_data="adm:addcountry"),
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

@bot.message_handler(commands=['givec'])
def handle_givec_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) != 3 or not parts[2].isdigit():
        bot.reply_to(message, "فرمت:\n`/givec USR-1002 5000`", parse_mode="Markdown")
        return
    target, amount = parts[1], int(parts[2])
    with db_lock:
        uid_found, udata = find_user_by_identifier(target)
        if not udata:
            bot.reply_to(message, "❌ کاربر پیدا نشد.")
            return
        udata["coins"] = int(udata.get("coins", 0)) + amount
        trigger_save()
    bot.reply_to(message, f"✅ {format_num(amount)} کوین به `{udata['custom_id']}` داده شد.", parse_mode="Markdown")

@bot.message_handler(commands=['addcountry'])
def handle_addcountry_cmd(message):
    if not is_admin(message.from_user.id):
        return
    raw = message.text.replace("/addcountry", "", 1).strip()
    if not raw:
        bot.reply_to(message, "فرمت تکی یا دسته‌ای (با ویرگول انگلیسی جدا کنید):\n`/addcountry 🏴 سرزمین الف, 🏴 سرزمین ب`", parse_mode="Markdown")
        return
    names = [n.strip() for n in raw.split(",") if n.strip()]
    added = 0
    with db_lock:
        for name in names:
            if name not in ALL_COUNTRIES:
                ALL_COUNTRIES.append(name)
            if name not in db["countries"]:
                db["countries"][name] = {"owner": None, "pop": INITIAL_POPULATION, "destroyed": False}
                added += 1
        trigger_save()
    bot.reply_to(message, f"✅ تعداد **{added}** کشور جدید با موفقیت اضافه شد.", parse_mode="Markdown")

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
                    # تجهیزات، پدافند و کارخانه‌های خریداران پولی (➕) در ریست فصل حفظ می‌شوند
                    if not u.get("is_plus"):
                        u["inventory"] = {k: 0 for k in WEAPONS}
                        u["defenses"] = {"light": 0, "heavy": 0, "anti_spy": 0}
                        u["factories"] = {"weak": False, "medium": False, "strong": False}
                        u["production_jobs"] = []
                    u["businesses"] = {}
                    u["loan_remaining"] = 0
                    u["welfare"] = 100
                    u["alliance_id"] = None
                trigger_save()
            bot.edit_message_text(
                "✅ ریست فصل با موفقیت انجام شد! (کوین همه + تجهیزات دائمی کاربران ➕ حفظ شد)",
                call.message.chat.id, call.message.message_id
            )
            bot.answer_callback_query(call.id, "✅ فصل ریست شد!", show_alert=True)
        elif act == "addpkg":
            user_states[call.from_user.id] = {"action": "adm_pkg_name", "pkg": {}}
            bot.send_message(
                call.message.chat.id,
                "💳 **مرحله ۱ از ۶: ساخت پکیج فروشگاهی**\nنام پکیج را وارد کنید (مثلاً: `پکیج طلایی`):",
                parse_mode="Markdown", reply_markup=get_back_menu()
            )
            bot.answer_callback_query(call.id)
        elif act == "delpkg":
            pkgs = db.get("shop_packages", {})
            if not pkgs:
                bot.answer_callback_query(call.id, "❌ هیچ پکیجی برای حذف وجود ندارد.", show_alert=True)
                return
            mk = types.InlineKeyboardMarkup(row_width=1)
            lines = ["🗑 **مدیریت و حذف پکیج‌های فروشگاهی:**\nبرای حذف هر پکیج روی دکمه آن بزنید:\n"]
            for pid, p in pkgs.items():
                p_name = p.get("name", "بدون نام")
                p_price = format_num(p.get("price_toman", 0))
                lines.append(f"• کد `{pid}` — **{p_name}** ({p_price} تومان)")
                mk.add(types.InlineKeyboardButton(
                    f"🗑 حذف: {p_name} (کد: {pid})",
                    callback_data=f"adm_del_pkg:{pid}"
                ))
            mk.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
            bot.send_message(
                call.message.chat.id,
                "\n".join(lines),
                parse_mode="Markdown",
                reply_markup=mk
            )
            bot.answer_callback_query(call.id)
        elif act == "wcodes":
            bot.send_message(
                call.message.chat.id,
                get_weapons_code_list(),
                parse_mode="Markdown"
            )
            bot.answer_callback_query(call.id)
        else:
            prompts = {
                "newcode": (
                    "🎟 **ساخت کد جایزه جدید**\n"
                    "اطلاعات را در یک خط و بدون اسلش بفرستید:\n"
                    "`نام_کد کوین سقف [کد_سلاح تعداد]`\n"
                    "مثال: `NORUZ 500 50 ir5 2`\n\n" + get_weapons_code_list()
                ),
                "sendcode": (
                    "📣 **ارسال اطلاعیه کد جایزه**\n"
                    "در یک خط بفرستید:\n"
                    "`نام_کد توضیحات_کد`\n"
                    "مثال: `NORUZ هدیه ویژه نوروز برای ۵۰ نفر اول`"
                ),
                "message": (
                    "📨 **ارسال پیام فرماندهی**\n"
                    "در یک خط بفرستید:\n"
                    "`all|USR-1002 متن پیام`\n"
                    "مثال: `all خوش آمدید فرماندهان!`"
                ),
                "givem": (
                    "🎁 **دادن موشک یا سلاح به کاربر**\n"
                    "در یک خط بفرستید:\n"
                    "`USR-1002 کد_سلاح تعداد`\n"
                    "مثال: `USR-1002 ir5 2`\n\n" + get_weapons_code_list()
                ),
                "delm": (
                    "🗑 **حذف سلاح از کاربر**\n"
                    "لطفاً **شناسه اختصاصی** یا آیدی عددی کاربر را بفرستید تا لیست سلاح‌هایش نمایش داده شود:\n"
                    "مثال: `USR-1002`"
                ),
                "givec": (
                    "💰 **دادن سکه (کوین) به کاربر**\n"
                    "در یک خط بفرستید:\n"
                    "`USR-1002 مقدار_سکه`\n"
                    "مثال: `USR-1002 5000`"
                ),
                "delc": (
                    "➖ **حذف / کسر سکه از کاربر**\n"
                    "در یک خط بفرستید:\n"
                    "`USR-1002 مقدار_سکه`\n"
                    "مثال: `USR-1002 5000`"
                ),
                "addcountry": (
                    "🌍 **ساخت کشور (تکی یا دسته‌ای)**\n"
                    "نام کشورها را با کاما انگلیسی جدا کرده و بدون اسلش بفرستید:\n"
                    "مثال: `🏴 سرزمین پارس, 🏴 امپراتوری شرق`"
                ),
                "ban": (
                    "⛔ **مسدود کردن کاربر**\n"
                    "در یک خط بفرستید:\n"
                    "`USR-1002 perm|30m|2h|1d دلیل`\n"
                    "مثال: `USR-1002 2h ارسال اسپم`"
                ),
                "unban": (
                    "✅ **رفع مسدودیت کاربر**\n"
                    "شناسه یا آیدی کاربر را بفرستید:\n"
                    "مثال: `USR-1002`"
                )
            }
            user_states[call.from_user.id] = {"action": f"adm_{act}"}
            bot.send_message(call.message.chat.id, prompts.get(act, ""), parse_mode="Markdown", reply_markup=get_back_menu())
            bot.answer_callback_query(call.id)
        return

    if data.startswith("adm_del_pkg:") and is_admin(call.from_user.id):
        pkg_id = data.split(":")[1]
        with db_lock:
            pkgs = db.get("shop_packages", {})
            if pkg_id not in pkgs:
                bot.answer_callback_query(call.id, "❌ این پکیج قبلاً حذف شده است.", show_alert=True)
                return
            removed_name = pkgs[pkg_id].get("name", pkg_id)
            del pkgs[pkg_id]
            trigger_save()
        bot.answer_callback_query(call.id, f"✅ پکیج «{removed_name}» (کد {pkg_id}) حذف شد!", show_alert=True)
        # به‌روزرسانی لیست پس از حذف
        pkgs = db.get("shop_packages", {})
        if not pkgs:
            try:
                bot.edit_message_text("✅ تمام پکیج‌ها حذف شدند. در حال حاضر هیچ پکیجی در فروشگاه نیست.", call.message.chat.id, call.message.message_id)
            except Exception:
                pass
        else:
            mk = types.InlineKeyboardMarkup(row_width=1)
            lines = ["🗑 **مدیریت و حذف پکیج‌های فروشگاهی:**\nبرای حذف هر پکیج روی دکمه آن بزنید:\n"]
            for pid, p in pkgs.items():
                p_name = p.get("name", "بدون نام")
                p_price = format_num(p.get("price_toman", 0))
                lines.append(f"• کد `{pid}` — **{p_name}** ({p_price} تومان)")
                mk.add(types.InlineKeyboardButton(
                    f"🗑 حذف: {p_name} (کد: {pid})",
                    callback_data=f"adm_del_pkg:{pid}"
                ))
            mk.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
            try:
                bot.edit_message_text("\n".join(lines), call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=mk)
            except Exception:
                pass
        return

    # حذف یک سلاح مشخص از انبار کاربر توسط ادمین
    if data.startswith("adm_rmw:") and is_admin(call.from_user.id):
        _, target_uid, w_key = data.split(":")
        with db_lock:
            target_user = db.get("users", {}).get(target_uid)
            if not target_user or w_key not in WEAPONS:
                bot.answer_callback_query(call.id, "❌ کاربر یا سلاح پیدا نشد.", show_alert=True)
                return
            removed_cnt = int(target_user.get("inventory", {}).get(w_key, 0) or 0)
            target_user["inventory"][w_key] = 0
            trigger_save()
        bot.answer_callback_query(call.id, f"✅ تمام ({removed_cnt} عدد) {WEAPONS[w_key]['name']} از {target_user['custom_id']} حذف شد!", show_alert=True)
        # به‌روزرسانی لیست سلاح‌های باقی‌مانده کاربر
        inv = target_user.get("inventory", {})
        mk = types.InlineKeyboardMarkup(row_width=1)
        has_any = False
        for wk, cnt in inv.items():
            if int(cnt or 0) > 0 and wk in WEAPONS:
                has_any = True
                mk.add(types.InlineKeyboardButton(
                    f"🗑 حذف {WEAPONS[wk]['name']} (موجودی: {cnt})",
                    callback_data=f"adm_rmw:{target_uid}:{wk}"
                ))
        if has_any:
            mk.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
            try:
                bot.edit_message_text(
                    f"🗑 **سلاح‌های باقی‌مانده کاربر {target_user.get('name', 'فرمانده')} (`{target_user['custom_id']}`):**\nبرای حذف کامل هر سلاح روی آن بزنید:",
                    call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=mk
                )
            except Exception:
                pass
        else:
            try:
                bot.edit_message_text(
                    f"✅ تمام سلاح‌های کاربر **{target_user.get('name', 'فرمانده')}** (`{target_user['custom_id']}`) حذف شد و انبارش خالی است.",
                    call.message.chat.id, call.message.message_id, parse_mode="Markdown"
                )
            except Exception:
                pass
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
        # به‌روزرسانی لحظه‌ای لیست ساختمان‌ها
        biz_map = user_data.get("businesses", {})
        owned_lines = []
        total_inc = 0
        for bk, bi in BUSINESSES.items():
            qty = int(biz_map.get(bk, 0) or 0)
            if qty > 0:
                inc = bi["income_15m"] * qty
                total_inc += inc
                owned_lines.append(f"• {bi['name']}: **{qty}** عدد (درآمد: {format_num(inc)} کوین / ۱۵ دقیقه)")
        owned_txt = "\n".join(owned_lines) if owned_lines else "هنوز هیچ زیرساختی نساخته‌اید."
        mk = types.InlineKeyboardMarkup(row_width=1)
        for bk, bi in BUSINESSES.items():
            qty = int(biz_map.get(bk, 0) or 0)
            mk.add(types.InlineKeyboardButton(
                f"{bi['name']} ({qty}) | هزینه: {format_num(bi['cost'])} | +{format_num(bi['income_15m'])}/۱۵دقیقه",
                callback_data=f"buy_b:{bk}"
            ))
        try:
            bot.edit_message_text(
                f"🏗 **امکانات رفاهی مردم**\nرضایت و رفاه فعلی مردم: **{user_data.get('welfare', 100)}%**",
                call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=mk
            )
        except Exception:
            pass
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
        mk = types.InlineKeyboardMarkup(row_width=1)
        for wfk, wfi in WELFARE_ITEMS.items():
            mk.add(types.InlineKeyboardButton(f"{wfi['name']} | هزینه: {format_num(wfi['cost'])} | +{wfi['boost']}% رفاه", callback_data=f"buy_wf:{wfk}"))
        try:
            bot.edit_message_text(
                f"🏗 **امکانات رفاهی مردم**\nرضایت و رفاه فعلی مردم: **{user_data.get('welfare', 100)}%**\n⚠️ اگر به `0%` برسد مردم شورش می‌کنند و شما را بیرون می‌اندازند!",
                call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=mk
            )
        except Exception:
            pass
        bot.answer_callback_query(call.id, f"✅ {wf_info['name']} ساخته شد! رفاه: {user_data['welfare']}%", show_alert=True)
        return

    # خرید پدافند و ضدجاسوسی
    if data.startswith("buy_def:"):
        d_key = data.split(":")[1]
        d_info = DEFENSE_SYSTEMS[d_key]
        with db_lock:
            if user_data["coins"] < d_info["cost"]:
                bot.answer_callback_query(call.id, "❌ کوین کافی ندارید!", show_alert=True)
                return
            user_data["coins"] -= d_info["cost"]
            user_data.setdefault("defenses", {"light": 0, "heavy": 0, "anti_spy": 0})
            user_data["defenses"][d_key] = user_data["defenses"].get(d_key, 0) + 1
            trigger_save()
        bot.answer_callback_query(call.id, f"✅ {d_info['name']} ارتقا یافت!", show_alert=True)
        return

    # خرید کارخانه موشک
    if data.startswith("buy_fac:"):
        f_key = data.split(":")[1]
        f_info = MISSILE_FACTORIES[f_key]
        with db_lock:
            if user_data["factories"].get(f_key):
                bot.answer_callback_query(call.id, "✅ شما قبلاً این کارخانه را خریده‌اید!", show_alert=True)
                return
            if user_data["coins"] < f_info["cost"]:
                bot.answer_callback_query(call.id, "❌ کوین کافی ندارید!", show_alert=True)
                return
            user_data["coins"] -= f_info["cost"]
            user_data["factories"][f_key] = True
            trigger_save()
        bot.answer_callback_query(call.id, f"✅ {f_info['name']} خریداری شد!", show_alert=True)
        return

    # نمایش جزئیات پکیج و شماره کارت قابل کپی
    if data.startswith("buy_pkg:"):
        pkg_id = data.split(":")[1]
        pkg = db.get("shop_packages", {}).get(pkg_id)
        if not pkg:
            bot.answer_callback_query(call.id, "❌ این پکیج دیگر موجود نیست.", show_alert=True)
            return
        w_text = f"{pkg['weapon_qty']}× {WEAPONS[pkg['weapon_key']]['name']}" if pkg.get("weapon_key") and pkg.get("weapon_qty", 0) > 0 else "ندارد"
        card = pkg.get("card") or db.get("payment_card", "تنظیم نشده")
        mk = types.InlineKeyboardMarkup()
        mk.add(types.InlineKeyboardButton("📤 ارسال رسید پرداخت", callback_data=f"send_receipt:{pkg_id}"))
        mk.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
        bot.send_message(
            call.message.chat.id,
            f"💎 **پکیج: {pkg['name']}**\n\n"
            f"💰 سکه (کوین): **{format_num(pkg['coins'])}**\n"
            f"🚀 موشک/سلاح: **{w_text}**\n"
            f"💵 مبلغ قابل پرداخت: **{format_num(pkg['price_toman'])} تومان**\n"
            f"📝 توضیحات: {pkg.get('desc', '-')}\n\n"
            f"💳 **شماره کارت (برای کپی کلیک کنید):**\n`{card}`\n\n"
            f"پس از واریز، روی دکمه زیر بزنید و **عکس یا متن رسید** را ارسال کنید.",
            parse_mode="Markdown", reply_markup=mk
        )
        bot.answer_callback_query(call.id)
        return

    if data.startswith("send_receipt:"):
        pkg_id = data.split(":")[1]
        user_states[call.from_user.id] = {"action": "upload_receipt", "pkg_id": pkg_id}
        bot.send_message(
            call.message.chat.id,
            "📤 لطفاً **عکس رسید پرداخت** یا **کد پیگیری/توضیح واریز** را ارسال کنید:",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    # تایید یا رد رسید توسط ادمین
    if (data.startswith("pay_ok:") or data.startswith("pay_no:")) and is_admin(call.from_user.id):
        parts = data.split(":")
        action_pay = parts[0]
        order_id = parts[1] if len(parts) == 2 else None

        # پشتیبانی از فرمت جدید (با order_id یکتا برای جلوگیری از تایید دوباره)
        if order_id:
            with db_lock:
                order = db.setdefault("pending_orders", {}).get(order_id)
                if not order:
                    bot.answer_callback_query(call.id, "❌ این سفارش یافت نشد.", show_alert=True)
                    return
                if order.get("status") != "pending":
                    prev_by = order.get("handled_by", "ادمین دیگر")
                    prev_st = "تایید" if order.get("status") == "approved" else "رد"
                    bot.answer_callback_query(call.id, f"⚠️ این رسید قبلاً توسط {prev_by} {prev_st} شده است!", show_alert=True)
                    try:
                        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
                    except Exception:
                        pass
                    return
                target_uid = order["user_id"]
                pkg_id = order["pkg_id"]
                pkg = db.get("shop_packages", {}).get(pkg_id)
                target_user = db.get("users", {}).get(target_uid)
                if not pkg or not target_user:
                    bot.answer_callback_query(call.id, "❌ پکیج یا کاربر پیدا نشد.", show_alert=True)
                    return
                order["status"] = "approved" if action_pay == "pay_ok" else "rejected"
                order["handled_by"] = call.from_user.first_name or str(call.from_user.id)
                if action_pay == "pay_ok":
                    target_user["coins"] = int(target_user.get("coins", 0)) + int(pkg.get("coins", 0))
                    if pkg.get("weapon_key") and pkg.get("weapon_qty", 0) > 0:
                        wk = pkg["weapon_key"]
                        target_user["inventory"][wk] = target_user["inventory"].get(wk, 0) + int(pkg["weapon_qty"])
                    target_user["is_plus"] = True
                trigger_save()
        else:
            # سازگاری با دکمه‌های قدیمی
            target_uid, pkg_id = parts[1], parts[2]
            pkg = db.get("shop_packages", {}).get(pkg_id)
            target_user = db.get("users", {}).get(target_uid)
            if not pkg or not target_user:
                bot.answer_callback_query(call.id, "❌ پکیج یا کاربر پیدا نشد.", show_alert=True)
                return
            if action_pay == "pay_ok":
                with db_lock:
                    target_user["coins"] = int(target_user.get("coins", 0)) + int(pkg.get("coins", 0))
                    if pkg.get("weapon_key") and pkg.get("weapon_qty", 0) > 0:
                        wk = pkg["weapon_key"]
                        target_user["inventory"][wk] = target_user["inventory"].get(wk, 0) + int(pkg["weapon_qty"])
                    target_user["is_plus"] = True
                    trigger_save()

        if action_pay == "pay_ok":
            try:
                bot.send_message(
                    int(target_uid),
                    f"✅ **خرید شما تایید شد!**\n"
                    f"پکیج **{pkg['name']}** به حساب شما اضافه شد و نشان **➕ پلاس** کنار نام شما فعال گردید!",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
            bot.answer_callback_query(call.id, "✅ تایید و واریز شد!", show_alert=True)
            try:
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
            except Exception:
                pass
        else:
            try:
                bot.send_message(int(target_uid), f"❌ رسید پرداخت شما برای پکیج **{pkg['name']}** توسط ادمین رد شد.", parse_mode="Markdown")
            except Exception:
                pass
            bot.answer_callback_query(call.id, "❌ رسید رد شد.", show_alert=True)
            try:
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
            except Exception:
                pass
        return
        if action_pay == "pay_ok":
            with db_lock:
                target_user["coins"] = int(target_user.get("coins", 0)) + int(pkg.get("coins", 0))
                if pkg.get("weapon_key") and pkg.get("weapon_qty", 0) > 0:
                    wk = pkg["weapon_key"]
                    target_user["inventory"][wk] = target_user["inventory"].get(wk, 0) + int(pkg["weapon_qty"])
                target_user["is_plus"] = True
                trigger_save()
            try:
                bot.send_message(
                    int(target_uid),
                    f"✅ **خرید شما تایید شد!**\n"
                    f"پکیج **{pkg['name']}** به حساب شما اضافه شد و نشان **➕ پلاس** کنار نام شما فعال گردید!",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
            bot.answer_callback_query(call.id, "✅ تایید و واریز شد!", show_alert=True)
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        else:
            try:
                bot.send_message(int(target_uid), f"❌ رسید پرداخت شما برای پکیج **{pkg['name']}** توسط ادمین رد شد.", parse_mode="Markdown")
            except Exception:
                pass
            bot.answer_callback_query(call.id, "❌ رسید رد شد.", show_alert=True)
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        return

    if data == "tr_coins":
        user_states[call.from_user.id] = {"action": "tr_coins_target"}
        bot.send_message(
            call.message.chat.id,
            "💰 **انتقال سکه (کوین)**\nشناسه اختصاصی بازیکن مقصد را وارد کنید (مثلاً `USR-1002`):",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "start_spy":
        user_states[call.from_user.id] = {"action": "spy_target"}
        bot.send_message(
            call.message.chat.id,
            f"🕵️ **ارسال جاسوس** (هزینه: **{format_num(SPY_BASE_COST)}** کوین)\n"
            f"شناسه اختصاصی هدف را وارد کنید (مثلاً `USR-1002`):",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data.startswith("prod_fac:"):
        f_key = data.split(":")[1]
        f_info = MISSILE_FACTORIES.get(f_key)
        if not f_info:
            bot.answer_callback_query(call.id, "❌ کارخانه نامعتبر است.", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "fac_produce", "factory_key": f_key}
        w_list = ", ".join(f"`{w}`" for w in f_info["weapons"])
        bot.send_message(
            call.message.chat.id,
            f"🏭 **تولید در {f_info['name']}**\n"
            f"سلاح‌های مجاز: {w_list}\n"
            f"زمان هر عدد: **{f_info['minutes_per_unit']} دقیقه**\n\n"
            f"فرمت ارسال:\n`کد_سلاح تعداد`\nمثال: `{f_info['weapons'][0]} 5`",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "collect_prod":
        now = time.time()
        collected = []
        remaining = []
        with db_lock:
            for j in user_data.get("production_jobs", []):
                if now >= j["finish_ts"]:
                    wk, wq = j["weapon_key"], int(j["qty"])
                    user_data["inventory"][wk] = user_data["inventory"].get(wk, 0) + wq
                    collected.append(f"{wq}× {WEAPONS[wk]['name']}")
                else:
                    remaining.append(j)
            user_data["production_jobs"] = remaining
            if collected:
                trigger_save()
        if collected:
            bot.send_message(call.message.chat.id, "📦 **تولیدات آماده تحویل داده شدند:**\n• " + "\n• ".join(collected))
        else:
            bot.answer_callback_query(call.id, "⏳ هنوز هیچ سفارشی آماده تحویل نیست!", show_alert=True)
        return

    if data == "confirm_surrender":
        with db_lock:
            c_name = user_data.get("country")
            if not c_name:
                bot.answer_callback_query(call.id, "❌ شما کشوری ندارید!", show_alert=True)
                return
            if c_name in db["countries"]:
                db["countries"][c_name]["owner"] = None
                db["countries"][c_name]["pop"] = INITIAL_POPULATION
                db["countries"][c_name]["destroyed"] = False
            user_data["country"] = None
            if not user_data.get("is_plus"):
                user_data["inventory"] = {k: 0 for k in WEAPONS}
                surrender_note = "و تجهیزات شما پاک شد."
            else:
                surrender_note = "و به دلیل داشتن نشان **➕ پلاس**، تجهیزات شما کاملاً حفظ شد!"
            trigger_save()
        bot.send_message(call.message.chat.id, f"🏳️ شما از **{c_name}** خارج شدید، کشور آزاد شد {surrender_note}", parse_mode="Markdown", reply_markup=get_main_menu())
        bot.answer_callback_query(call.id)
        return

@bot.message_handler(content_types=['photo', 'document'])
def handle_receipt_media(message):
    tg_id = message.from_user.id
    state = user_states.get(tg_id)
    if not state or state.get("action") != "upload_receipt":
        return
    pkg_id = state["pkg_id"]
    pkg = db.get("shop_packages", {}).get(pkg_id)
    user_data, _ = ensure_user(message.from_user)
    user_states.pop(tg_id, None)
    if not pkg:
        bot.send_message(message.chat.id, "❌ پکیج پیدا نشد.", reply_markup=get_main_menu())
        return
    order_id = f"{int(time.time())}_{tg_id}"
    with db_lock:
        db.setdefault("pending_orders", {})[order_id] = {
            "user_id": str(tg_id),
            "pkg_id": pkg_id,
            "status": "pending",
            "handled_by": None
        }
        trigger_save()
    mk = types.InlineKeyboardMarkup()
    mk.add(
        types.InlineKeyboardButton("✅ تایید و واریز + نشان پلاس", callback_data=f"pay_ok:{order_id}"),
        types.InlineKeyboardButton("❌ رد رسید", callback_data=f"pay_no:{order_id}")
    )
    caption = (
        f"🧾 **رسید پرداخت جدید**\n"
        f"👤 خریدار: **{user_data['name']}** (`{user_data['custom_id']}`)\n"
        f"💎 پکیج: **{pkg['name']}**\n"
        f"💵 مبلغ: **{format_num(pkg['price_toman'])} تومان**\n"
        f"📝 توضیح کاربر: {message.caption or '-'}"
    )
    # ارسال فقط و فقط برای ادمین‌ها
    for aid in set(ADMIN_IDS):
        try:
            if message.photo:
                bot.send_photo(aid, message.photo[-1].file_id, caption=caption, parse_mode="Markdown", reply_markup=mk)
            else:
                bot.send_document(aid, message.document.file_id, caption=caption, parse_mode="Markdown", reply_markup=mk)
        except Exception:
            pass
    bot.send_message(message.chat.id, "✅ رسید شما فقط برای ادمین‌ها ارسال شد. پس از تایید، پکیج و نشان ➕ فعال می‌شود.", reply_markup=get_main_menu())

@bot.message_handler(func=lambda message: True)
def handle_text_messages(message):
    tg_id = message.from_user.id
    uid = str(tg_id)
    text = (message.text or "").strip()
    user_data, _ = ensure_user(message.from_user)

    if is_user_banned(user_data):
        return

    if text == "🔙 بازگشت به منوی اصلی":
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "🏠 منوی اصلی:", reply_markup=get_main_menu())
        return

    if tg_id in user_states:
        state = user_states[tg_id]
        action = state.get("action")

        # مراحل ساخت پکیج فروشگاهی توسط ادمین
        if action == "adm_pkg_name" and is_admin(tg_id):
            state["pkg"]["name"] = text
            state["action"] = "adm_pkg_coins"
            bot.send_message(message.chat.id, "💰 **مرحله ۲ از ۶:** تعداد **سکه (کوین)** پکیج را وارد کنید (مثلاً `50000`):", parse_mode="Markdown")
            return
        if action == "adm_pkg_coins" and is_admin(tg_id):
            if not text.isdigit():
                bot.send_message(message.chat.id, "❌ فقط عدد وارد کنید:")
                return
            state["pkg"]["coins"] = int(text)
            state["action"] = "adm_pkg_weapon"
            bot.send_message(
                message.chat.id,
                "🚀 **مرحله ۳ از ۶:** کد و تعداد **موشک/سلاح** را وارد کنید (مثال: `ir5 2` یا اگر موشک ندارد `0`):\n\n" + get_weapons_code_list(),
                parse_mode="Markdown"
            )
            return
        if action == "adm_pkg_weapon" and is_admin(tg_id):
            if text == "0":
                state["pkg"]["weapon_key"] = None
                state["pkg"]["weapon_qty"] = 0
            else:
                parts = text.split()
                if len(parts) != 2 or parts[0].lower() not in WEAPONS or not parts[1].isdigit():
                    bot.send_message(
                        message.chat.id,
                        "❌ فرمت نامعتبر! مثال درست: `ir5 2` یا `0` (اگر موشک ندارد):",
                        parse_mode="Markdown"
                    )
                    return
                state["pkg"]["weapon_key"] = parts[0].lower()
                state["pkg"]["weapon_qty"] = int(parts[1])
            state["action"] = "adm_pkg_price"
            bot.send_message(message.chat.id, "💵 **مرحله ۴ از ۶:** مبلغ پکیج به **تومان** را وارد کنید (مثلاً `50000`):", parse_mode="Markdown")
            return
        if action == "adm_pkg_price" and is_admin(tg_id):
            if not text.isdigit():
                bot.send_message(message.chat.id, "❌ فقط عدد وارد کنید (مثال: `50000`):", parse_mode="Markdown")
                return
            state["pkg"]["price_toman"] = int(text)
            state["action"] = "adm_pkg_desc"
            bot.send_message(message.chat.id, "📝 **مرحله ۵ از ۶:** **توضیحات پکیج** را وارد کنید (مثلاً: تحویل فوری + نشان پلاس):", parse_mode="Markdown")
            return
        if action == "adm_pkg_desc" and is_admin(tg_id):
            state["pkg"]["desc"] = text if text else "-"
            state["action"] = "adm_pkg_card"
            try:
                bot.send_message(message.chat.id, "💳 مرحله ۶ از ۶: شماره کارت (و در صورت تمایل نام صاحب کارت) را وارد کنید:")
            except Exception as e:
                print(f"❌ خطا در adm_pkg_desc: {e}")
            return
        if action == "adm_pkg_card" and is_admin(tg_id):
            state["pkg"]["card"] = text if text else "تنظیم نشده"
            with db_lock:
                pkg_id = str(db.get("next_pkg_id", 1))
                db["next_pkg_id"] = int(pkg_id) + 1
                db.setdefault("shop_packages", {})[pkg_id] = state["pkg"]
                db["payment_card"] = state["pkg"]["card"]
                trigger_save()
            pkg_name = state["pkg"]["name"]
            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ پکیج «{pkg_name}» با موفقیت در فروشگاه ویژه ثبت شد! (کد پکیج: {pkg_id})",
                reply_markup=get_main_menu()
            )
            return

        # نمایش لیست سلاح‌های کاربر برای حذف توسط ادمین
        if action == "adm_delm" and is_admin(tg_id):
            target_uid, target_user = find_user_by_identifier(text)
            user_states.pop(tg_id, None)
            if not target_user:
                bot.send_message(message.chat.id, "❌ کاربر پیدا نشد.", reply_markup=get_main_menu())
                return
            inv = target_user.get("inventory", {})
            mk = types.InlineKeyboardMarkup(row_width=1)
            has_any = False
            for wk, cnt in inv.items():
                if int(cnt or 0) > 0 and wk in WEAPONS:
                    has_any = True
                    mk.add(types.InlineKeyboardButton(
                        f"🗑 حذف {WEAPONS[wk]['name']} (موجودی: {cnt})",
                        callback_data=f"adm_rmw:{target_uid}:{wk}"
                    ))
            if not has_any:
                bot.send_message(
                    message.chat.id,
                    f"ℹ️ انبار سلاح کاربر **{target_user.get('name', 'فرمانده')}** (`{target_user['custom_id']}`) کاملاً خالی است.",
                    parse_mode="Markdown", reply_markup=get_main_menu()
                )
                return
            mk.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
            bot.send_message(
                message.chat.id,
                f"🗑 **سلاح‌های کاربر {target_user.get('name', 'فرمانده')} (`{target_user['custom_id']}`):**\nبرای حذف کامل هر سلاح روی آن بزنید:",
                parse_mode="Markdown", reply_markup=mk
            )
            return

        # حذف / کسر سکه از کاربر توسط ادمین
        if action == "adm_delc" and is_admin(tg_id):
            parts = text.split()
            user_states.pop(tg_id, None)
            if len(parts) != 2 or not parts[1].isdigit():
                bot.send_message(message.chat.id, "❌ فرمت نامعتبر! مثال درست:\n`USR-1002 5000`", parse_mode="Markdown", reply_markup=get_main_menu())
                return
            target, amount = parts[0], int(parts[1])
            with db_lock:
                uid_found, udata = find_user_by_identifier(target)
                if not udata:
                    bot.send_message(message.chat.id, "❌ کاربر پیدا نشد.", reply_markup=get_main_menu())
                    return
                old_coins = int(udata.get("coins", 0))
                new_coins = max(0, old_coins - amount)
                udata["coins"] = new_coins
                trigger_save()
            bot.send_message(
                message.chat.id,
                f"✅ مقدار **{format_num(amount)}** کوین از کاربر `{udata['custom_id']}` کسر شد.\nموجودی قبلی: {format_num(old_coins)} | موجودی فعلی: **{format_num(new_coins)}**",
                parse_mode="Markdown", reply_markup=get_main_menu()
            )
            return

        if action == "tr_coins_target":
            target_uid, target_data = find_user_by_identifier(text)
            if not target_data or target_uid == uid:
                bot.send_message(message.chat.id, "❌ شناسه نامعتبر است.", reply_markup=get_back_menu())
                return
            user_states[tg_id] = {"action": "tr_coins_amount", "target_uid": target_uid}
            bot.send_message(message.chat.id, f"مقصد: `{target_data['custom_id']}`\nمبلغ انتقال (کوین) را وارد کنید:", parse_mode="Markdown", reply_markup=get_back_menu())
            return

        if action == "tr_coins_amount":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد معتبر وارد کنید:", reply_markup=get_back_menu())
                return
            amt = int(text)
            target_uid = state["target_uid"]
            with db_lock:
                if user_data["coins"] < amt or amt > DAILY_COIN_TRANSFER_LIMIT:
                    bot.send_message(message.chat.id, f"❌ موجودی ناکافی یا بیشتر از سقف روزانه ({format_num(DAILY_COIN_TRANSFER_LIMIT)}).", reply_markup=get_main_menu())
                    user_states.pop(tg_id, None)
                    return
                user_data["coins"] -= amt
                db["users"][target_uid]["coins"] = int(db["users"][target_uid].get("coins", 0)) + amt
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ **{format_num(amt)}** کوین با موفقیت منتقل شد!", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "redeem_code":
            code = text.upper()
            with db_lock:
                promo = db["promo_codes"].get(code)
                if not promo:
                    bot.send_message(message.chat.id, "❌ کد جایزه نامعتبر است.", reply_markup=get_main_menu())
                elif uid in promo["used_by"]:
                    bot.send_message(message.chat.id, "❌ شما قبلاً از این کد استفاده کرده‌اید.", reply_markup=get_main_menu())
                elif len(promo["used_by"]) >= promo["max_uses"]:
                    bot.send_message(message.chat.id, "❌ ظرفیت این کد تکمیل شده است.", reply_markup=get_main_menu())
                else:
                    promo["used_by"].append(uid)
                    c_amt = int(promo.get("coins", 0))
                    user_data["coins"] = int(user_data.get("coins", 0)) + c_amt
                    w_msg = ""
                    if promo.get("weapon_key") and promo.get("weapon_qty", 0) > 0:
                        wk, wq = promo["weapon_key"], int(promo["weapon_qty"])
                        user_data["inventory"][wk] = user_data["inventory"].get(wk, 0) + wq
                        w_msg = f"\n🚀 سلاح هدیه: {wq}× {WEAPONS[wk]['name']}"
                    trigger_save()
                    bot.send_message(message.chat.id, f"🎉 کد `{code}` فعال شد!\n💰 +{format_num(c_amt)} کوین{w_msg}", parse_mode="Markdown", reply_markup=get_main_menu())
            user_states.pop(tg_id, None)
            return

        if action == "statement":
            stmt_msg = f"📢 **بیانیه رسمی {user_data.get('country') or user_data['name']}**\n\n{text}\n\n🕒 {get_iran_time_str()}"
            with db_lock:
                user_data["coins"] = int(user_data.get("coins", 0)) + STATEMENT_REWARD_COINS
                db["war_logs"].insert(0, stmt_msg)
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()
            for u_id_str in list(db["users"].keys()):
                if u_id_str != uid:
                    try:
                        bot.send_message(int(u_id_str), stmt_msg, parse_mode="Markdown")
                    except Exception:
                        pass
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ بیانیه شما منتشر شد و **+{STATEMENT_REWARD_COINS}** کوین پاداش گرفتید!", parse_mode="Markdown", reply_markup=get_main_menu())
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
                    bot.send_message(message.chat.id, f"❌ موجودی کافی نیست! هزینه: {format_num(total_cost)} کوین", reply_markup=get_back_menu())
                    return
                user_data["coins"] -= total_cost
                user_data["inventory"][w_key] = user_data["inventory"].get(w_key, 0) + count
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ خرید انجام شد!\n🚀 **{w_info['name']}** × {count}\n💸 هزینه: {format_num(total_cost)} کوین",
                parse_mode="Markdown", reply_markup=get_main_menu()
            )
            return

        if action == "attack_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            count = int(text)
            w_key = state["weapon_key"]
            target_c = state["target_country"]
            w_info = WEAPONS[w_key]
            with db_lock:
                available = user_data["inventory"].get(w_key, 0)
                if count > available:
                    bot.send_message(message.chat.id, f"❌ فقط **{available}** عدد از این سلاح دارید!", parse_mode="Markdown", reply_markup=get_back_menu())
                    return
                c_info = db["countries"].get(target_c)
                if not c_info or c_info["destroyed"]:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ این کشور در دسترس نیست!", reply_markup=get_main_menu())
                    return
                user_data["inventory"][w_key] -= count
                raw_damage = count * w_info["damage"]
                actual_damage = min(c_info["pop"], raw_damage)
                c_info["pop"] -= actual_damage
                user_data["total_damage"] += actual_damage
                coin_loot = random.randint(40, 150) + (actual_damage // 400)
                user_data["coins"] += coin_loot
                defender_uid = c_info["owner"]
                if c_info["pop"] <= 0:
                    c_info["pop"] = 0
                    c_info["destroyed"] = True
                    c_info["owner"] = None
                    user_data["kills"] += 1
                    if defender_uid and defender_uid in db["users"]:
                        db["users"][defender_uid]["country"] = None
                        if not db["users"][defender_uid].get("is_plus"):
                            db["users"][defender_uid]["inventory"] = {k: 0 for k in WEAPONS}
                attacker_country = user_data["country"] or user_data["name"]
                war_report = (
                    f"⚔️ **حمله نظامی!**\n"
                    f"🚩 مهاجم: **{attacker_country}** (`{user_data['custom_id']}`)\n"
                    f"🎯 هدف: **{target_c}**\n"
                    f"🚀 سلاح: {count}× {w_info['name']}\n"
                    f"💀 تلفات: **{format_num(actual_damage)}** | باقی‌مانده: **{format_num(c_info['pop'])}**"
                )
                db["war_logs"].insert(0, war_report)
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()
            if defender_uid and defender_uid != uid:
                try:
                    bot.send_message(int(defender_uid), f"🚨 **حمله به کشور شما ({target_c})!**\n{war_report}", parse_mode="Markdown")
                except Exception:
                    pass
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"{war_report}\n💰 غنیمت: +{format_num(coin_loot)} کوین", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "fac_produce":
            parts = text.split()
            f_key = state["factory_key"]
            f_info = MISSILE_FACTORIES[f_key]
            if len(parts) != 2 or parts[0].lower() not in f_info["weapons"] or not parts[1].isdigit() or int(parts[1]) <= 0:
                bot.send_message(message.chat.id, f"❌ فرمت نامعتبر! مثال: `{f_info['weapons'][0]} 5`", parse_mode="Markdown", reply_markup=get_back_menu())
                return
            wk, qty = parts[0].lower(), int(parts[1])
            finish_ts = time.time() + (qty * f_info["minutes_per_unit"] * 60)
            with db_lock:
                user_data.setdefault("production_jobs", []).append({"weapon_key": wk, "qty": qty, "finish_ts": finish_ts})
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ سفارش تولید **{qty}× {WEAPONS[wk]['name']}** ثبت شد.\n⏳ زمان آماده شدن: **{qty * f_info['minutes_per_unit']} دقیقه**",
                parse_mode="Markdown", reply_markup=get_main_menu()
            )
            return

        if action == "upload_receipt":
            pkg_id = state["pkg_id"]
            pkg = db.get("shop_packages", {}).get(pkg_id)
            user_states.pop(tg_id, None)
            if not pkg:
                bot.send_message(message.chat.id, "❌ پکیج پیدا نشد.", reply_markup=get_main_menu())
                return
            order_id = f"{int(time.time())}_{tg_id}"
            with db_lock:
                db.setdefault("pending_orders", {})[order_id] = {"user_id": uid, "pkg_id": pkg_id, "status": "pending", "handled_by": None}
                trigger_save()
            mk = types.InlineKeyboardMarkup()
            mk.add(
                types.InlineKeyboardButton("✅ تایید و واریز + نشان پلاس", callback_data=f"pay_ok:{order_id}"),
                types.InlineKeyboardButton("❌ رد رسید", callback_data=f"pay_no:{order_id}")
            )
            txt_adm = (
                f"🧾 **رسید متنی جدید**\n👤 خریدار: **{user_data['name']}** (`{user_data['custom_id']}`)\n"
                f"💎 پکیج: **{pkg['name']}** ({format_num(pkg['price_toman'])} تومان)\n📝 متن رسید: {text}"
            )
            for aid in set(ADMIN_IDS):
                try:
                    bot.send_message(aid, txt_adm, parse_mode="Markdown", reply_markup=mk)
                except Exception:
                    pass
            bot.send_message(message.chat.id, "✅ رسید شما فقط برای ادمین‌ها ارسال شد.", reply_markup=get_main_menu())
            return

        # اکشن‌های متنی پنل ادمین (بدون نیاز به اسلش)
        if is_admin(tg_id) and action in ("adm_newcode", "adm_sendcode", "adm_message", "adm_givem", "adm_givec", "adm_addcountry", "adm_ban", "adm_unban"):
            user_states.pop(tg_id, None)
            if action == "adm_newcode":
                message.text = f"/newcode {text}"
                handle_newcode_cmd(message)
            elif action == "adm_sendcode":
                message.text = f"/sendcode {text}"
                handle_sendcode(message)
            elif action == "adm_message":
                message.text = f"/message {text}"
                handle_admin_message(message)
            elif action == "adm_givem":
                message.text = f"/givem {text}"
                handle_givem_cmd(message)
            elif action == "adm_givec":
                message.text = f"/givec {text}"
                handle_givec_cmd(message)
            elif action == "adm_addcountry":
                message.text = f"/addcountry {text}"
                handle_addcountry_cmd(message)
            elif action == "adm_ban":
                message.text = f"/ban {text}"
                handle_ban_cmd(message)
            elif action == "adm_unban":
                message.text = f"/unban {text}"
                handle_unban_cmd(message)
            return

    # دکمه‌های منوی اصلی
    if text == "🌍 کشورگیری":
        if user_data["country"]:
            bot.send_message(message.chat.id, f"❌ شما هم‌اکنون حاکم **{user_data['country']}** هستید.", parse_mode="Markdown")
        else:
            mk = build_country_keyboard(0, mode="claim")
            bot.send_message(message.chat.id, "🌍 **کشور مورد نظر خود را انتخاب کنید:**", parse_mode="Markdown", reply_markup=mk)
    elif text == "🗺 کشورهای ثبت‌شده":
        claimed = [c for c, info in db.get("countries", {}).items() if info.get("owner") and not info.get("destroyed")]
        bot.send_message(
            message.chat.id,
            "🗺 **کشورهای ثبت‌شده:**\n\n" + ("\n".join(claimed) if claimed else "هنوز کشوری ثبت نشده است."),
            parse_mode="Markdown"
        )
    elif text == "⚔️ حمله":
        if not user_data["country"]:
            bot.send_message(message.chat.id, "❌ ابتدا باید کشور بگیرید!")
        else:
            mk = build_country_keyboard(0, mode="attack", exclude_country=user_data["country"])
            bot.send_message(message.chat.id, "🎯 **کشور هدف برای حمله را انتخاب کنید:**", parse_mode="Markdown", reply_markup=mk)
    elif text == "🤝 اتحادها":
        bot.send_message(message.chat.id, "🤝 بخش اتحادها در حال به‌روزرسانی است.")
    elif text == "💎 فروشگاه ویژه (پولی)":
        pkgs = db.get("shop_packages", {})
        if not pkgs:
            bot.send_message(message.chat.id, "در حال حاضر هیچ پکیج ویژه‌ای در فروشگاه ثبت نشده است.")
            return
        mk = types.InlineKeyboardMarkup(row_width=1)
        for pid, p in pkgs.items():
            mk.add(types.InlineKeyboardButton(
                f"💎 {p['name']} — {format_num(p['price_toman'])} تومان",
                callback_data=f"buy_pkg:{pid}"
            ))
        bot.send_message(
            message.chat.id,
            "💎 **فروشگاه ویژه (خرید با پول)**\nپکیج مورد نظر را انتخاب کنید:",
            parse_mode="Markdown", reply_markup=mk
        )
    elif text == "🛒 خرید تجهیزات":
        mk = types.InlineKeyboardMarkup(row_width=1)
        for wk, wi in WEAPONS.items():
            mk.add(types.InlineKeyboardButton(f"{wi['name']} | {format_num(wi['price'])} کوین | آسیب: {format_num(wi['damage'])}", callback_data=f"buy_w:{wk}"))
        bot.send_message(message.chat.id, f"🛒 **فروشگاه تسلیحات**\n💰 موجودی: **{format_num(user_data['coins'])}** کوین", parse_mode="Markdown", reply_markup=mk)
    elif text == "🏛 دولت و اقتصاد":
        biz_map = user_data.get("businesses", {})
        owned_lines = []
        total_inc = 0
        for bk, bi in BUSINESSES.items():
            qty = int(biz_map.get(bk, 0) or 0)
            if qty > 0:
                inc = bi["income_15m"] * qty
                total_inc += inc
                owned_lines.append(f"• {bi['name']}: **{qty}** عدد (درآمد: {format_num(inc)} کوین / ۱۵ دقیقه)")
        owned_txt = "\n".join(owned_lines) if owned_lines else "هنوز هیچ زیرساختی نساخته‌اید."

        mk = types.InlineKeyboardMarkup(row_width=1)
        for bk, bi in BUSINESSES.items():
            qty = int(biz_map.get(bk, 0) or 0)
            mk.add(types.InlineKeyboardButton(
                f"{bi['name']} ({qty}) | هزینه: {format_num(bi['cost'])} | +{format_num(bi['income_15m'])}/۱۵دقیقه",
                callback_data=f"buy_b:{bk}"
            ))
        bot.send_message(
            message.chat.id,
            f"🏛 **دولت و اقتصاد** (واریز خودکار هر ۱۵ دقیقه)\n\n"
            f"🏗 **ساختمان‌های ساخته‌شده شما:**\n{owned_txt}\n\n"
            f"💵 **مجموع درآمد هر ۱۵ دقیقه:** **{format_num(total_inc)}** کوین",
            parse_mode="Markdown", reply_markup=mk
        )
    elif text == "🏦 وام کسب‌وکار":
        mk = types.InlineKeyboardMarkup(row_width=1)
        for bk, bi in BUSINESSES.items():
            mk.add(types.InlineKeyboardButton(f"🏦 {bi['name']} (بدهی با کارمزد: {format_num(int(bi['cost'] * 1.2))})", callback_data=f"loan_b:{bk}"))
        bot.send_message(
            message.chat.id,
            f"🏦 **وام کسب‌وکار**\nبدهی فعلی شما: **{format_num(user_data.get('loan_remaining', 0))}** کوین\nزیرساخت مستقیماً ساخته می‌شود و قسط هر ۱۵ دقیقه از درآمد همان زیرساخت کسر می‌شود:",
            parse_mode="Markdown", reply_markup=mk
        )
    elif text == "🏗 امکانات رفاهی":
        mk = types.InlineKeyboardMarkup(row_width=1)
        for wfk, wfi in WELFARE_ITEMS.items():
            mk.add(types.InlineKeyboardButton(f"{wfi['name']} | هزینه: {format_num(wfi['cost'])} | +{wfi['boost']}% رفاه", callback_data=f"buy_wf:{wfk}"))
        bot.send_message(
            message.chat.id,
            f"🏗 **امکانات رفاهی مردم**\nرضایت و رفاه فعلی مردم: **{user_data.get('welfare', 100)}%**",
            parse_mode="Markdown", reply_markup=mk
        )
    elif text == "🕵️ جاسوسی و ضدجاسوسی":
        mk = types.InlineKeyboardMarkup(row_width=1)
        mk.add(types.InlineKeyboardButton(f"🕵️ ارسال جاسوس (هزینه: {format_num(SPY_BASE_COST)} کوین)", callback_data="start_spy"))
        mk.add(types.InlineKeyboardButton(f"🛡 ارتقای سپر ضدجاسوسی ({format_num(DEFENSE_SYSTEMS['anti_spy']['cost'])} کوین)", callback_data="buy_def:anti_spy"))
        bot.send_message(
            message.chat.id,
            f"🕵️ **سازمان اطلاعات و امنیت**\nسطح ضدجاسوسی شما: `{user_data.get('defenses', {}).get('anti_spy', 0)}`",
            parse_mode="Markdown", reply_markup=mk
        )
    elif text == "🛡 پدافند و دفاعی":
        mk = types.InlineKeyboardMarkup(row_width=1)
        mk.add(types.InlineKeyboardButton(f"{DEFENSE_SYSTEMS['light']['name']} — {format_num(DEFENSE_SYSTEMS['light']['cost'])} کوین", callback_data="buy_def:light"))
        mk.add(types.InlineKeyboardButton(f"{DEFENSE_SYSTEMS['heavy']['name']} — {format_num(DEFENSE_SYSTEMS['heavy']['cost'])} کوین", callback_data="buy_def:heavy"))
        defs = user_data.get("defenses", {})
        bot.send_message(
            message.chat.id,
            f"🛡 **سیستم پدافندی ۳ سطحی**\nسبک: `{defs.get('light', 0)}` | قوی و اتمی: `{defs.get('heavy', 0)}`\n*(موشک‌های ایرانی از پدافند عبور می‌کنند)*",
            parse_mode="Markdown", reply_markup=mk
        )
    elif text == "🏭 کارخانه موشک":
        mk = types.InlineKeyboardMarkup(row_width=1)
        facs = user_data.get("factories", {})
        for fk, fi in MISSILE_FACTORIES.items():
            if facs.get(fk):
                mk.add(types.InlineKeyboardButton(f"▶️ تولید در {fi['name']}", callback_data=f"prod_fac:{fk}"))
            else:
                mk.add(types.InlineKeyboardButton(f"🛒 خرید {fi['name']} ({format_num(fi['cost'])} کوین)", callback_data=f"buy_fac:{fk}"))
        mk.add(types.InlineKeyboardButton("📦 دریافت موشک‌های آماده", callback_data="collect_prod"))
        now = time.time()
        jobs = user_data.get("production_jobs", [])
        job_lines = []
        for j in jobs:
            rem_min = max(0, int((j["finish_ts"] - now) // 60))
            status = "✅ آماده تحویل" if now >= j["finish_ts"] else f"⏳ {rem_min} دقیقه باقی‌مانده"
            job_lines.append(f"• {j['qty']}× {WEAPONS[j['weapon_key']]['name']} ({status})")
        jobs_txt = ("\n\n📋 **سفارش‌های تولید:**\n" + "\n".join(job_lines)) if job_lines else ""
        bot.send_message(message.chat.id, f"🏭 **کارخانه‌های تولید موشک اختصاصی** (زمان‌دار):{jobs_txt}", parse_mode="Markdown", reply_markup=mk)
    elif text == "👤 پروفایل کاربر":
        inv = [f"• {WEAPONS[k]['name']}: **{v}**" for k, v in user_data.get("inventory", {}).items() if int(v or 0) > 0]
        plus_badge = " ➕" if user_data.get("is_plus") else ""
        safe_name = str(user_data.get("name") or "فرمانده").replace("_", " ").replace("*", "").replace("`", "")
        bot.send_message(
            message.chat.id,
            f"👤 **پروفایل {safe_name}{plus_badge}** (`{user_data.get('custom_id', '-')}`)\n"
            f"🏴 کشور: **{user_data.get('country') or 'ندارد'}**\n"
            f"💰 کوین: **{format_num(user_data.get('coins', 0))}**\n"
            f"💳 بدهی وام: **{format_num(user_data.get('loan_remaining', 0))}**\n"
            f"🏗 رفاه مردم: **{user_data.get('welfare', 100)}%**\n"
            f"🏆 فتح: **{user_data.get('kills', 0)}** | آسیب کل: **{format_num(user_data.get('total_damage', 0))}**\n\n"
            f"🚀 **زرادخانه:**\n" + ("\n".join(inv) if inv else "خالی"),
            parse_mode="Markdown"
        )
    elif text == "🏆 رتبه‌بندی":
        def safe_clean(s):
            return str(s or "فرمانده").replace("_", " ").replace("*", "").replace("`", "")
        ranking = sorted(
            db.get("users", {}).values(),
            key=lambda u: (int(u.get("kills", 0) or 0), int(u.get("total_damage", 0) or 0), int(u.get("coins", 0) or 0)),
            reverse=True
        )[:10]
        lines = []
        for i, u in enumerate(ranking, 1):
            p_badge = " ➕" if u.get("is_plus") else ""
            lines.append(f"{i}. **{safe_clean(u.get('name'))}{p_badge}** (`{u.get('custom_id', '-')}`) — فتح: {int(u.get('kills', 0) or 0)} | آسیب: {format_num(u.get('total_damage', 0))} | کوین: {format_num(u.get('coins', 0))}")
        bot.send_message(message.chat.id, "🏆 **۱۰ فرمانده برتر جهان:**\n\n" + ("\n".join(lines) if lines else "هنوز رکوردی ثبت نشده است."), parse_mode="Markdown")
    elif text == "🎁 پاداش روزانه":
        today = get_today_str()
        if user_data.get("last_daily") == today:
            bot.send_message(message.chat.id, "⏳ پاداش روزانه امروز را دریافت کرده‌اید.")
            return
        with db_lock:
            user_data["last_daily"] = today
            user_data["coins"] = int(user_data.get("coins", 0)) + DAILY_REWARD_COINS
            trigger_save()
        bot.send_message(message.chat.id, f"🎁 **+{DAILY_REWARD_COINS}** کوین پاداش روزانه دریافت کردید!", parse_mode="Markdown")
    elif text == "📰 گزارش جنگ‌ها":
        logs = db.get("war_logs", [])[:10]
        bot.send_message(message.chat.id, "📰 **آخرین اخبار و گزارش‌ها:**\n\n" + ("\n\n".join(logs) if logs else "هنوز گزارشی ثبت نشده است."), parse_mode="Markdown")
    elif text == "📢 صدور بیانیه":
        user_states[tg_id] = {"action": "statement"}
        bot.send_message(message.chat.id, "📢 متن بیانیه رسمی خود را ارسال کنید:", reply_markup=get_back_menu())
    elif text == "🎟 کد جایزه":
        user_states[tg_id] = {"action": "redeem_code"}
        bot.send_message(message.chat.id, "🎟 کد جایزه را وارد کنید:", reply_markup=get_back_menu())
    elif text == "💸 انتقال سکه و سلاح":
        mk = types.InlineKeyboardMarkup()
        mk.add(types.InlineKeyboardButton("💰 انتقال سکه", callback_data="tr_coins"))
        bot.send_message(message.chat.id, "💸 نوع انتقال را انتخاب کنید:", reply_markup=mk)
    elif text == "🏳️ خروج از کشور / تسلیم":
        if not user_data.get("country"):
            bot.send_message(message.chat.id, "❌ شما کشوری ندارید!")
            return
        mk = types.InlineKeyboardMarkup()
        mk.add(types.InlineKeyboardButton("✅ بله، تسلیم می‌شوم", callback_data="confirm_surrender"))
        bot.send_message(message.chat.id, f"⚠️ آیا از خروج از **{user_data['country']}** مطمئن هستید؟", parse_mode="Markdown", reply_markup=mk)

# ==============================================================================
# ۱۰. وب‌سرور Flask و اجرای ربات (Webhook روی Render یا Polling پایدار)
# ==============================================================================
@app.route("/", methods=["GET"])
def health_check():
    return "World War Bot is running!", 200

@app.route("/health", methods=["GET"])
def deep_health_check():
    return {"status": "ok", "users": len(db.get("users", {}))}, 200

@app.route(f"/webhook/{BOT_TOKEN}", methods=["POST"])
def webhook_handler():
    if request.headers.get("content-type") == "application/json":
        json_string = request.get_data().decode("utf-8")
        update = telebot.types.Update.de_json(json_string)
        bot.process_new_updates([update])
        return "OK", 200
    return "Forbidden", 403

def start_bot_threads():
    load_db_from_github()
    threading.Thread(target=background_sync_worker, daemon=True).start()
    threading.Thread(target=quarter_hour_business_worker, daemon=True).start()
    threading.Thread(target=keep_alive_worker, daemon=True).start()

if __name__ == "__main__":
    start_bot_threads()
    if RENDER_EXTERNAL_URL:
        bot.remove_webhook()
        time.sleep(1)
        bot.set_webhook(url=f"{RENDER_EXTERNAL_URL}/webhook/{BOT_TOKEN}")
        port = int(os.environ.get("PORT", 10000))
        app.run(host="0.0.0.0", port=port)
    else:
        bot.remove_webhook()
        threading.Thread(
            target=lambda: app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)), use_reloader=False),
            daemon=True
        ).start()
        bot.infinity_polling(timeout=20, long_polling_timeout=20)
