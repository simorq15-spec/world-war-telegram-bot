import os
import json
import time
import base64
import random
import threading
import re
from datetime import datetime, timedelta
import requests
from flask import Flask
import telebot
from telebot import types

# ==============================================================================
# ۱. تنظیمات و متغیرهای محیطی (Render Environment Variables)
# ==============================================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "123456789"))
ADMIN_IDS = [ADMIN_ID]
extra_admins = os.environ.get("EXTRA_ADMIN_IDS", "")
if extra_admins:
    for aid in extra_admins.split(","):
        aid = aid.strip()
        if aid.isdigit() and int(aid) not in ADMIN_IDS:
            ADMIN_IDS.append(int(aid))

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "")  # فرمت: username/repo_name
GITHUB_FILE_PATH = os.environ.get("GITHUB_FILE_PATH", "database.json")
LOCAL_BACKUP_PATH = "local_backup_db.json"

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

db_lock = threading.Lock()
user_states = {}

# ==============================================================================
# ۲. لیست کامل کشورها و حکومت‌ها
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
    "🇮🇹 ایتالیا", "🇪🇸 اسپانیا", "🇨🇦 کانادا", "🇲🇽 مکزیک", "🇧🇷 برزیل",
    "🇦🇷 آرژانتین", "🇨🇴 کلمبیا", "🇨🇱 شیلی", "🇵🇪 پرو", "🇻🇪 ونزوئلا",
    "🇪🇨 اکوادور", "🇧🇴 بولیوی", "🇵🇾 پاراگوئه", "🇺🇾 اروگوئه", "🇨🇺 کوبا",
    "🇳🇬 نیجریه", "🇪🇹 اتیوپی", "🇿🇦 آفریقای جنوبی", "🇰🇪 کنیا", "🇸🇩 سودان",
    "🇩🇿 الجزایر", "🇲🇦 مراکش", "🇦🇺 استرالیا", "🇳🇿 نیوزیلند"
]

# ==============================================================================
# ۳. تسلیحات و موشک‌ها (w1 تا w10 و ir1 تا ir6)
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
    "ir1": {"name": "🇮🇷🚀 موشک بالستیک فاتح-۱۱۰ / ذوالفقار", "price": 1950, "damage": 12200, "daily_limit": 8},
    "ir2": {"name": "🇮🇷🚀 موشک بالستیک قدر و عماد", "price": 3600, "damage": 23500, "daily_limit": 5},
    "ir3": {"name": "🇮🇷🚀 موشک بالستیک نقطه‌زن حاج‌قاسم", "price": 5100, "damage": 33000, "daily_limit": 3},
    "ir4": {"name": "🇮🇷🚀 موشک بالستیک سجیل دو‌مرحله‌ای", "price": 6600, "damage": 42000, "daily_limit": 2},
    "ir5": {"name": "🇮🇷⚡ موشک هایپرسونیک فتاح", "price": 7900, "damage": 51000, "daily_limit": 2},
    "ir6": {"name": "🇮🇷🚀 موشک راهبردی خرمشهر-۴ (خیبر)", "price": 9200, "damage": 59500, "daily_limit": 1},
}

INITIAL_POPULATION = 4000000
INITIAL_COINS = 1000
DAILY_REWARD_COINS = 90
STATEMENT_REWARD_COINS = 25
STATEMENT_COOLDOWN = 300
DAILY_COIN_TRANSFER_LIMIT = 5000

# ==============================================================================
# ۴. دیتابیس ابری متصل به GitHub با بکاپ ۵ دقیقه‌ای و [skip ci]
# ==============================================================================
db = {
    "users": {},
    "countries": {},
    "war_logs": [],
    "promo_codes": {},
    "shop_packages": {},
    "pending_orders": {},
    "banned_users": {},
    "next_uid": 1001,
    "next_pkg_id": 1,
    "next_order_id": 1
}

github_file_sha = None
save_pending = False

def get_iran_now():
    return datetime.utcnow() + timedelta(hours=3, minutes=30)

def get_today_str():
    return get_iran_now().strftime("%Y-%m-%d")

def format_num(n):
    return f"{int(n):,}"

def get_weapons_code_list():
    lines = ["📋 **لیست کامل کد سلاح‌ها و موشک‌ها:**\n"]
    for k, v in WEAPONS.items():
        lines.append(f"• `{k}` : {v['name']} (قیمت: {format_num(v['price'])})")
    return "\n".join(lines)

def init_default_countries():
    for c in ALL_COUNTRIES:
        if c not in db["countries"]:
            db["countries"][c] = {
                "owner": None,
                "pop": INITIAL_POPULATION,
                "destroyed": False
            }

def save_local_backup():
    try:
        with db_lock:
            json_str = json.dumps(db, ensure_ascii=False, indent=2)
        with open(LOCAL_BACKUP_PATH, "w", encoding="utf-8") as f:
            f.write(json_str)
    except Exception as e:
        print(f"⚠️ خطا در ذخیره بکاپ محلی: {e}")

def load_local_backup():
    global db
    try:
        if os.path.exists(LOCAL_BACKUP_PATH):
            with open(LOCAL_BACKUP_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            db.update(loaded)
            init_default_countries()
            print("✅ دیتابیس از بکاپ محلی بارگذاری شد.")
            return True
    except Exception as e:
        print(f"⚠️ خطا در خواندن بکاپ محلی: {e}")
    return False

def load_db_from_github():
    global db, github_file_sha
    if not GITHUB_TOKEN or not GITHUB_REPO:
        print("⚠️ توکن گیت‌هاب تنظیم نشده است.")
        if not load_local_backup():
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
            if not load_local_backup():
                init_default_countries()
    except Exception as e:
        print(f"❌ خطا در اتصال به GitHub: {e}")
        if not load_local_backup():
            init_default_countries()

def push_db_to_github():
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
    # عبارت [skip ci] مانع از ری‌دیپلوی مجدد Render هنگام بکاپ دیتابیس می‌شود
    payload = {
        "message": f"Auto-backup game state at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} [skip ci]",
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
                    print("☁️ دیتابیس پس از رفع تداخل در GitHub ذخیره شد.")
    except Exception as e:
        print(f"❌ خطا در ذخیره در GitHub: {e}")

def trigger_save():
    global save_pending
    save_pending = True
    save_local_backup()

def background_sync_worker():
    global save_pending
    while True:
        # بکاپ هر ۵ دقیقه (۳۰۰ ثانیه)
        time.sleep(300)
        if save_pending:
            save_pending = False
            push_db_to_github()

# ==============================================================================
# ۵. توابع کمکی مدیریت کاربران و منوها
# ==============================================================================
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
                "is_plus": False,
                "last_daily": "",
                "last_statement_ts": 0,
                "daily_transfers": {
                    "date": get_today_str(),
                    "coins": 0,
                    "weapons": {w_key: 0 for w_key in WEAPONS}
                }
            }
            trigger_save()
            return db["users"][uid], True
        else:
            if tg_user.first_name:
                db["users"][uid]["name"] = tg_user.first_name
            for w_key in WEAPONS:
                db["users"][uid].setdefault("inventory", {}).setdefault(w_key, 0)
            db["users"][uid].setdefault("is_plus", False)
            return db["users"][uid], False

def find_user_by_identifier(identifier):
    raw = str(identifier).strip()
    if raw in db["users"]:
        return raw, db["users"][raw]
    up = raw.upper()
    if not up.startswith("USR-"):
        up = f"USR-{up}"
    for uid, udata in db["users"].items():
        if udata.get("custom_id", "").upper() == up:
            return uid, udata
    return None, None

def is_user_banned(uid_str):
    ban_info = db.get("banned_users", {}).get(str(uid_str))
    if not ban_info:
        return False, None
    until = ban_info.get("until")
    if until is None:
        return True, ban_info
    if time.time() < until:
        return True, ban_info
    with db_lock:
        db["banned_users"].pop(str(uid_str), None)
        trigger_save()
    return False, None

def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🌍 کشورگیری"),
        types.KeyboardButton("🗺 کشورهای ثبت‌شده"),
        types.KeyboardButton("⚔️ حمله"),
        types.KeyboardButton("👤 پروفایل کاربر"),
        types.KeyboardButton("🛒 خرید تجهیزات"),
        types.KeyboardButton("💎 فروشگاه پکیج‌ها"),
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

def get_admin_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📋 لیست کد سلاح‌ها", callback_data="adm_weapons_list"),
        types.InlineKeyboardButton("🎟 ساخت کد جایزه", callback_data="adm_btn_newcode"),
        types.InlineKeyboardButton("📦 ساخت پکیج فروشگاهی", callback_data="adm_btn_newpkg"),
        types.InlineKeyboardButton("🗑 حذف پکیج فروشگاهی", callback_data="adm_btn_delpkg"),
        types.InlineKeyboardButton("🚀 دادن موشک/سلاح", callback_data="adm_btn_givem"),
        types.InlineKeyboardButton("🗑 حذف سلاح کاربر", callback_data="adm_btn_remsw"),
        types.InlineKeyboardButton("💰 دادن سکه", callback_data="adm_btn_givec"),
        types.InlineKeyboardButton("➖ حذف/کسر سکه", callback_data="adm_btn_remc"),
        types.InlineKeyboardButton("📢 پیام همگانی", callback_data="adm_btn_msg"),
        types.InlineKeyboardButton("🚫 بن / رفع بن", callback_data="adm_btn_ban"),
        types.InlineKeyboardButton("☁️ بکاپ فوری گیت‌هاب", callback_data="adm_btn_backup")
    )
    return markup

def build_country_keyboard(page, mode="claim", exclude_country=None):
    filtered = []
    for c_name in ALL_COUNTRIES:
        c_info = db["countries"].get(c_name, {"owner": None, "pop": INITIAL_POPULATION, "destroyed": False})
        if mode == "claim":
            if c_info["owner"] is None and not c_info["destroyed"]:
                filtered.append(c_name)
        elif mode == "attack":
            if not c_info["destroyed"] and c_name != exclude_country and c_info["owner"] is not None:
                filtered.append((c_name, f"🎯 {c_name} ({c_info['pop'] // 1000}K)"))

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
        nav.append(types.InlineKeyboardButton("⬅️ قبل", callback_data=f"c_page:{mode}:{page - 1}"))
    nav.append(types.InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(types.InlineKeyboardButton("بعد ➡️", callback_data=f"c_page:{mode}:{page + 1}"))
    markup.add(*nav)
    markup.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
    return markup

# ==============================================================================
# ۶. دستورات /start و /admin
# ==============================================================================
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_states.pop(message.from_user.id, None)
    user_data, is_new = ensure_user(message.from_user)
    if is_new:
        for aid in ADMIN_IDS:
            try:
                bot.send_message(
                    aid,
                    f"🆕 **بازیکن جدید!**\n👤 نام: {user_data['name']}\n🆔 شناسه: `{user_data['custom_id']}`\n🔢 آیدی: `{message.from_user.id}`",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
    plus_badge = " ➕" if user_data.get("is_plus") else ""
    c_status = user_data["country"] if user_data["country"] else "❌ هنوز کشوری انتخاب نکرده‌اید"
    bot.send_message(
        message.chat.id,
        f"🎖 سلام **{user_data['name']}{plus_badge}** به بازی **نبرد جهانی** خوش آمدید!\n\n"
        f"🔑 شناسه اختصاصی: `{user_data['custom_id']}`\n"
        f"🏴 کشور: {c_status}\n"
        f"💰 موجودی: {format_num(user_data['coins'])} کوین",
        parse_mode="Markdown",
        reply_markup=get_main_menu()
    )

@bot.message_handler(commands=['admin'])
def handle_admin_panel(message):
    if message.from_user.id not in ADMIN_IDS:
        return
    bot.send_message(
        message.chat.id,
        "⚙️ **پنل مدیریت ربات جنگ جهانی**\nگزینه مورد نظر را انتخاب کنید:",
        parse_mode="Markdown",
        reply_markup=get_admin_menu()
    )

# ==============================================================================
# ۷. دریافت رسید تصویری/فایلی برای خرید پکیج
# ==============================================================================
@bot.message_handler(content_types=['photo', 'document'])
def handle_receipt_media(message):
    tg_id = message.from_user.id
    state = user_states.get(tg_id)
    if not state or state.get("action") != "upload_receipt":
        return

    pkg_id = state["pkg_id"]
    pkg = db.get("shop_packages", {}).get(pkg_id)
    if not pkg:
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "❌ این پکیج دیگر موجود نیست.", reply_markup=get_main_menu())
        return

    user_data, _ = ensure_user(message.from_user)
    with db_lock:
        order_id = str(db.get("next_order_id", 1))
        db["next_order_id"] = db.get("next_order_id", 1) + 1
        db.setdefault("pending_orders", {})[order_id] = {
            "order_id": order_id,
            "user_id": str(tg_id),
            "pkg_id": pkg_id,
            "pkg_name": pkg["name"],
            "coins": pkg["coins"],
            "weapon": pkg.get("weapon"),
            "weapon_qty": pkg.get("weapon_qty", 0),
            "price": pkg["price"],
            "status": "pending"
        }
        trigger_save()

    caption = (
        f"🧾 **رسید جدید خرید پکیج (کد سفارش: #{order_id})**\n"
        f"👤 کاربر: {user_data['name']} (`{user_data['custom_id']}`)\n"
        f"📦 پکیج: **{pkg['name']}**\n"
        f"💵 مبلغ: {format_num(pkg['price'])} تومان"
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✅ تایید و واریز", callback_data=f"pay_ok:{order_id}"),
        types.InlineKeyboardButton("❌ رد رسید", callback_data=f"pay_no:{order_id}")
    )

    # ارسال فقط برای ادمین‌ها
    for aid in ADMIN_IDS:
        try:
            if message.content_type == 'photo':
                bot.send_photo(aid, message.photo[-1].file_id, caption=caption, parse_mode="Markdown", reply_markup=markup)
            else:
                bot.send_document(aid, message.document.file_id, caption=caption, parse_mode="Markdown", reply_markup=markup)
        except Exception as e:
            print(f"Error sending receipt to admin {aid}: {e}")

    user_states.pop(tg_id, None)
    bot.send_message(message.chat.id, f"✅ رسید شما با کد سفارش **#{order_id}** برای مدیریت ارسال شد و پس از بررسی تایید خواهد شد.", parse_mode="Markdown", reply_markup=get_main_menu())

# ==============================================================================
# ۸. مدیریت Callback دکمه‌های شیشه‌ای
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

    # --- تایید یا رد رسید پکیج (فقط ادمین و فقط یک‌بار) ---
    if data.startswith("pay_ok:") or data.startswith("pay_no:"):
        if call.from_user.id not in ADMIN_IDS:
            bot.answer_callback_query(call.id, "⛔ فقط ادمین اجازه بررسی رسید را دارد!", show_alert=True)
            return

        action_type, order_id = data.split(":")
        with db_lock:
            order = db.get("pending_orders", {}).get(order_id)
            if not order:
                bot.answer_callback_query(call.id, "❌ این سفارش یافت نشد.", show_alert=True)
                return
            if order["status"] != "pending":
                st_text = "تایید" if order["status"] == "approved" else "رد"
                bot.answer_callback_query(call.id, f"⚠️ این رسید قبلاً توسط ادمین دیگر {st_text} شده است!", show_alert=True)
                return

            target_uid = order["user_id"]
            if action_type == "pay_ok":
                order["status"] = "approved"
                target_user = db["users"].get(target_uid)
                if target_user:
                    target_user["coins"] += order["coins"]
                    target_user["is_plus"] = True
                    if order.get("weapon") and order.get("weapon_qty", 0) > 0:
                        wk = order["weapon"]
                        target_user["inventory"][wk] = target_user["inventory"].get(wk, 0) + order["weapon_qty"]
                trigger_save()
                result_txt = f"✅ سفارش #{order_id} توسط شما تایید و واریز شد."
                user_msg = f"🎉 خرید پکیج **{order['pkg_name']}** (سفارش #{order_id}) تایید شد!\n💰 +{format_num(order['coins'])} کوین\n➕ نشان پلاس روی پروفایل شما فعال شد."
            else:
                order["status"] = "rejected"
                trigger_save()
                result_txt = f"❌ سفارش #{order_id} رد شد."
                user_msg = f"❌ متأسفانه رسید سفارش **#{order_id}** ({order['pkg_name']}) تایید نشد."

        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass
        bot.answer_callback_query(call.id, result_txt, show_alert=True)
        try:
            bot.send_message(int(target_uid), user_msg, parse_mode="Markdown")
        except Exception:
            pass
        return

    # --- دکمه‌های پنل ادمین ---
    if data == "adm_weapons_list" and call.from_user.id in ADMIN_IDS:
        bot.send_message(call.message.chat.id, get_weapons_code_list(), parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_newpkg" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_pkg_name"}
        bot.send_message(call.message.chat.id, "📦 **ساخت پکیج فروشگاهی (مرحله ۱/۶)**\nنام پکیج را وارد کنید:", parse_mode="Markdown", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_delpkg" and call.from_user.id in ADMIN_IDS:
        pkgs = db.get("shop_packages", {})
        if not pkgs:
            bot.answer_callback_query(call.id, "❌ هیچ پکیجی ثبت نشده است!", show_alert=True)
            return
        markup = types.InlineKeyboardMarkup(row_width=1)
        for pid, pinfo in pkgs.items():
            markup.add(types.InlineKeyboardButton(f"🗑 حذف: {pinfo['name']} | کد: {pid} | {format_num(pinfo['price'])} ت", callback_data=f"adm_delpkg:{pid}"))
        bot.send_message(call.message.chat.id, "📦 پکیجی که می‌خواهید حذف شود را انتخاب کنید:", reply_markup=markup)
        bot.answer_callback_query(call.id)
        return

    if data.startswith("adm_delpkg:") and call.from_user.id in ADMIN_IDS:
        pid = data.split(":")[1]
        with db_lock:
            removed = db.get("shop_packages", {}).pop(pid, None)
            trigger_save()
        if removed:
            bot.answer_callback_query(call.id, f"✅ پکیج {removed['name']} حذف شد.", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "❌ پکیج یافت نشد.", show_alert=True)
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        return

    if data == "adm_btn_newcode" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_newcode"}
        bot.send_message(
            call.message.chat.id,
            f"🎟 فرمت کد جایزه را بفرستید:\n`نام_کد مقدار_کوین سقف_نفرات [کد_سلاح] [تعداد]`\n\n{get_weapons_code_list()}",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_givem" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_givem"}
        bot.send_message(
            call.message.chat.id,
            f"🚀 فرمت دادن سلاح را بفرستید:\n`شناسه_کاربر کد_سلاح تعداد`\nمثال: `USR-1001 ir5 2`\n\n{get_weapons_code_list()}",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_remsw" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_remsw_user"}
        bot.send_message(call.message.chat.id, "🗑 **حذف سلاح از کاربر**\nشناسه اختصاصی کاربر (مثلاً `USR-1001`) یا آیدی عددی او را وارد کنید:", parse_mode="Markdown", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data.startswith("adm_rmw:") and call.from_user.id in ADMIN_IDS:
        _, target_uid, w_key = data.split(":")
        with db_lock:
            tu = db["users"].get(target_uid)
            if tu:
                tu["inventory"][w_key] = 0
                trigger_save()
                bot.answer_callback_query(call.id, f"✅ موجودی {WEAPONS[w_key]['name']} صفر شد.", show_alert=True)
        return

    if data == "adm_btn_givec" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_givec"}
        bot.send_message(call.message.chat.id, "💰 فرمت دادن سکه:\n`شناسه_کاربر مقدار_کوین`\nمثال: `USR-1001 5000`", parse_mode="Markdown", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_remc" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_remc"}
        bot.send_message(call.message.chat.id, "➖ فرمت کسر/حذف سکه از کاربر:\n`شناسه_کاربر مقدار_کوین`\nمثال: `USR-1001 2000`", parse_mode="Markdown", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_msg" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_message"}
        bot.send_message(call.message.chat.id, "📢 متن پیام همگانی را وارد کنید:", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_ban" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_ban"}
        bot.send_message(call.message.chat.id, "🚫 فرمت بن: `USR-1001 perm` یا برای رفع بن: `unban USR-1001`", parse_mode="Markdown", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_backup" and call.from_user.id in ADMIN_IDS:
        push_db_to_github()
        bot.answer_callback_query(call.id, "☁️ بکاپ فوری به گیت‌هاب ارسال شد!", show_alert=True)
        return

    # --- خرید پکیج فروشگاهی توسط کاربر ---
    if data.startswith("buy_pkg:"):
        pid = data.split(":")[1]
        pkg = db.get("shop_packages", {}).get(pid)
        if not pkg:
            bot.answer_callback_query(call.id, "❌ این پکیج موجود نیست!", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "upload_receipt", "pkg_id": pid}
        bot.send_message(
            call.message.chat.id,
            f"💎 خرید پکیج: **{pkg['name']}**\n"
            f"💵 مبلغ قابل پرداخت: **{format_num(pkg['price'])}** تومان\n"
            f"💳 شماره کارت:\n`{pkg['card']}`\n\n"
            f"📸 پس از واریز، **عکس رسید** یا کد پیگیری را همینجا ارسال کنید:",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    # --- کشورگیری و حمله ---
    if data.startswith("c_page:"):
        _, mode, page_str = data.split(":")
        markup = build_country_keyboard(int(page_str), mode=mode, exclude_country=user_data["country"])
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
        bot.answer_callback_query(call.id)
        return

    if data.startswith("c_sel:"):
        _, mode, idx_str = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]
        if mode == "claim":
            with db_lock:
                if user_data["country"]:
                    bot.answer_callback_query(call.id, "❌ شما هم‌اکنون کشور دارید!", show_alert=True)
                    return
                if db["countries"][c_name]["owner"] or db["countries"][c_name]["destroyed"]:
                    bot.answer_callback_query(call.id, "❌ این کشور در دسترس نیست!", show_alert=True)
                    return
                db["countries"][c_name]["owner"] = uid
                user_data["country"] = c_name
                trigger_save()
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.send_message(call.message.chat.id, f"🎉 تبریک! شما حاکم **{c_name}** شدید!", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        elif mode == "attack":
            if not user_data["country"]:
                bot.answer_callback_query(call.id, "❌ ابتدا کشور بگیرید!", show_alert=True)
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            has_w = False
            for wk, wi in WEAPONS.items():
                cnt = user_data["inventory"].get(wk, 0)
                if cnt > 0:
                    has_w = True
                    markup.add(types.InlineKeyboardButton(f"{wi['name']} | موجودی: {cnt}", callback_data=f"atk_w:{idx_str}:{wk}"))
            if not has_w:
                bot.answer_callback_query(call.id, "❌ انبار سلاح شما خالی است!", show_alert=True)
                return
            markup.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="back_main"))
            bot.edit_message_text(
                f"🎯 هدف: **{c_name}**\nسلاح مورد نظر را انتخاب کنید:",
                call.message.chat.id, call.message.message_id,
                parse_mode="Markdown", reply_markup=markup
            )
            return

    if data.startswith("atk_w:"):
        _, idx_str, wk = data.split(":")
        c_name = ALL_COUNTRIES[int(idx_str)]
        user_states[call.from_user.id] = {"action": "attack_count", "target_country": c_name, "weapon_key": wk}
        bot.send_message(
            call.message.chat.id,
            f"⚔️ شلیک به **{c_name}** با **{WEAPONS[wk]['name']}**\nموجودی: {user_data['inventory'].get(wk, 0)}\nتعداد شلیک را وارد کنید:",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data.startswith("buy_w:"):
        wk = data.split(":")[1]
        wi = WEAPONS[wk]
        max_buy = user_data["coins"] // wi["price"]
        if max_buy <= 0:
            bot.answer_callback_query(call.id, f"❌ سکه کافی ندارید! قیمت: {format_num(wi['price'])}", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "buy_count", "weapon_key": wk}
        bot.send_message(
            call.message.chat.id,
            f"🛒 خرید **{wi['name']}**\nقیمت: {format_num(wi['price'])} کوین\nتعداد مورد نظر را وارد کنید (حداکثر {max_buy}):",
            parse_mode="Markdown", reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

# ==============================================================================
# ۹. مدیریت پیام‌های متنی و منوی اصلی
# ==============================================================================
@bot.message_handler(func=lambda message: True)
def handle_text_messages(message):
    tg_id = message.from_user.id
    uid = str(tg_id)
    text = (message.text or "").strip()
    user_data, _ = ensure_user(message.from_user)

    banned, _ = is_user_banned(uid)
    if banned and tg_id not in ADMIN_IDS:
        bot.send_message(message.chat.id, "⛔ حساب شما مسدود است.")
        return

    if text == "🔙 بازگشت به منوی اصلی":
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "🏠 منوی اصلی:", reply_markup=get_main_menu())
        return

    # --- پردازش مراحل (States) ---
    if tg_id in user_states:
        state = user_states[tg_id]
        action = state.get("action")

        # مراحل ۱ تا ۶ ساخت پکیج فروشگاهی
        if action == "adm_pkg_name" and tg_id in ADMIN_IDS:
            state["name"] = text
            state["action"] = "adm_pkg_coins"
            bot.send_message(message.chat.id, "💰 **(مرحله ۲/۶)** مقدار کوین پکیج را به عدد وارد کنید:", parse_mode="Markdown")
            return

        if action == "adm_pkg_coins" and tg_id in ADMIN_IDS:
            if not text.isdigit():
                bot.send_message(message.chat.id, "❌ لطفاً یک عدد وارد کنید:")
                return
            state["coins"] = int(text)
            state["action"] = "adm_pkg_weapon"
            bot.send_message(
                message.chat.id,
                f"🚀 **(مرحله ۳/۶)** کد و تعداد سلاح هدیه را وارد کنید (مثلاً `ir5 2`) یا اگر بدون سلاح است `none` بفرستید:\n\n{get_weapons_code_list()}",
                parse_mode="Markdown"
            )
            return

        if action == "adm_pkg_weapon" and tg_id in ADMIN_IDS:
            if text.lower() == "none":
                state["weapon"] = None
                state["weapon_qty"] = 0
            else:
                parts = text.split()
                if len(parts) != 2 or parts[0].lower() not in WEAPONS or not parts[1].isdigit():
                    bot.send_message(message.chat.id, "❌ فرمت اشتباه است! مثال: `ir5 2` یا `none`", parse_mode="Markdown")
                    return
                state["weapon"] = parts[0].lower()
                state["weapon_qty"] = int(parts[1])
            state["action"] = "adm_pkg_price"
            bot.send_message(message.chat.id, "💵 **(مرحله ۴/۶)** مبلغ پکیج به تومان را به عدد وارد کنید:", parse_mode="Markdown")
            return

        if action == "adm_pkg_price" and tg_id in ADMIN_IDS:
            if not text.isdigit():
                bot.send_message(message.chat.id, "❌ لطفاً مبلغ را به عدد وارد کنید:")
                return
            state["price"] = int(text)
            state["action"] = "adm_pkg_desc"
            bot.send_message(message.chat.id, "📝 **(مرحله ۵/۶)** توضیحات پکیج را وارد کنید (می‌توانید از هر متنی استفاده کنید):")
            return

        if action == "adm_pkg_desc" and tg_id in ADMIN_IDS:
            state["desc"] = text
            state["action"] = "adm_pkg_card"
            try:
                bot.send_message(message.chat.id, "💳 (مرحله ۶/۶) شماره کارت برای واریز را وارد کنید:")
            except Exception as e:
                print(f"Error in adm_pkg_desc: {e}")
            return

        if action == "adm_pkg_card" and tg_id in ADMIN_IDS:
            with db_lock:
                pid = f"P{db.get('next_pkg_id', 1)}"
                db["next_pkg_id"] = db.get("next_pkg_id", 1) + 1
                db.setdefault("shop_packages", {})[pid] = {
                    "id": pid,
                    "name": state["name"],
                    "coins": state["coins"],
                    "weapon": state.get("weapon"),
                    "weapon_qty": state.get("weapon_qty", 0),
                    "price": state["price"],
                    "desc": state.get("desc", ""),
                    "card": text
                }
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ پکیج «{state['name']}» با کد {pid} با موفقیت در فروشگاه ثبت شد!", reply_markup=get_main_menu())
            return

        # سایر اکشن‌های ادمین
        if action == "adm_newcode" and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) < 3:
                bot.send_message(message.chat.id, "❌ فرمت: `کد کوین سقف [کد_سلاح] [تعداد]`", parse_mode="Markdown")
                return
            cname = parts[0].upper()
            coins = int(parts[1])
            max_u = int(parts[2])
            wk = parts[3].lower() if len(parts) >= 5 and parts[3].lower() in WEAPONS else None
            wq = int(parts[4]) if len(parts) >= 5 and parts[4].isdigit() else 0
            with db_lock:
                db["promo_codes"][cname] = {"coins": coins, "max_uses": max_u, "used_by": [], "weapon": wk, "weapon_qty": wq}
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ کد `{cname}` ساخته شد.", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "adm_givem" and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) != 3 or parts[1].lower() not in WEAPONS or not parts[2].isdigit():
                bot.send_message(message.chat.id, "❌ فرمت: `USR-1001 ir5 2`", parse_mode="Markdown")
                return
            tuid, tu = find_user_by_identifier(parts[0])
            if not tu:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return
            wk = parts[1].lower()
            qty = int(parts[2])
            with db_lock:
                tu["inventory"][wk] = tu["inventory"].get(wk, 0) + qty
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ {qty} عدد {WEAPONS[wk]['name']} به `{tu['custom_id']}` داده شد.", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "adm_remsw_user" and tg_id in ADMIN_IDS:
            tuid, tu = find_user_by_identifier(text)
            if not tu:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            has_any = False
            for wk, wi in WEAPONS.items():
                cnt = tu["inventory"].get(wk, 0)
                if cnt > 0:
                    has_any = True
                    markup.add(types.InlineKeyboardButton(f"🗑 صفر کردن {wi['name']} ({cnt})", callback_data=f"adm_rmw:{tuid}:{wk}"))
            user_states.pop(tg_id, None)
            if not has_any:
                bot.send_message(message.chat.id, "انبار این کاربر خالی است.", reply_markup=get_main_menu())
            else:
                bot.send_message(message.chat.id, f"سلاح‌های کاربر `{tu['custom_id']}`:", parse_mode="Markdown", reply_markup=markup)
            return

        if action in ("adm_givec", "adm_remc") and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) != 2 or not parts[1].isdigit():
                bot.send_message(message.chat.id, "❌ فرمت: `USR-1001 1000`", parse_mode="Markdown")
                return
            tuid, tu = find_user_by_identifier(parts[0])
            if not tu:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return
            amt = int(parts[1])
            with db_lock:
                if action == "adm_givec":
                    tu["coins"] += amt
                    msg = f"✅ +{format_num(amt)} کوین به `{tu['custom_id']}` اضافه شد."
                else:
                    tu["coins"] = max(0, tu["coins"] - amt)
                    msg = f"✅ -{format_num(amt)} کوین از `{tu['custom_id']}` کسر شد."
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, msg, parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "adm_message" and tg_id in ADMIN_IDS:
            sent = 0
            for u_str in list(db["users"].keys()):
                try:
                    bot.send_message(int(u_str), f"📢 **پیام فرماندهی کل:**\n\n{text}", parse_mode="Markdown")
                    sent += 1
                except Exception:
                    pass
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ پیام برای {sent} بازیکن ارسال شد.", reply_markup=get_main_menu())
            return

        if action == "adm_ban" and tg_id in ADMIN_IDS:
            parts = text.split()
            if parts[0].lower() == "unban" and len(parts) >= 2:
                tuid, _ = find_user_by_identifier(parts[1])
                if tuid:
                    with db_lock:
                        db["banned_users"].pop(tuid, None)
                        trigger_save()
                    bot.send_message(message.chat.id, "✅ رفع بن شد.", reply_markup=get_main_menu())
                user_states.pop(tg_id, None)
                return
            tuid, _ = find_user_by_identifier(parts[0])
            if tuid:
                with db_lock:
                    db.setdefault("banned_users", {})[tuid] = {"until": None}
                    trigger_save()
                bot.send_message(message.chat.id, "🚫 کاربر بن شد.", reply_markup=get_main_menu())
            user_states.pop(tg_id, None)
            return

        # اکشن‌های کاربری
        if action == "upload_receipt":
            pkg_id = state["pkg_id"]
            pkg = db.get("shop_packages", {}).get(pkg_id)
            if not pkg:
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, "❌ پکیج موجود نیست.", reply_markup=get_main_menu())
                return
            with db_lock:
                order_id = str(db.get("next_order_id", 1))
                db["next_order_id"] = db.get("next_order_id", 1) + 1
                db.setdefault("pending_orders", {})[order_id] = {
                    "order_id": order_id, "user_id": uid, "pkg_id": pkg_id,
                    "pkg_name": pkg["name"], "coins": pkg["coins"],
                    "weapon": pkg.get("weapon"), "weapon_qty": pkg.get("weapon_qty", 0),
                    "price": pkg["price"], "status": "pending"
                }
                trigger_save()
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("✅ تایید و واریز", callback_data=f"pay_ok:{order_id}"),
                types.InlineKeyboardButton("❌ رد رسید", callback_data=f"pay_no:{order_id}")
            )
            for aid in ADMIN_IDS:
                try:
                    bot.send_message(
                        aid,
                        f"🧾 **رسید متنی #{order_id}**\n👤 {user_data['name']} (`{user_data['custom_id']}`)\n📦 {pkg['name']}\n📝 متن: {text}",
                        parse_mode="Markdown", reply_markup=markup
                    )
                except Exception:
                    pass
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ رسید #{order_id} برای ادمین ارسال شد.", reply_markup=get_main_menu())
            return

        if action == "buy_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد معتبر وارد کنید:")
                return
            cnt = int(text)
            wk = state["weapon_key"]
            wi = WEAPONS[wk]
            cost = cnt * wi["price"]
            with db_lock:
                if user_data["coins"] < cost:
                    bot.send_message(message.chat.id, "❌ موجودی کافی نیست!")
                    return
                user_data["coins"] -= cost
                user_data["inventory"][wk] = user_data["inventory"].get(wk, 0) + cnt
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ {cnt} عدد **{wi['name']}** خریداری شد.", parse_mode="Markdown", reply_markup=get_main_menu())
            return

        if action == "attack_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد معتبر وارد کنید:")
                return
            cnt = int(text)
            wk = state["weapon_key"]
            tc = state["target_country"]
            wi = WEAPONS[wk]
            with db_lock:
                if user_data["inventory"].get(wk, 0) < cnt:
                    bot.send_message(message.chat.id, "❌ موجودی سلاح کافی نیست!")
                    return
                user_data["inventory"][wk] -= cnt
                ci = db["countries"][tc]
                dmg = min(ci["pop"], cnt * wi["damage"])
                ci["pop"] -= dmg
                user_data["total_damage"] += dmg
                loot = random.randint(40, 150) + (dmg // 400)
                user_data["coins"] += loot
                rep = f"⚔️ **{user_data['country']}** (`{user_data['custom_id']}`) به **{tc}** حمله کرد! تلفات: {format_num(dmg)}"
                if ci["pop"] <= 0:
                    ci["destroyed"] = True
                    ci["owner"] = None
                    user_data["kills"] += 1
                    rep += " | ☠️ نابودی کامل!"
                db["war_logs"].insert(0, rep)
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"🔥 حمله انجام شد!\n💀 تلفات: {format_num(dmg)}\n💰 غنیمت: +{format_num(loot)}", reply_markup=get_main_menu())
            return

        if action == "statement":
            now_ts = int(time.time())
            with db_lock:
                user_data["coins"] += STATEMENT_REWARD_COINS
                user_data["last_statement_ts"] = now_ts
                plus_badge = " ➕" if user_data.get("is_plus") else ""
                stmt = (
                    f"📢 **بیانیه رسمی**\n"
                    f"🏴 کشور: **{user_data['country'] or 'مستقل'}**{plus_badge}\n"
                    f"🆔 کد فرمانده: `{user_data['custom_id']}`\n"
                    f"➖➖➖➖➖➖➖➖\n"
                    f"{text}"
                )
                db["war_logs"].insert(0, stmt)
                db["war_logs"] = db["war_logs"][:30]
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ بیانیه شما منتشر شد! (+{STATEMENT_REWARD_COINS} کوین)", reply_markup=get_main_menu())
            return

        if action == "redeem_code":
            cname = text.upper()
            with db_lock:
                p = db.get("promo_codes", {}).get(cname)
                if not p or uid in p["used_by"] or len(p["used_by"]) >= p["max_uses"]:
                    bot.send_message(message.chat.id, "❌ کد نامعتبر، تکراری یا منقضی است.", reply_markup=get_main_menu())
                    user_states.pop(tg_id, None)
                    return
                p["used_by"].append(uid)
                user_data["coins"] += p["coins"]
                if p.get("weapon") and p.get("weapon_qty", 0) > 0:
                    wk = p["weapon"]
                    user_data["inventory"][wk] = user_data["inventory"].get(wk, 0) + p["weapon_qty"]
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"🎉 کد `{cname}` فعال شد! (+{format_num(p['coins'])} کوین)", parse_mode="Markdown", reply_markup=get_main_menu())
            return

    # --- دکمه‌های منوی اصلی ---
    if text == "🌍 کشورگیری":
        if user_data["country"]:
            bot.send_message(message.chat.id, f"شما هم‌اکنون حاکم **{user_data['country']}** هستید.", parse_mode="Markdown")
        else:
            bot.send_message(message.chat.id, "یک کشور آزاد انتخاب کنید:", reply_markup=build_country_keyboard(0, mode="claim"))

    elif text == "🗺 کشورهای ثبت‌شده":
        claimed = []
        for c, info in db.get("countries", {}).items():
            owner_uid = info.get("owner")
            if owner_uid and not info.get("destroyed"):
                owner_data = db.get("users", {}).get(str(owner_uid), {})
                owner_cid = owner_data.get("custom_id", "-")
                plus_badge = " ➕" if owner_data.get("is_plus") else ""
                claimed.append(f"• {c}{plus_badge} — `{owner_cid}`")
        bot.send_message(
            message.chat.id,
            "🗺 **کشورهای ثبت‌شده:**\n\n" + ("\n".join(claimed) if claimed else "هنوز کشوری ثبت نشده است."),
            parse_mode="Markdown"
        )

    elif text == "⚔️ حمله":
        if not user_data["country"]:
            bot.send_message(message.chat.id, "❌ ابتدا از بخش کشورگیری یک کشور انتخاب کنید.")
        else:
            bot.send_message(message.chat.id, "کشور هدف را انتخاب کنید:", reply_markup=build_country_keyboard(0, mode="attack", exclude_country=user_data["country"]))

    elif text == "👤 پروفایل کاربر":
        plus_badge = " ➕" if user_data.get("is_plus") else ""
        w_lines = [f"• {WEAPONS[k]['name']}: {v}" for k, v in user_data["inventory"].items() if v > 0]
        w_text = "\n".join(w_lines) if w_lines else "انبار خالی است."
        bot.send_message(
            message.chat.id,
            f"👤 **پروفایل فرمانده**\n"
            f"نام: **{user_data.get('name', 'فرمانده')}{plus_badge}**\n"
            f"🆔 شناسه: `{user_data['custom_id']}`\n"
            f"🏴 کشور: {user_data['country'] or 'ندارد'}\n"
            f"💰 کوین: {format_num(user_data['coins'])}\n"
            f"💥 کل آسیب: {format_num(user_data['total_damage'])}\n"
            f"🏆 فتح کشور: {user_data['kills']}\n\n"
            f"🚀 **زرادخانه:**\n{w_text}",
            parse_mode="Markdown"
        )

    elif text == "🛒 خرید تجهیزات":
        markup = types.InlineKeyboardMarkup(row_width=1)
        for wk, wi in WEAPONS.items():
            markup.add(types.InlineKeyboardButton(f"{wi['name']} | {format_num(wi['price'])} کوین", callback_data=f"buy_w:{wk}"))
        bot.send_message(message.chat.id, "🛒 سلاح مورد نظر برای خرید را انتخاب کنید:", reply_markup=markup)

    elif text == "💎 فروشگاه پکیج‌ها":
        pkgs = db.get("shop_packages", {})
        if not pkgs:
            bot.send_message(message.chat.id, "در حال حاضر پکیجی برای فروش ثبت نشده است.")
        else:
            markup = types.InlineKeyboardMarkup(row_width=1)
            lines = ["💎 **پکیج‌های ویژه فروشگاه:**\n"]
            for pid, p in pkgs.items():
                lines.append(f"• **{p['name']}** (`{pid}`) — {format_num(p['price'])} تومان\n  {p.get('desc', '')}")
                markup.add(types.InlineKeyboardButton(f"خرید {p['name']} ({format_num(p['price'])} ت)", callback_data=f"buy_pkg:{pid}"))
            bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown", reply_markup=markup)

    elif text == "📢 صدور بیانیه":
        rem = STATEMENT_COOLDOWN - (int(time.time()) - user_data.get("last_statement_ts", 0))
        if rem > 0:
            bot.send_message(message.chat.id, f"⏳ لطفاً {rem} ثانیه صبر کنید.")
        else:
            user_states[tg_id] = {"action": "statement"}
            bot.send_message(message.chat.id, "📢 متن بیانیه رسمی خود را ارسال کنید:", reply_markup=get_back_menu())

    elif text == "🎁 پاداش روزانه":
        today = get_today_str()
        if user_data.get("last_daily") == today:
            bot.send_message(message.chat.id, "✅ پاداش امروز را قبلاً دریافت کرده‌اید.")
        else:
            with db_lock:
                user_data["last_daily"] = today
                user_data["coins"] += DAILY_REWARD_COINS
                trigger_save()
            bot.send_message(message.chat.id, f"🎁 +{DAILY_REWARD_COINS} کوین پاداش روزانه دریافت کردید!")

    elif text == "📰 گزارش جنگ‌ها":
        logs = db.get("war_logs", [])[:10]
        bot.send_message(message.chat.id, "\n\n".join(logs) if logs else "هنوز گزارشی ثبت نشده است.", parse_mode="Markdown")

    elif text == "🎟 کد جایزه":
        user_states[tg_id] = {"action": "redeem_code"}
        bot.send_message(message.chat.id, "🎟 کد جایزه را وارد کنید:", reply_markup=get_back_menu())

    elif text == "🏆 رتبه‌بندی":
        top = sorted(db["users"].values(), key=lambda u: (u["kills"], u["total_damage"], u["coins"]), reverse=True)[:10]
        lines = ["🏆 **۱۰ فرمانده برتر:**\n"]
        for i, u in enumerate(top, 1):
            pb = " ➕" if u.get("is_plus") else ""
            lines.append(f"{i}. **{u['name']}{pb}** (`{u['custom_id']}`) | آسیب: {format_num(u['total_damage'])}")
        bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown")

# ==============================================================================
# ۱۰. وب‌سرور Flask و اجرای ربات
# ==============================================================================
@app.route("/")
def health_check():
    return "Bot is running!", 200

if __name__ == "__main__":
    load_db_from_github()
    threading.Thread(target=background_sync_worker, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=port), daemon=True).start()
    print("🤖 ربات در حال اجراست...")
    try:
        bot.remove_webhook()
        time.sleep(1)
    except Exception as e:
        print(f"⚠️ خطا در حذف webhook: {e}")
    bot.infinity_polling(skip_pending=True)
