import os
import json
import time
import base64
import random
import threading
from datetime import datetime
import requests
from flask import Flask
import telebot
from telebot import types

# ==============================================================================
# ۱. تنظیمات و متغیرهای محیطی (Render Environment Variables)
# ==============================================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "123456789"))

# تنظیمات ذخیره‌سازی ابری در گیت‌هاب (برای جلوگیری از پاک شدن اطلاعات در پلن رایگان Render)
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "")  # فرمت: username/repo_name
GITHUB_FILE_PATH = os.environ.get("GITHUB_FILE_PATH", "database.json")

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

# قفل همزمانی برای جلوگیری از تداخل در خواندن و نوشتن دیتابیس
db_lock = threading.Lock()
user_states = {}  # ذخیره وضعیت فعلی کاربر در مراحل مختلف منوها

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
# ۳. مشخصات زرادخانه و سلاح‌ها (از ضعیف‌ترین تا قوی‌ترین)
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
}

INITIAL_POPULATION = 4000000      # جمعیت اولیه هر کشور: ۴ میلیون نفر
INITIAL_COINS = 1000              # موجودی اولیه بازیکن: ۱۰۰۰ کوین
DAILY_REWARD_COINS = 90           # پاداش روزانه (کمی کمتر از ارزان‌ترین سلاح ۱۲۰ کوینی)
STATEMENT_REWARD_COINS = 25       # پاداش صدور بیانیه (بسیار کمتر از قیمت سلاح‌ها)
REBUILD_COST_COINS = 100          # هزینه هر بار بازسازی کشور: ۱۰۰ کوین
REBUILD_POP_GAIN = 100000         # افزایش جمعیت در هر بار بازسازی: ۱۰۰,۰۰۰ نفر
DAILY_LOOT_COIN_LIMIT = 30        # حداکثر دفعات دریافت غنیمت سکه روزانه از حملات
DAILY_COIN_TRANSFER_LIMIT = 5000  # سقف انتقال سکه در روز

# ==============================================================================
# ۴. سیستم دیتابیس ابری متصل به GitHub (برای ماندگاری دائمی اطلاعات)
# ==============================================================================
db = {
    "users": {},        # اطلاعات بازیکنان: {str(user_id): {...}}
    "countries": {},    # وضعیت کشورها: {"🇮🇷 ایران": {"owner": user_id, "pop": 4000000, "destroyed": False}}
    "war_logs": [],     # تاریخچه جنگ‌ها
    "promo_codes": {},  # کدهای جایزه: {"NORUZ": {"coins": 500, "weapon": "w1", "weapon_qty": 2, "max_uses": 50, "used_by": []}}
    "next_uid": 1001    # شمارنده شناسه اختصاصی
}

github_file_sha = None
save_pending = False

def init_default_countries():
    """مقداردهی اولیه وضعیت تمامی ۱۹۵ کشور در صورت عدم وجود در دیتابیس"""
    for c_name in ALL_COUNTRIES:
        if c_name not in db["countries"]:
            db["countries"][c_name] = {
                "owner": None,
                "pop": INITIAL_POPULATION,
                "destroyed": False
            }

def load_db_from_github():
    """بارگذاری اطلاعات ذخیره شده از فایل database.json در مخزن گیت‌هاب"""
    global db, github_file_sha
    if not GITHUB_TOKEN or not GITHUB_REPO:
        print("⚠️ هشدار: توکن گیت‌هاب تنظیم نشده است. اطلاعات موقتاً در حافظه ذخیره می‌شوند.")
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
            print("ℹ️ فایل دیتابیس در GitHub یافت نشد؛ در حال ایجاد فایل جدید...")
            init_default_countries()
            push_db_to_github()
        else:
            print(f"❌ خطا در خواندن از GitHub: {resp.status_code} - {resp.text}")
            init_default_countries()
    except Exception as e:
        print(f"❌ استثناء در اتصال به GitHub: {e}")
        init_default_countries()

def push_db_to_github():
    """ارسال و بروزرسانی دیتابیس در مخزن گیت‌هاب"""
    global github_file_sha
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return

    with db_lock:
        json_str = json.dumps(db, ensure_ascii=False, indent=2)

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    encoded_content = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")
    payload = {
        "message": f"Auto-backup game state at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}",
        "content": encoded_content
    }
    if github_file_sha:
        payload["sha"] = github_file_sha

    try:
        resp = requests.put(url, headers=headers, json=payload, timeout=15)
        if resp.status_code in [200, 201]:
            github_file_sha = resp.json()["content"]["sha"]
            print("☁️ دیتابیس در GitHub همگام‌سازی شد.")
        elif resp.status_code == 409:
            r_get = requests.get(url, headers=headers, timeout=10)
            if r_get.status_code == 200:
                github_file_sha = r_get.json()["sha"]
                payload["sha"] = github_file_sha
                r_put = requests.put(url, headers=headers, json=payload, timeout=15)
                if r_put.status_code in [200, 201]:
                    github_file_sha = r_put.json()["content"]["sha"]
        else:
            print(f"❌ خطا در ذخیره در GitHub: {resp.status_code} - {resp.text}")
    except Exception as e:
        print(f"❌ خطا در ارسال به GitHub: {e}")

def trigger_save():
    """ذخیره غیرمسدودکننده در پس‌زمینه تا سرعت ربات پایین نیاید"""
    global save_pending
    save_pending = True

def background_sync_worker():
    """هر ۸ ثانیه در صورت تغییر اطلاعات، دیتابیس را به گیت‌هاب می‌فرستد"""
    global save_pending
    while True:
        time.sleep(8)
        if save_pending:
            save_pending = False
            push_db_to_github()

# ==============================================================================
# ۵. توابع کمکی مدیریت کاربران و منوها
# ==============================================================================
def get_today_str():
    return datetime.utcnow().strftime("%Y-%m-%d")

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
                "kills": 0,
                "total_damage": 0,
                "last_daily": "",
                "daily_coin_loot": {
                    "date": get_today_str(),
                    "count": 0
                },
                "banned_until": None,  # None = آزاد، 0 یا -1 = بن دائمی، timestamp = بن موقت تا آن زمان
                "ban_reason": "",
                "daily_transfers": {
                    "date": get_today_str(),
                    "coins": 0,
                    "weapons": {w_key: 0 for w_key in WEAPONS}
                }
            }
            trigger_save()
            return db["users"][uid], True
        if "banned_until" not in db["users"][uid]:
            db["users"][uid]["banned_until"] = None
            db["users"][uid]["ban_reason"] = ""
        if "daily_coin_loot" not in db["users"][uid]:
            db["users"][uid]["daily_coin_loot"] = {"date": get_today_str(), "count": 0}
        return db["users"][uid], False

def is_user_banned(user_data):
    """بررسی وضعیت بن دائمی یا موقت بازیکن و آزادسازی خودکار پس از پایان زمان بن موقت"""
    banned_until = user_data.get("banned_until")
    if banned_until is None:
        return False, None
    # بن دائمی
    if banned_until == 0 or banned_until == -1:
        return True, "دائمی"
    now_ts = time.time()
    if now_ts < banned_until:
        rem_sec = int(banned_until - now_ts)
        rem_mins = max(1, (rem_sec + 59) // 60)
        return True, f"{rem_mins} دقیقه باقی‌مانده"
    # زمان بن موقت به پایان رسیده است
    user_data["banned_until"] = None
    user_data["ban_reason"] = ""
    trigger_save()
    return False, None

def parse_ban_duration(duration_str):
    """تبدیل رشته مدت زمان (مثل 10m، 2h، 1d یا perm/permanent) به ثانیه یا None برای دائمی"""
    s = duration_str.strip().lower()
    if s in ["perm", "permanent", "forever", "inf", "0", "دایم", "دائمی"]:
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
        # پیش‌فرض عدد خالی: دقیقه
        return int(s) * 60
    return "INVALID"

def check_and_reset_daily_transfers(user_data):
    today = get_today_str()
    if "daily_transfers" not in user_data or user_data["daily_transfers"].get("date") != today:
        user_data["daily_transfers"] = {
            "date": today,
            "coins": 0,
            "weapons": {w_key: 0 for w_key in WEAPONS}
        }

def check_and_reset_daily_coin_loot(user_data):
    """ریست روزانه شمارنده غنیمت سکه از حملات (سقف ۳۰ بار در روز)"""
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
        types.KeyboardButton("🏥 بازسازی کشور"),
        types.KeyboardButton("👤 پروفایل کاربر"),
        types.KeyboardButton("🛒 خرید تجهیزات"),
        types.KeyboardButton("📢 صدور بیانیه"),
        types.KeyboardButton("🏆 رتبه‌بندی"),
        types.KeyboardButton("🎁 پاداش روزانه"),
        types.KeyboardButton("📰 گزارش جنگ‌ها"),
        types.KeyboardButton("🎟 کد جایزه"),
        types.KeyboardButton("🤝 انتقال سکه و سلاح"),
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

# ==============================================================================
# ۶. دستور /start و پنل ادمین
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
                f"🔢 آیدی عددی: `{message.from_user.id}`"
            )
            bot.send_message(ADMIN_ID, admin_msg, parse_mode="Markdown")
        except Exception:
            pass

    country_status = user_data["country"] if user_data["country"] else "❌ هنوز کشوری انتخاب نکرده‌اید"
    text = (
        f"🎖 سلام فرمانده **{user_data['name']}** به بازی استراتژیک **نبرد جهانی** خوش آمدید!\n\n"
        f"🔑 **شناسه اختصاصی شما:** `{user_data['custom_id']}`\n"
        f"🏴 **کشور فعلی:** {country_status}\n"
        f"💰 **موجودی اولیه:** {format_num(user_data['coins'])} کوین\n\n"
        f"از منوی زیر فرمان خود را صادر کنید 👇"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=get_main_menu())

@bot.message_handler(commands=['newcode'])
def admin_new_code(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    # پشتیبانی از دو حالت:
    # 1) /newcode نام_کد مقدار_کوین سقف_نفرات
    # 2) /newcode نام_کد مقدار_کوین سقف_نفرات کد_سلاح تعداد_سلاح (مثلاً /newcode GIFT1 500 20 w3 2 یا /newcode GIFT1 0 20 w3 2)
    if len(parts) not in [4, 6]:
        weapons_help = "\n".join([f"`{k}` = {v['name']}" for k, v in WEAPONS.items()])
        bot.reply_to(
            message,
            "⚠️ **فرمت صحیح دستور:**\n"
            "• کد سکه‌ای:\n`/newcode نام_کد مقدار_کوین سقف_نفرات`\n"
            "• کد سکه و سلاح:\n`/newcode نام_کد مقدار_کوین سقف_نفرات کد_سلاح تعداد_سلاح`\n\n"
            "مثال:\n`/newcode WARPACK 1000 30 w4 2`\n\n"
            f"📌 **کد سلاح‌ها:**\n{weapons_help}",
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
                f"❌ کد سلاح `{parts[4]}` معتبر نیست! از کدهای `w1` تا `w10` استفاده کنید.",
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

    # فرمت مورد انتظار:
    # /sendcode KODE_TAKHFIF توضیحات کد تخفیف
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
        f"📝 **توضیحات:** {description}\n\n"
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

    # فرمت‌ها:
    # /ban USR-1002 perm [دلیل]
    # /ban USR-1002 30m [دلیل]
    # /ban USR-1002 2h [دلیل]
    # /ban USR-1002 1d [دلیل]
    # /ban USR-1002 [دلیل] -> پیش‌فرض بن دائمی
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
        # اگر آرگومان سوم مدت زمان نبود، آن را به عنوان دلیل بن دائمی در نظر می‌گیریم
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
            # فقط کشورهای دارای مالک فعال که نابود نشده‌اند و کشور خود فرد نیستند (فقط نام کشور)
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

    # هر کسی کشور نگرفته باشد (جز در زمان claim کردن کشور یا بازگشت به منو) اجازه اقدام ندارد
    if not requires_country(user_data) and not (data.startswith("c_sel:") and data.split(":")[1] == "claim") and not (data.startswith("c_page:") and data.split(":")[1] == "claim"):
        bot.answer_callback_query(call.id, "❌ ابتدا باید یک کشور انتخاب کنید!", show_alert=True)
        return

    # مدیریت جابه‌جایی بین صفحات لیست کشورها (رفع باگ صفحه قبل / صفحه بعد)
    if data.startswith("c_page:"):
        _, mode, page_str = data.split(":")
        page = int(page_str)
        markup = build_country_keyboard(page, mode=mode, exclude_country=user_data.get("country"))
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
        except Exception:
            try:
                bot.send_message(
                    call.message.chat.id,
                    "🌍 لیست کشورها به‌روزرسانی شد:",
                    reply_markup=markup
                )
            except Exception:
                pass
        bot.answer_callback_query(call.id)
        return

    if data.startswith("c_sel:"):
        _, mode, idx_str = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]

        if mode == "claim":
            with db_lock:
                # بررسی اینکه کاربر هم‌اکنون کشوری در اختیار دارد یا خیر
                if user_data["country"] is not None:
                    bot.answer_callback_query(call.id, "❌ شما هم‌اکنون یک کشور دارید!", show_alert=True)
                    return

                c_info = db["countries"][c_name]
                # اطمینان از اینکه این کشور قبلاً توسط هیچ بازیکن دیگری ثبت نشده است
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

            # نمایش نام و شناسه مالک کشور در صورت داشتن بازیکن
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

    if data.startswith("atk_w:"):
        _, idx_str, w_key = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]
        w_info = WEAPONS[w_key]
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

            # با خروج تمام تجهیزات از بین می‌رود
            user_data["country"] = None
            user_data["inventory"] = {w_key: 0 for w_key in WEAPONS}

            log_entry = (
                f"🏳️ **تسلیم و سقوط دولت!**\n"
                f"فرمانده `{user_data['custom_id']}` از حکومت **{c_name}** کناره‌گیری کرد و تمام تجهیزاتش نابود شد.\n"
                f"🕒 زمان: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC"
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

# ==============================================================================
# ۹. مدیریت پیام‌های متنی و دکمه‌های منوی اصلی
# ==============================================================================
@bot.message_handler(func=lambda message: True)
def handle_text_messages(message):
    tg_id = message.from_user.id
    uid = str(tg_id)
    text = (message.text or "").strip()
    user_data, _ = ensure_user(message.from_user)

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
                available = user_data["inventory"].get(w_key, 0)
                if count > available:
                    bot.send_message(
                        message.chat.id,
                        f"❌ شما فقط **{available}** عدد از این سلاح دارید! عدد کمتری وارد کنید:",
                        parse_mode="Markdown",
                        reply_markup=get_back_menu()
                    )
                    return

                c_info = db["countries"][target_c]
                if c_info["destroyed"]:
                    user_states.pop(tg_id, None)
                    bot.send_message(message.chat.id, "❌ این کشور هم‌اکنون نابود شده است!", reply_markup=get_main_menu())
                    return

                user_data["inventory"][w_key] -= count

                raw_damage = count * w_info["damage"]
                actual_damage = min(c_info["pop"], raw_damage)
                c_info["pop"] -= actual_damage
                user_data["total_damage"] += actual_damage

                # بررسی سقف روزانه دریافت غنیمت سکه (حداکثر ۳۰ بار در روز)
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
                    rand_w_key = random.choice(["w1", "w2", "w3", "w4", "w5"])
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

                    # جایزه فتح کشور: قوی‌ترین سلاح فعلی (w10)
                    user_data["inventory"]["w10"] = user_data["inventory"].get("w10", 0) + 10
                    destroyed_msg = (
                        f"\n\n💥☠️ **کشور {target_c} به طور کامل نابود شد و از نقشه محو گردید!**\n"
                        f"🏆 **جایزه فتح:** **۱۰ عدد {WEAPONS['w10']['name']}** به زرادخانه شما اضافه شد!"
                    )

                    if defender_uid and defender_uid in db["users"]:
                        db["users"][defender_uid]["country"] = None
                        db["users"][defender_uid]["inventory"] = {k: 0 for k in WEAPONS}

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
                    f"🕒 {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC"
                )
                db["war_logs"].insert(0, war_report)
                db["war_logs"] = db["war_logs"][:30]
                all_player_ids = [uid_str for uid_str in db["users"].keys() if uid_str != uid]
                trigger_save()

            def broadcast_war_report(targets, report_msg, exclude_defender_id):
                """ارسال گزارش حمله به تمام بازیکنان در پس‌زمینه"""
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
                        f"👥 جمعیت باقی‌مانده: **{format_num(c_info['pop'])}** نفر"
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
                # محدودیت زمانی صدور بیانیه برداشته شده است
                user_data["coins"] += STATEMENT_REWARD_COINS
                c_title = user_data["country"] if user_data["country"] else f"فرمانده {user_data['name']}"

                statement_log = (
                    f"📢 **بیانیه رسمی از سوی {c_title}** (`{user_data['custom_id']}`):\n"
                    f"«{text}»\n"
                    f"🕒 {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC"
                )
                db["war_logs"].insert(0, statement_log)
                db["war_logs"] = db["war_logs"][:30]
                recipient_ids = [uid_str for uid_str in db["users"].keys() if uid_str != uid]
                trigger_save()

            def broadcast_statement(targets, msg_text):
                """ارسال همگانی بیانیه در پس‌زمینه تا سرعت پاسخ‌گویی ربات حفظ شود"""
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

            if rem_limit <= 0:
                user_states.pop(tg_id, None)
                bot.send_message(
                    message.chat.id,
                    f"❌ سقف انتقال روزانه **{w_info['name']}** ({w_info['daily_limit']} عدد) پر شده است!",
                    parse_mode="Markdown",
                    reply_markup=get_main_menu()
                )
                return

            user_states[tg_id] = {"action": "tr_weapon_amount", "target_uid": target_uid, "weapon_key": w_key}
            bot.send_message(
                message.chat.id,
                f"👤 گیرنده: **{target_data['name']}** (`{target_data['custom_id']}`)\n"
                f"🚀 سلاح: **{w_info['name']}**\n"
                f"📦 موجودی شما: {user_data['inventory'].get(w_key, 0)} عدد\n"
                f"⚖️ سقف مجاز انتقال امروز: **{rem_limit}** عدد\n\n"
                f"🔢 تعداد سلاح برای انتقال را وارد کنید:",
                parse_mode="Markdown",
                reply_markup=get_back_menu()
            )
            return

        elif action == "tr_weapon_amount":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد صحیح و مثبت وارد کنید:", reply_markup=get_back_menu())
                return
            qty = int(text)
            target_uid = state["target_uid"]
            w_key = state["weapon_key"]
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

    if text == "🌍 کشورگیری":
        if user_data["country"] is not None:
            bot.send_message(
                message.chat.id,
                f"⚠️ شما هم‌اکنون حاکم کشور **{user_data['country']}** هستید!\n"
                f"طبق قوانین بازی، هر فرمانده همزمان فقط می‌تواند **یک کشور** داشته باشد و هر کشور فقط متعلق به **یک نفر** است.",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return
        markup = build_country_keyboard(0, mode="claim")
        bot.send_message(
            message.chat.id,
            "🌍 **لیست کشورهای آزاد جهان**\nکشور مورد نظر خود را برای تصرف انتخاب کنید (هر کشور فقط به یک بازیکن تعلق می‌گیرد):",
            parse_mode="Markdown",
            reply_markup=markup
        )
        return

    # برای تمامی دکمه‌های دیگر، داشتن کشور الزامی است
    if not requires_country(user_data):
        send_country_required_msg(message.chat.id)
        return

    if text == "🗺 کشورهای ثبت‌شده":
        claimed_lines = []
        for c_name in ALL_COUNTRIES:
            c_info = db["countries"].get(c_name, {})
            owner_uid = c_info.get("owner")
            if owner_uid and not c_info.get("destroyed"):
                claimed_lines.append(f"🏴 {c_name}")

        if not claimed_lines:
            bot.send_message(
                message.chat.id,
                "🗺 **وضعیت کشورهای ثبت‌شده**\n\nهنوز هیچ کشوری توسط بازیکنان ثبت نشده است؛ اولین نفر باشید و از بخش «🌍 کشورگیری» کشور خود را انتخاب کنید!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        header = f"🗺 **کشورهای ثبت‌شده در جهان ({len(claimed_lines)} کشور):**\n➖➖➖➖➖➖➖➖➖➖\n"
        chunk_size = 45
        for start_idx in range(0, len(claimed_lines), chunk_size):
            part = "\n".join(claimed_lines[start_idx:start_idx + chunk_size])
            msg_text = (header if start_idx == 0 else "") + part
            bot.send_message(message.chat.id, msg_text, parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "⚔️ حمله":
        if user_data["country"] is None:
            bot.send_message(
                message.chat.id,
                "❌ شما هنوز کشوری ندارید! ابتدا از بخش «🌍 کشورگیری» یک کشور انتخاب کنید.",
                reply_markup=get_main_menu()
            )
            return
        markup = build_country_keyboard(0, mode="attack", exclude_country=user_data["country"])
        bot.send_message(
            message.chat.id,
            "🎯 **اتاق جنگ**\nکشورهای دارای مالک را از لیست زیر انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "🏥 بازسازی کشور":
        c_name = user_data.get("country")
        c_info = db["countries"].get(c_name, {"pop": INITIAL_POPULATION, "destroyed": False})
        current_pop = c_info.get("pop", 0)
        missing_pop = max(0, INITIAL_POPULATION - current_pop)

        if missing_pop <= 0:
            bot.send_message(
                message.chat.id,
                f"✅ جمعیت کشور **{c_name}** کامل است ({format_num(current_pop)} نفر) و نیازی به بازسازی ندارد!",
                parse_mode="Markdown",
                reply_markup=get_main_menu()
            )
            return

        max_batches_by_pop = (missing_pop + REBUILD_POP_GAIN - 1) // REBUILD_POP_GAIN
        max_batches_by_coins = user_data["coins"] // REBUILD_COST_COINS
        max_possible = min(max_batches_by_pop, max_batches_by_coins)

        user_states[tg_id] = {"action": "rebuild_count"}
        bot.send_message(
            message.chat.id,
            f"🏥 **بخش بازسازی کشور ({c_name})**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"👥 جمعیت فعلی: **{format_num(current_pop)}** نفر\n"
            f"📉 کمبود تا ظرفیت کامل: **{format_num(missing_pop)}** نفر\n"
            f"⚖️ نرخ بازسازی: هر **{format_num(REBUILD_COST_COINS)} کوین** = **+{format_num(REBUILD_POP_GAIN)} نفر**\n"
            f"💰 موجودی شما: **{format_num(user_data['coins'])}** کوین\n"
            f"🔢 حداکثر بار قابل بازسازی الان: **{max_possible}** بار\n\n"
            f"چند بار بازسازی انجام شود؟ (عدد وارد کنید):",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )

    elif text == "👤 پروفایل کاربر":
        c_name = user_data["country"]
        pop_text = format_num(db["countries"][c_name]["pop"]) + " نفر" if c_name else "ندارد"
        inv_lines = []
        for w_key, w_info in WEAPONS.items():
            cnt = user_data["inventory"].get(w_key, 0)
            if cnt > 0:
                inv_lines.append(f"  • {w_info['name']}: **{cnt}** عدد")
        inv_str = "\n".join(inv_lines) if inv_lines else "  • انبار خالی است"

        profile_msg = (
            f"👤 **پروفایل فرمانده**\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🎖 نام: **{user_data['name']}**\n"
            f"🔑 شناسه اختصاصی: `{user_data['custom_id']}`\n"
            f"🏴 کشور تحت کنترل: **{c_name or 'انتخاب نشده'}**\n"
            f"👥 جمعیت کشور: **{pop_text}**\n"
            f"💰 موجودی کوین: **{format_num(user_data['coins'])}**\n"
            f"☠️ کشورهای نابودشده: **{user_data['kills']}**\n"
            f"💥 مجموع تلفات واردشده: **{format_num(user_data['total_damage'])}** نفر\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"📦 **زرادخانه شخصی:**\n{inv_str}"
        )
        bot.send_message(message.chat.id, profile_msg, parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "🛒 خرید تجهیزات":
        markup = types.InlineKeyboardMarkup(row_width=1)
        for w_key, w_info in WEAPONS.items():
            btn_text = f"{w_info['name']} | 💰 {format_num(w_info['price'])} | 💥 {format_num(w_info['damage'])}"
            markup.add(types.InlineKeyboardButton(btn_text, callback_data=f"buy_w:{w_key}"))
        markup.add(types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main"))

        shop_msg = (
            f"🛒 **فروشگاه تسلیحات نظامی**\n"
            f"💰 موجودی فعلی شما: **{format_num(user_data['coins'])}** کوین\n\n"
            f"برای خرید، سلاح مورد نظر را انتخاب کنید:"
        )
        bot.send_message(message.chat.id, shop_msg, parse_mode="Markdown", reply_markup=markup)

    elif text == "📢 صدور بیانیه":
        user_states[tg_id] = {"action": "write_statement"}
        bot.send_message(
            message.chat.id,
            f"📢 **تریبون دیپلماسی جهانی**\n"
            f"متن بیانیه رسمی کشور خود را بنویسید و ارسال کنید.\n"
            f"💰 به ازای هر بیانیه، **{STATEMENT_REWARD_COINS} کوین** پاداش دریافت می‌کنید:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )

    elif text == "🏆 رتبه‌بندی":
        all_players = list(db["users"].values())
        top_players = sorted(
            all_players,
            key=lambda x: (x.get("kills", 0), x.get("total_damage", 0), x.get("coins", 0)),
            reverse=True
        )[:10]

        if not top_players:
            bot.send_message(message.chat.id, "هنوز بازیکنی ثبت نشده است.", reply_markup=get_main_menu())
            return

        medals = ["🥇", "🥈", "🥉"] + ["🎖"] * 7
        lines = ["🏆 **جدول برترین قدرت‌های جهان**\n➖➖➖➖➖➖➖➖➖➖"]
        for i, p in enumerate(top_players):
            c_str = p["country"] if p["country"] else "بدون کشور"
            lines.append(
                f"{medals[i]} **{p['name']}** (`{p['custom_id']}`) - {c_str}\n"
                f"   ☠️ فتح: {p.get('kills', 0)} | 💥 آسیب: {format_num(p.get('total_damage', 0))} | 💰 {format_num(p.get('coins', 0))}"
            )
        bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "🎁 پاداش روزانه":
        today = get_today_str()
        with db_lock:
            if user_data.get("last_daily") == today:
                bot.send_message(
                    message.chat.id,
                    "⏳ شما پاداش روزانه امروز خود را دریافت کرده‌اید!\nفردا دوباره سر بزنید.",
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
        logs = db.get("war_logs", [])[:10]
        if not logs:
            bot.send_message(message.chat.id, "🕊 هنوز هیچ جنگ یا بیانیه‌ای در جهان ثبت نشده است.", reply_markup=get_main_menu())
            return
        full_log = "📰 **آخرین رویدادها و گزارش‌های جنگی جهان:**\n\n" + "\n➖➖➖➖➖➖➖➖➖➖\n".join(logs)
        bot.send_message(message.chat.id, full_log, parse_mode="Markdown", reply_markup=get_main_menu())

    elif text == "🎟 کد جایزه":
        user_states[tg_id] = {"action": "enter_promo"}
        bot.send_message(
            message.chat.id,
            "🎟 لطفاً **کد جایزه** خود را وارد کنید:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )

    elif text == "🤝 انتقال سکه و سلاح":
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("💰 انتقال سکه", callback_data="tr_coins"),
            types.InlineKeyboardButton("🚀 انتقال سلاح", callback_data="tr_weapons"),
            types.InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="back_main")
        )
        bot.send_message(
            message.chat.id,
            f"🤝 **بخش تجارت و اتحاد نظامی**\n"
            f"⚖️ سقف انتقال سکه روزانه: **{format_num(DAILY_COIN_TRANSFER_LIMIT)}** کوین\n"
            f"⚖️ سقف انتقال سلاح بر اساس قدرت سلاح محدود است.\n\n"
            f"نوع انتقال را انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=markup
        )

    elif text == "🏳️ خروج از کشور / تسلیم":
        if user_data["country"] is None:
            bot.send_message(message.chat.id, "❌ شما در حال حاضر کشوری ندارید که از آن خارج شوید!", reply_markup=get_main_menu())
            return
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("✅ بله، تسلیم می‌شوم", callback_data="confirm_surrender"),
            types.InlineKeyboardButton("🔙 انصراف و بازگشت", callback_data="back_main")
        )
        bot.send_message(
            message.chat.id,
            f"⚠️ **هشدار جدی فرمانده!**\n\n"
            f"آیا مطمئن هستید که می‌خواهید از کشور **{user_data['country']}** خارج شوید و تسلیم شوید؟\n"
            f"💥 **توجه:** در صورت تایید، کشور شما آزاد می‌شود و **تمامی تجهیزات نظامی شما به طور کامل نابود خواهند شد!**",
            parse_mode="Markdown",
            reply_markup=markup
        )

    else:
        bot.send_message(message.chat.id, "👇 لطفاً از دکمه‌های منوی زیر استفاده کنید:", reply_markup=get_main_menu())

# ==============================================================================
# ۱۰. وب‌سرور Flask و اجرای ربات
# ==============================================================================
@app.route('/')
def index():
    return "World War Strategy Bot is Running!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    load_db_from_github()
    threading.Thread(target=background_sync_worker, daemon=True).start()
    threading.Thread(target=run_flask, daemon=True).start()
    print("🚀 ربات بازی جنگ جهانی با موفقیت روشن شد!")

    # پاک‌سازی احتمالی Webhook قبلی تا تداخلی با getUpdates ایجاد نشود
    try:
        bot.remove_webhook()
    except Exception:
        pass

    # حلقه مقاوم در برابر خطای 409 (تداخل موقت نمونه قبلی هنگام ری‌دیپلوی)
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
        except Exception as err:
            err_str = str(err)
            if "409" in err_str or "Conflict" in err_str:
                print("⚠️ تداخل موقت 409 با نمونه قبلی ربات؛ ۱۵ ثانیه صبر و تلاش مجدد...")
                time.sleep(15)
            else:
                print(f"⚠️ خطای موقت در Polling: {err}؛ تلاش مجدد پس از ۵ ثانیه...")
                time.sleep(5)
