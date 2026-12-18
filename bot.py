import os
import re
import json
import time
import base64
import threading
import requests
from datetime import datetime, timezone, timedelta
from flask import Flask
import telebot
from telebot import types

# ==================== تنظیمات و متغیرهای محیطی ====================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ADMIN_IDS = [
    int(x.strip()) for x in os.environ.get("ADMIN_ID", "").split(",")
    if x.strip().isdigit()
]
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "").strip()
GITHUB_FILE_PATH = os.environ.get("GITHUB_FILE_PATH", "database.json").strip()

IRAN_TZ = timezone(timedelta(hours=3, minutes=30))
LOCAL_BACKUP_PATH = "local_backup_db.json"

bot = telebot.TeleBot(BOT_TOKEN, threaded=True)
app = Flask(__name__)

db_lock = threading.Lock()
user_states = {}
github_sha = None
db_dirty = False

# ==================== دیتابیس پیش‌فرض ====================
def default_db():
    return {
        "users": {},
        "countries": {},
        "war_logs": [],
        "promo_codes": {},
        "banned_users": {},
        "packages": {},
        "pending_orders": {},
        "alliances": {},
        "un_resolutions": [],
        "next_uid": 1001,
        "next_pkg_id": 1,
        "next_order_id": 1,
    }

db = default_db()

# ==================== کاتالوگ تسلیحات ====================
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
    "ir4": {"name": "🇮🇷🚀 موشک بالستیک سجیل دومرحله‌ای", "price": 6600, "damage": 42000, "daily_limit": 2},
    "ir5": {"name": "🇮🇷⚡ موشک هایپرسونیک فتاح", "price": 7900, "damage": 51000, "daily_limit": 2},
    "ir6": {"name": "🇮🇷🚀 موشک راهبردی خرمشهر-۴ (خیبر)", "price": 9200, "damage": 59500, "daily_limit": 1},
}

DEFAULT_COUNTRIES = [
    "ایران", "آمریکا", "روسیه", "چین", "آلمان", "فرانسه", "بریتانیا", "ترکیه",
    "عربستان", "مصر", "هند", "پاکستان", "ژاپن", "کره جنوبی", "کره شمالی",
    "برزیل", "آرژانتین", "کانادا", "استرالیا", "ایتالیا", "اسپانیا", "اوکراین",
    "لهستان", "سوئد", "نروژ", "یونان", "عراق", "سوریه", "امارات", "قطر"
]

# ==================== توابع کمکی زمان و دیتابیس ====================
def iran_now():
    return datetime.now(IRAN_TZ)

def iran_today_str():
    return iran_now().strftime("%Y-%m-%d")

def save_local_backup():
    try:
        with open(LOCAL_BACKUP_PATH, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def trigger_save():
    global db_dirty
    db_dirty = True
    save_local_backup()

def load_db_from_github():
    global db, github_sha
    if not (GITHUB_TOKEN and GITHUB_REPO and GITHUB_FILE_PATH):
        if os.path.exists(LOCAL_BACKUP_PATH):
            try:
                with open(LOCAL_BACKUP_PATH, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    db = {**default_db(), **loaded}
                print("✅ دیتابیس از بکاپ محلی بارگذاری شد.")
            except Exception as e:
                print(f"⚠️ خطا در خواندن بکاپ محلی: {e}")
        return

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code == 200:
            payload = r.json()
            github_sha = payload.get("sha")
            content = base64.b64decode(payload["content"]).decode("utf-8")
            loaded = json.loads(content)
            db = {**default_db(), **loaded}
            save_local_backup()
            print("✅ دیتابیس با موفقیت از GitHub بارگذاری شد.")
        else:
            print(f"⚠️ خطا در دریافت دیتابیس از GitHub: {r.status_code}")
    except Exception as e:
        print(f"⚠️ خطا در اتصال به GitHub: {e}")
        if os.path.exists(LOCAL_BACKUP_PATH):
            try:
                with open(LOCAL_BACKUP_PATH, "r", encoding="utf-8") as f:
                    db = {**default_db(), **json.load(f)}
            except Exception:
                pass

def push_db_to_github():
    global github_sha, db_dirty
    if not (GITHUB_TOKEN and GITHUB_REPO and GITHUB_FILE_PATH):
        return
    with db_lock:
        raw = json.dumps(db, ensure_ascii=False, indent=2)
    encoded = base64.b64encode(raw.encode("utf-8")).decode("utf-8")
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    data = {
        "message": f"Auto backup database.json ({iran_now().strftime('%Y-%m-%d %H:%M')}) [skip ci]",
        "content": encoded,
    }
    if github_sha:
        data["sha"] = github_sha
    try:
        r = requests.put(url, headers=headers, json=data, timeout=20)
        if r.status_code in (200, 201):
            github_sha = r.json().get("content", {}).get("sha", github_sha)
            db_dirty = False
            print("☁️ دیتابیس در GitHub همگام‌سازی شد.")
        else:
            print(f"❌ خطا در ذخیره در GitHub: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"❌ خطای شبکه در ذخیره GitHub: {e}")

def background_sync_worker():
    while True:
        time.sleep(300)  # بکاپ هر ۵ دقیقه
        if db_dirty:
            push_db_to_github()

# ==================== توابع کاربران، بن و منوها ====================
def ensure_user(tg_user):
    uid = str(tg_user.id)
    with db_lock:
        created = False
        if uid not in db["users"]:
            custom_id = f"USR-{db.get('next_uid', 1001)}"
            db["next_uid"] = db.get("next_uid", 1001) + 1
            db["users"][uid] = {
                "custom_id": custom_id,
                "name": tg_user.first_name or "فرمانده",
                "coins": 500,
                "country": None,
                "weapons": {},
                "damage": 0,
                "conquests": 0,
                "has_plus": False,
                "last_daily": "",
                "last_attacked_at": 0,
            }
            created = True
            trigger_save()
        else:
            if not db["users"][uid].get("name") and tg_user.first_name:
                db["users"][uid]["name"] = tg_user.first_name
        return db["users"][uid], created

def find_user_by_identifier(ident):
    ident = str(ident).strip()
    if ident in db["users"]:
        return ident, db["users"][ident]
    for uid, u in db["users"].items():
        if str(u.get("custom_id", "")).lower() == ident.lower():
            return uid, u
    return None, None

def is_user_banned(uid):
    uid = str(uid)
    info = db.get("banned_users", {}).get(uid)
    if not info:
        return False, None
    until = info.get("until")
    if until and time.time() >= until:
        with db_lock:
            db.get("banned_users", {}).pop(uid, None)
            trigger_save()
        return False, None
    return True, info

def format_user_tag(u):
    plus = " ➕" if u.get("has_plus") else ""
    return f"{u.get('name', 'فرمانده')}{plus} ({u.get('custom_id', 'USR-?')})"

def add_war_log(text):
    with db_lock:
        stamp = iran_now().strftime("%H:%M")
        db.setdefault("war_logs", []).append(f"[{stamp}] {text}")
        if len(db["war_logs"]) > 40:
            db["war_logs"] = db["war_logs"][-40:]
        trigger_save()

def get_main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(
        types.KeyboardButton("🌍 کشورگیری"),
        types.KeyboardButton("🗺 کشورهای ثبت‌شده"),
        types.KeyboardButton("⚔️ حمله"),
        types.KeyboardButton("🛒 خرید تجهیزات"),
        types.KeyboardButton("👤 پروفایل کاربر"),
        types.KeyboardButton("💎 فروشگاه پکیج"),
        types.KeyboardButton("📢 صدور بیانیه"),
        types.KeyboardButton("🏆 رتبه‌بندی"),
        types.KeyboardButton("🎁 پاداش روزانه"),
        types.KeyboardButton("📰 گزارش جنگ‌ها"),
        types.KeyboardButton("🎟 کد جایزه"),
        types.KeyboardButton("💸 انتقال سکه و سلاح"),
        types.KeyboardButton("🏳️ خروج از کشور / تسلیم"),
    )
    return kb

def get_back_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton("🔙 بازگشت به منوی اصلی"))
    return kb

# ==================== دستورات اصلی ====================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    uid = str(message.from_user.id)
    u, _ = ensure_user(message.from_user)
    banned, ban_info = is_user_banned(uid)
    if banned and message.from_user.id not in ADMIN_IDS:
        reason = (ban_info or {}).get("reason", "تخلف از قوانین")
        bot.send_message(message.chat.id, f"⛔ حساب شما مسدود است.\n📝 دلیل: {reason}")
        return
    user_states.pop(message.from_user.id, None)
    bot.send_message(
        message.chat.id,
        f"👋 سلام {format_user_tag(u)}!\n"
        f"🌍 کشور شما: {u.get('country') or 'ثبت نشده'}\n"
        f"🕒 ساعت ایران: {iran_now().strftime('%H:%M')}\n\n"
        "از منوی زیر انتخاب کنید:",
        reply_markup=get_main_menu()
    )

@bot.message_handler(commands=["admin"])
def cmd_admin(message):
    if message.from_user.id not in ADMIN_IDS:
        return
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("➕ ساخت پکیج فروشگاهی", callback_data="adm_btn_newpkg"),
        types.InlineKeyboardButton("🗑 حذف پکیج فروشگاهی", callback_data="adm_btn_delpkg"),
        types.InlineKeyboardButton("🗑 حذف سلاح کاربر", callback_data="adm_btn_delwep"),
        types.InlineKeyboardButton("➖ حذف/کسر سکه", callback_data="adm_btn_remcoin"),
        types.InlineKeyboardButton("🚫 بن / رفع بن", callback_data="adm_btn_ban"),
        types.InlineKeyboardButton("🎟 ساخت کد جایزه", callback_data="adm_btn_newcode"),
        types.InlineKeyboardButton("💰 دادن سکه", callback_data="adm_btn_givec"),
        types.InlineKeyboardButton("🚀 دادن سلاح", callback_data="adm_btn_givem"),
        types.InlineKeyboardButton("📢 پیام همگانی / خصوصی", callback_data="adm_btn_msg"),
    )
    bot.send_message(message.chat.id, "🛠 پنل مدیریت ربات:", reply_markup=kb)

# ==================== مدیریت کال‌بک‌ها ====================
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    uid = str(call.from_user.id)
    user_data, _ = ensure_user(call.from_user)
    data = call.data

    banned, ban_info = is_user_banned(uid)
    if banned and call.from_user.id not in ADMIN_IDS:
        reason = (ban_info or {}).get("reason", "تخلف از قوانین")
        bot.answer_callback_query(call.id, f"⛔ حساب شما مسدود است.\nدلیل: {reason}", show_alert=True)
        return

    if data == "noop":
        bot.answer_callback_query(call.id)
        return

    # انتخاب کشور
    if data.startswith("pick_country:"):
        cname = data.split(":", 1)[1]
        if user_data.get("country"):
            bot.answer_callback_query(call.id, "شما قبلاً کشور انتخاب کرده‌اید.", show_alert=True)
            return
        with db_lock:
            if cname in db["countries"]:
                bot.answer_callback_query(call.id, "این کشور قبلاً گرفته شده!", show_alert=True)
                return
            db["countries"][cname] = {"owner": uid, "population": 1000000}
            user_data["country"] = cname
            trigger_save()
        bot.edit_message_text(f"✅ کشور **{cname}** با موفقیت به نام شما ثبت شد!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        add_war_log(f"🌍 {format_user_tag(user_data)} حکومت {cname} را به دست گرفت.")
        bot.answer_callback_query(call.id)
        return

    # خرید سلاح
    if data.startswith("buy_w:"):
        wcode = data.split(":", 1)[1]
        if wcode not in WEAPONS:
            bot.answer_callback_query(call.id, "سلاح نامعتبر است.", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "buy_count", "wcode": wcode}
        w = WEAPONS[wcode]
        bot.send_message(
            call.message.chat.id,
            f"🛒 خرید {w['name']}\nقیمت واحد: {w['price']:,} کوین\nموجودی شما: {user_data['coins']:,} کوین\nتعداد را وارد کنید:",
            reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    # حمله به کشور
    if data.startswith("atk_target:"):
        target_country = data.split(":", 1)[1]
        if not user_data.get("weapons"):
            bot.answer_callback_query(call.id, "شما هیچ سلاحی ندارید!", show_alert=True)
            return
        kb = types.InlineKeyboardMarkup(row_width=1)
        has_any = False
        for wc, cnt in user_data["weapons"].items():
            if cnt > 0 and wc in WEAPONS:
                has_any = True
                kb.add(types.InlineKeyboardButton(
                    f"{WEAPONS[wc]['name']} (موجودی: {cnt})",
                    callback_data=f"atk_w:{target_country}:{wc}"
                ))
        if not has_any:
            bot.answer_callback_query(call.id, "انبار سلاح شما خالی است!", show_alert=True)
            return
        bot.edit_message_text(f"🎯 هدف: {target_country}\nسلاح مورد نظر برای حمله را انتخاب کنید:", call.message.chat.id, call.message.message_id, reply_markup=kb)
        bot.answer_callback_query(call.id)
        return

    if data.startswith("atk_w:"):
        _, target_country, wcode = data.split(":", 2)
        user_states[call.from_user.id] = {"action": "attack_count", "target": target_country, "wcode": wcode}
        bot.send_message(
            call.message.chat.id,
            f"⚔️ شلیک {WEAPONS[wcode]['name']} به {target_country}\nچند عدد شلیک شود؟",
            reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    # خرید پکیج فروشگاهی
    if data.startswith("buy_pkg:"):
        pid = data.split(":", 1)[1]
        pkg = db.get("packages", {}).get(pid)
        if not pkg:
            bot.answer_callback_query(call.id, "این پکیج دیگر موجود نیست.", show_alert=True)
            return
        user_states[call.from_user.id] = {"action": "upload_receipt", "pkg_id": pid}
        bot.send_message(
            call.message.chat.id,
            f"💎 خرید پکیج: {pkg['name']} (کد: {pid})\n"
            f"💰 مبلغ: {pkg['price']}\n"
            f"💳 شماره کارت: {pkg['card']}\n"
            f"📝 توضیحات: {pkg['desc']}\n\n"
            "لطفاً عکس یا متن رسید پرداخت خود را ارسال کنید:",
            reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    # تایید یا رد رسید خرید توسط ادمین (یک‌بارمصرف)
    if data.startswith("pay_ok:") or data.startswith("pay_no:"):
        if call.from_user.id not in ADMIN_IDS:
            bot.answer_callback_query(call.id, "فقط ادمین دسترسی دارد.", show_alert=True)
            return
        action_type, oid = data.split(":", 1)
        order = db.get("pending_orders", {}).get(oid)
        if not order:
            bot.answer_callback_query(call.id, "سفارش یافت نشد.", show_alert=True)
            return
        if order.get("status") != "pending":
            bot.answer_callback_query(call.id, "⚠️ این رسید قبلاً بررسی شده است!", show_alert=True)
            return
        buyer_uid = str(order["buyer_uid"])
        buyer = db["users"].get(buyer_uid)
        pkg = db.get("packages", {}).get(order["pkg_id"])
        with db_lock:
            if action_type == "pay_ok":
                order["status"] = "approved"
                order["handled_by"] = call.from_user.id
                if buyer and pkg:
                    buyer["coins"] = buyer.get("coins", 0) + int(pkg.get("coins", 0))
                    buyer["has_plus"] = True
                    wcode = pkg.get("weapon_code")
                    wcnt = int(pkg.get("weapon_count", 0))
                    if wcode in WEAPONS and wcnt > 0:
                        buyer.setdefault("weapons", {})[wcode] = buyer["weapons"].get(wcode, 0) + wcnt
            else:
                order["status"] = "rejected"
                order["handled_by"] = call.from_user.id
            trigger_save()
        status_text = "✅ تایید و واریز شد" if action_type == "pay_ok" else "❌ رد شد"
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass
        bot.send_message(call.message.chat.id, f"سفارش #{oid} توسط شما: {status_text}")
        if buyer:
            try:
                bot.send_message(int(buyer_uid), f"📦 وضعیت سفارش پکیج #{oid}: {status_text}")
            except Exception:
                pass
        bot.answer_callback_query(call.id, status_text)
        return

    # دکمه‌های پنل ادمین
    if data == "adm_btn_ban" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_ban"}
        bot.send_message(
            call.message.chat.id,
            "🚫 مدیریت بن / رفع بن\n"
            "• بن دائمی: USR-1001 perm دلیل\n"
            "• بن موقت: USR-1001 30m دلیل (یا 2h یا 1d)\n"
            "• رفع بن: unban USR-1001",
            reply_markup=get_back_menu()
        )
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_newpkg" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_pkg_name", "pkg": {}}
        bot.send_message(call.message.chat.id, "1️⃣ نام پکیج را وارد کنید:", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_delpkg" and call.from_user.id in ADMIN_IDS:
        pkgs = db.get("packages", {})
        if not pkgs:
            bot.answer_callback_query(call.id, "هیچ پکیجی ثبت نشده است.", show_alert=True)
            return
        kb = types.InlineKeyboardMarkup(row_width=1)
        for pid, p in pkgs.items():
            kb.add(types.InlineKeyboardButton(f"🗑 {p['name']} | کد: {pid} | {p['price']}", callback_data=f"adm_delpkg:{pid}"))
        bot.send_message(call.message.chat.id, "برای حذف، روی پکیج مورد نظر بزنید:", reply_markup=kb)
        bot.answer_callback_query(call.id)
        return

    if data.startswith("adm_delpkg:") and call.from_user.id in ADMIN_IDS:
        pid = data.split(":", 1)[1]
        with db_lock:
            db.get("packages", {}).pop(pid, None)
            trigger_save()
        bot.answer_callback_query(call.id, f"پکیج {pid} حذف شد.")
        bot.edit_message_text(f"✅ پکیج با کد {pid} حذف شد.", call.message.chat.id, call.message.message_id)
        return

    if data == "adm_btn_delwep" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_delwep_uid"}
        bot.send_message(call.message.chat.id, "شناسه کاربر (مثلاً USR-1001) را وارد کنید:", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data.startswith("adm_dw:") and call.from_user.id in ADMIN_IDS:
        _, tuid, wcode = data.split(":", 2)
        tu = db["users"].get(tuid)
        if not tu:
            bot.answer_callback_query(call.id, "کاربر یافت نشد.", show_alert=True)
            return
        with db_lock:
            tu.get("weapons", {}).pop(wcode, None)
            trigger_save()
        bot.answer_callback_query(call.id, "سلاح حذف شد.")
        bot.send_message(call.message.chat.id, f"✅ سلاح {wcode} از انبار {tu['custom_id']} حذف شد.")
        return

    if data == "adm_btn_remcoin" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_remcoin"}
        bot.send_message(call.message.chat.id, "فرمت: USR-1001 500 (کسر سکه)", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_givec" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_givec"}
        bot.send_message(call.message.chat.id, "فرمت: USR-1001 500 (افزودن سکه)", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_givem" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_givem"}
        bot.send_message(call.message.chat.id, "فرمت: USR-1001 w1 5", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_newcode" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_newcode"}
        bot.send_message(call.message.chat.id, "فرمت: CODE 500 20 (یا CODE 500 20 w1 2)", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    if data == "adm_btn_msg" and call.from_user.id in ADMIN_IDS:
        user_states[call.from_user.id] = {"action": "adm_msg"}
        bot.send_message(call.message.chat.id, "فرمت: all متن پیام  یا  USR-1001 متن پیام", reply_markup=get_back_menu())
        bot.answer_callback_query(call.id)
        return

    bot.answer_callback_query(call.id)

# ==================== دریافت رسید تصویری ====================
@bot.message_handler(content_types=["photo"])
def handle_receipt_photo(message):
    tg_id = message.from_user.id
    state = user_states.get(tg_id)
    if not state or state.get("action") != "upload_receipt":
        return
    u, _ = ensure_user(message.from_user)
    pid = state["pkg_id"]
    pkg = db.get("packages", {}).get(pid)
    if not pkg:
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "❌ این پکیج یافت نشد.", reply_markup=get_main_menu())
        return
    with db_lock:
        oid = str(db.get("next_order_id", 1))
        db["next_order_id"] = db.get("next_order_id", 1) + 1
        db.setdefault("pending_orders", {})[oid] = {
            "buyer_uid": str(tg_id),
            "pkg_id": pid,
            "status": "pending",
        }
        trigger_save()
    user_states.pop(tg_id, None)
    bot.send_message(message.chat.id, f"✅ رسید شما با کد سفارش #{oid} برای ادمین ارسال شد.", reply_markup=get_main_menu())
    kb = types.InlineKeyboardMarkup()
    kb.add(
        types.InlineKeyboardButton("✅ تایید و واریز", callback_data=f"pay_ok:{oid}"),
        types.InlineKeyboardButton("❌ رد رسید", callback_data=f"pay_no:{oid}"),
    )
    cap = f"🧾 سفارش جدید #{oid}\n👤 {format_user_tag(u)}\n💎 پکیج: {pkg['name']} ({pid})\n💰 مبلغ: {pkg['price']}"
    for aid in ADMIN_IDS:
        try:
            bot.send_photo(aid, message.photo[-1].file_id, caption=cap, reply_markup=kb)
        except Exception:
            pass

# ==================== پیام‌های متنی ====================
@bot.message_handler(func=lambda m: True, content_types=["text"])
def handle_text_messages(message):
    tg_id = message.from_user.id
    uid = str(tg_id)
    text = (message.text or "").strip()
    user_data, _ = ensure_user(message.from_user)

    banned, ban_info = is_user_banned(uid)
    if banned and tg_id not in ADMIN_IDS:
        reason = (ban_info or {}).get("reason", "تخلف از قوانین")
        until = (ban_info or {}).get("until")
        if until:
            rem_min = max(1, int((until - time.time()) // 60))
            bot.send_message(message.chat.id, f"⛔ حساب شما به مدت {rem_min} دقیقه دیگر مسدود است.\n📝 دلیل: {reason}")
        else:
            bot.send_message(message.chat.id, f"⛔ حساب شما به صورت دائمی مسدود است.\n📝 دلیل: {reason}")
        return

    if text == "🔙 بازگشت به منوی اصلی":
        user_states.pop(tg_id, None)
        bot.send_message(message.chat.id, "🏠 منوی اصلی:", reply_markup=get_main_menu())
        return

    # پردازش وضعیت‌های فعال
    state = user_states.get(tg_id)
    if state:
        action = state.get("action")

        if action == "adm_ban" and tg_id in ADMIN_IDS:
            parts = text.split()
            if not parts:
                bot.send_message(message.chat.id, "❌ فرمت نامعتبر است.")
                return
            if parts[0].lower() == "unban" and len(parts) >= 2:
                tuid, tu = find_user_by_identifier(parts[1])
                if not tuid:
                    bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                    return
                with db_lock:
                    db.get("banned_users", {}).pop(tuid, None)
                    trigger_save()
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, f"✅ کاربر {tu['custom_id']} رفع بن شد.", reply_markup=get_main_menu())
                try:
                    bot.send_message(int(tuid), "✅ مسدودیت حساب شما توسط مدیریت برداشته شد.")
                except Exception:
                    pass
                return

            tuid, tu = find_user_by_identifier(parts[0])
            if not tuid:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return

            duration_str = parts[1].lower() if len(parts) >= 2 else "perm"
            reason = " ".join(parts[2:]) if len(parts) >= 3 else "تخلف از قوانین"
            until_ts = None
            dur_label = "دائمی"

            m = re.fullmatch(r"(\d+)([mhd])", duration_str)
            if m:
                val = int(m.group(1))
                unit = m.group(2)
                if unit == "m":
                    until_ts = time.time() + val * 60
                    dur_label = f"{val} دقیقه"
                elif unit == "h":
                    until_ts = time.time() + val * 3600
                    dur_label = f"{val} ساعت"
                elif unit == "d":
                    until_ts = time.time() + val * 86400
                    dur_label = f"{val} روز"
            elif duration_str not in ("perm", "permanent", "دائمی"):
                reason = " ".join(parts[1:])

            with db_lock:
                db.setdefault("banned_users", {})[tuid] = {"until": until_ts, "reason": reason}
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(
                message.chat.id,
                f"🚫 کاربر {tu['custom_id']} به مدت {dur_label} بن شد.\n📝 دلیل: {reason}",
                reply_markup=get_main_menu()
            )
            try:
                bot.send_message(int(tuid), f"⛔ حساب شما به مدت {dur_label} مسدود شد.\n📝 دلیل: {reason}")
            except Exception:
                pass
            return

        # مراحل ساخت پکیج فروشگاهی
        if action == "adm_pkg_name" and tg_id in ADMIN_IDS:
            state["pkg"]["name"] = text
            state["action"] = "adm_pkg_price"
            bot.send_message(message.chat.id, "2️⃣ مبلغ پکیج (مثلاً 50,000 تومان) را وارد کنید:")
            return
        if action == "adm_pkg_price" and tg_id in ADMIN_IDS:
            state["pkg"]["price"] = text
            state["action"] = "adm_pkg_coins"
            bot.send_message(message.chat.id, "3️⃣ تعداد سکه داخل پکیج را وارد کنید:")
            return
        if action == "adm_pkg_coins" and tg_id in ADMIN_IDS:
            state["pkg"]["coins"] = int(text) if text.isdigit() else 0
            state["action"] = "adm_pkg_weapon"
            bot.send_message(message.chat.id, "4️⃣ کد سلاح و تعداد (مثلاً w1 2) یا 0 اگر سلاح ندارد:")
            return
        if action == "adm_pkg_weapon" and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) >= 2 and parts[0] in WEAPONS and parts[1].isdigit():
                state["pkg"]["weapon_code"] = parts[0]
                state["pkg"]["weapon_count"] = int(parts[1])
            state["action"] = "adm_pkg_desc"
            bot.send_message(message.chat.id, "5️⃣ توضیحات پکیج را وارد کنید:")
            return
        if action == "adm_pkg_desc" and tg_id in ADMIN_IDS:
            try:
                state["pkg"]["desc"] = text
                state["action"] = "adm_pkg_card"
                bot.send_message(message.chat.id, "6️⃣ شماره کارت جهت واریز را وارد کنید:")
            except Exception:
                bot.send_message(message.chat.id, "توضیحات ثبت نشد، لطفاً دوباره بفرستید.")
            return
        if action == "adm_pkg_card" and tg_id in ADMIN_IDS:
            try:
                state["pkg"]["card"] = text
                with db_lock:
                    pid = f"PKG-{db.get('next_pkg_id', 1)}"
                    db["next_pkg_id"] = db.get("next_pkg_id", 1) + 1
                    db.setdefault("packages", {})[pid] = state["pkg"]
                    trigger_save()
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, f"✅ پکیج با کد {pid} ثبت شد.", reply_markup=get_main_menu())
            except Exception:
                bot.send_message(message.chat.id, "❌ خطا در ثبت پکیج.")
            return

        if action == "adm_delwep_uid" and tg_id in ADMIN_IDS:
            tuid, tu = find_user_by_identifier(text)
            if not tuid:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return
            kb = types.InlineKeyboardMarkup(row_width=1)
            for wc, cnt in tu.get("weapons", {}).items():
                if cnt > 0 and wc in WEAPONS:
                    kb.add(types.InlineKeyboardButton(f"🗑 {WEAPONS[wc]['name']} ({cnt})", callback_data=f"adm_dw:{tuid}:{wc}"))
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"سلاح‌های {tu['custom_id']}:", reply_markup=kb)
            return

        if action in ("adm_remcoin", "adm_givec") and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) < 2 or not parts[1].isdigit():
                bot.send_message(message.chat.id, "❌ فرمت: USR-1001 500")
                return
            tuid, tu = find_user_by_identifier(parts[0])
            if not tuid:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return
            amt = int(parts[1])
            with db_lock:
                if action == "adm_remcoin":
                    tu["coins"] = max(0, tu.get("coins", 0) - amt)
                else:
                    tu["coins"] = tu.get("coins", 0) + amt
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ موجودی جدید {tu['custom_id']}: {tu['coins']:,}", reply_markup=get_main_menu())
            return

        if action == "adm_givem" and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) < 3 or parts[1] not in WEAPONS or not parts[2].isdigit():
                bot.send_message(message.chat.id, "❌ فرمت: USR-1001 w1 5")
                return
            tuid, tu = find_user_by_identifier(parts[0])
            if not tuid:
                bot.send_message(message.chat.id, "❌ کاربر یافت نشد.")
                return
            with db_lock:
                tu.setdefault("weapons", {})[parts[1]] = tu["weapons"].get(parts[1], 0) + int(parts[2])
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ سلاح {parts[1]} به {tu['custom_id']} داده شد.", reply_markup=get_main_menu())
            return

        if action == "adm_newcode" and tg_id in ADMIN_IDS:
            parts = text.split()
            if len(parts) < 3 or not parts[1].isdigit() or not parts[2].isdigit():
                bot.send_message(message.chat.id, "❌ فرمت: CODE 500 20")
                return
            code = parts[0].upper()
            entry = {"coins": int(parts[1]), "limit": int(parts[2]), "used_by": []}
            if len(parts) >= 5 and parts[3] in WEAPONS and parts[4].isdigit():
                entry["weapon_code"] = parts[3]
                entry["weapon_count"] = int(parts[4])
            with db_lock:
                db.setdefault("promo_codes", {})[code] = entry
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ کد جایزه {code} ساخته شد.", reply_markup=get_main_menu())
            return

        if action == "adm_msg" and tg_id in ADMIN_IDS:
            parts = text.split(" ", 1)
            if len(parts) < 2:
                bot.send_message(message.chat.id, "❌ فرمت: all متن پیام")
                return
            target, msg_body = parts[0], parts[1]
            user_states.pop(tg_id, None)
            if target.lower() == "all":
                for u_id in list(db["users"].keys()):
                    try:
                        bot.send_message(int(u_id), f"📢 پیام مدیریت:\n{msg_body}")
                    except Exception:
                        pass
                bot.send_message(message.chat.id, "✅ پیام به همه ارسال شد.", reply_markup=get_main_menu())
            else:
                tuid, _ = find_user_by_identifier(target)
                if tuid:
                    try:
                        bot.send_message(int(tuid), f"📩 پیام مدیریت:\n{msg_body}")
                    except Exception:
                        pass
                    bot.send_message(message.chat.id, "✅ پیام ارسال شد.", reply_markup=get_main_menu())
                else:
                    bot.send_message(message.chat.id, "❌ کاربر یافت نشد.", reply_markup=get_main_menu())
            return

        if action == "buy_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ یک عدد صحیح مثبت وارد کنید.")
                return
            cnt = int(text)
            wcode = state["wcode"]
            w = WEAPONS[wcode]
            cost = w["price"] * cnt
            if user_data.get("coins", 0) < cost:
                bot.send_message(message.chat.id, f"❌ کوین کافی ندارید. نیاز: {cost:,}")
                return
            with db_lock:
                user_data["coins"] -= cost
                user_data.setdefault("weapons", {})[wcode] = user_data["weapons"].get(wcode, 0) + cnt
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ {cnt} عدد {w['name']} خریداری شد.", reply_markup=get_main_menu())
            return

        if action == "attack_count":
            if not text.isdigit() or int(text) <= 0:
                bot.send_message(message.chat.id, "❌ عدد معتبر وارد کنید.")
                return
            cnt = int(text)
            wcode = state["wcode"]
            target_country = state["target"]
            if user_data.get("weapons", {}).get(wcode, 0) < cnt:
                bot.send_message(message.chat.id, "❌ موجودی این سلاح کافی نیست.")
                return
            w = WEAPONS[wcode]
            dmg = w["damage"] * cnt
            with db_lock:
                user_data["weapons"][wcode] -= cnt
                user_data["damage"] = user_data.get("damage", 0) + dmg
                if target_country in db["countries"]:
                    db["countries"][target_country]["population"] = max(0, db["countries"][target_country]["population"] - dmg)
                trigger_save()
            user_states.pop(tg_id, None)
            log_txt = f"⚔️ {format_user_tag(user_data)} به {target_country} با {cnt} عدد {w['name']} حمله کرد (آسیب: {dmg:,})."
            add_war_log(log_txt)
            bot.send_message(message.chat.id, f"✅ حمله انجام شد!\nآسیب واردشده: {dmg:,}", reply_markup=get_main_menu())
            return

        if action == "statement":
            with db_lock:
                user_data["coins"] = user_data.get("coins", 0) + 25
                trigger_save()
            user_states.pop(tg_id, None)
            st_msg = f"📢 بیانیه رسمی از {format_user_tag(user_data)} ({user_data.get('country') or 'بدون کشور'}):\n\n{text}"
            add_war_log(st_msg)
            bot.send_message(message.chat.id, "✅ بیانیه صادر شد (+25 کوین).", reply_markup=get_main_menu())
            return

        if action == "redeem_code":
            code = text.upper()
            p = db.get("promo_codes", {}).get(code)
            if not p:
                bot.send_message(message.chat.id, "❌ کد نامعتبر است.")
                return
            if uid in p.get("used_by", []):
                bot.send_message(message.chat.id, "⚠️ قبلاً از این کد استفاده کرده‌اید.")
                return
            if len(p.get("used_by", [])) >= p.get("limit", 0):
                bot.send_message(message.chat.id, "⚠️ ظرفیت این کد تمام شده است.")
                return
            with db_lock:
                p.setdefault("used_by", []).append(uid)
                user_data["coins"] = user_data.get("coins", 0) + int(p.get("coins", 0))
                wc = p.get("weapon_code")
                wcnt = int(p.get("weapon_count", 0))
                if wc in WEAPONS and wcnt > 0:
                    user_data.setdefault("weapons", {})[wc] = user_data["weapons"].get(wc, 0) + wcnt
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ کد {code} با موفقیت فعال شد!", reply_markup=get_main_menu())
            return

        if action == "transfer_item":
            parts = text.split()
            if len(parts) < 2:
                bot.send_message(
                    message.chat.id,
                    "❌ فرمت نامعتبر است.\n"
                    "• انتقال سکه: `USR-1002 coin 500`\n"
                    "• انتقال سلاح: `USR-1002 w1 2`",
                    parse_mode="Markdown"
                )
                return

            target_ident = parts[0]
            item_kind = parts[1].lower()
            tuid, tu = find_user_by_identifier(target_ident)
            if not tuid or tuid == uid:
                bot.send_message(message.chat.id, "❌ مقصد نامعتبر است یا کاربر یافت نشد.")
                return

            today = iran_today_str()
            transfer_log = user_data.setdefault("daily_transfers", {})
            if transfer_log.get("date") != today:
                transfer_log = {"date": today, "coins": 0, "weapons": {}}
                user_data["daily_transfers"] = transfer_log

            if item_kind in ("coin", "coins", "کوین", "سکه"):
                if len(parts) < 3 or not parts[2].isdigit() or int(parts[2]) <= 0:
                    bot.send_message(message.chat.id, "❌ مقدار سکه باید عدد صحیح مثبت باشد.")
                    return
                amt = int(parts[2])
                if user_data.get("coins", 0) < amt:
                    bot.send_message(message.chat.id, "❌ موجودی سکه شما کافی نیست.")
                    return
                if transfer_log.get("coins", 0) + amt > 5000:
                    bot.send_message(message.chat.id, "⚠️ سقف انتقال روزانه سکه (5,000 کوین) تکمیل شده است.")
                    return
                with db_lock:
                    user_data["coins"] -= amt
                    tu["coins"] = tu.get("coins", 0) + amt
                    transfer_log["coins"] = transfer_log.get("coins", 0) + amt
                    trigger_save()
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, f"✅ {amt:,} کوین به {format_user_tag(tu)} منتقل شد.", reply_markup=get_main_menu())
                try:
                    bot.send_message(int(tuid), f"💸 {amt:,} کوین از طرف {format_user_tag(user_data)} برای شما ارسال شد.")
                except Exception:
                    pass
                return

            if item_kind in WEAPONS:
                if len(parts) < 3 or not parts[2].isdigit() or int(parts[2]) <= 0:
                    bot.send_message(message.chat.id, "❌ تعداد سلاح باید عدد صحیح مثبت باشد.")
                    return
                cnt = int(parts[2])
                if user_data.get("weapons", {}).get(item_kind, 0) < cnt:
                    bot.send_message(message.chat.id, "❌ موجودی این سلاح در انبار شما کافی نیست.")
                    return
                daily_limit = WEAPONS[item_kind].get("daily_limit", 5)
                sent_today = transfer_log.get("weapons", {}).get(item_kind, 0)
                if sent_today + cnt > daily_limit:
                    bot.send_message(message.chat.id, f"⚠️ سقف انتقال روزانه این سلاح ({daily_limit}) رعایت نشده است.")
                    return
                with db_lock:
                    user_data["weapons"][item_kind] -= cnt
                    tu.setdefault("weapons", {})[item_kind] = tu["weapons"].get(item_kind, 0) + cnt
                    transfer_log.setdefault("weapons", {})[item_kind] = sent_today + cnt
                    trigger_save()
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, f"✅ {cnt} عدد {WEAPONS[item_kind]['name']} به {format_user_tag(tu)} منتقل شد.", reply_markup=get_main_menu())
                try:
                    bot.send_message(int(tuid), f"🚀 {cnt} عدد {WEAPONS[item_kind]['name']} از طرف {format_user_tag(user_data)} برای شما ارسال شد.")
                except Exception:
                    pass
                return

            bot.send_message(message.chat.id, "❌ نوع انتقال نامعتبر است (از `coin` یا کد سلاح مثل `w1` استفاده کنید).", parse_mode="Markdown")
            return

        if action == "upload_receipt":
            pid = state["pkg_id"]
            pkg = db.get("packages", {}).get(pid)
            if not pkg:
                user_states.pop(tg_id, None)
                bot.send_message(message.chat.id, "❌ این پکیج دیگر موجود نیست.", reply_markup=get_main_menu())
                return
            with db_lock:
                oid = str(db.get("next_order_id", 1))
                db["next_order_id"] = db.get("next_order_id", 1) + 1
                db.setdefault("pending_orders", {})[oid] = {"buyer_uid": uid, "pkg_id": pid, "status": "pending"}
                trigger_save()
            user_states.pop(tg_id, None)
            bot.send_message(message.chat.id, f"✅ رسید متنی شما با کد سفارش #{oid} برای ادمین ارسال شد.", reply_markup=get_main_menu())
            kb = types.InlineKeyboardMarkup()
            kb.add(
                types.InlineKeyboardButton("✅ تایید و واریز", callback_data=f"pay_ok:{oid}"),
                types.InlineKeyboardButton("❌ رد رسید", callback_data=f"pay_no:{oid}"),
            )
            for aid in ADMIN_IDS:
                try:
                    bot.send_message(aid, f"🧾 سفارش جدید #{oid}\n👤 {format_user_tag(user_data)}\n💎 {pkg['name']} ({pid})\nرسید:\n{text}", reply_markup=kb)
                except Exception:
                    pass
            return

    # دکمه‌های منوی اصلی
    if text == "🌍 کشورگیری":
        if user_data.get("country"):
            bot.send_message(message.chat.id, f"شما هم‌اکنون فرمانروای {user_data['country']} هستید.")
            return
        kb = types.InlineKeyboardMarkup(row_width=2)
        for c in DEFAULT_COUNTRIES:
            if c not in db["countries"]:
                kb.add(types.InlineKeyboardButton(c, callback_data=f"pick_country:{c}"))
        bot.send_message(message.chat.id, "یک کشور آزاد انتخاب کنید:", reply_markup=kb)
        return

    if text == "🗺 کشورهای ثبت‌شده":
        if not db["countries"]:
            bot.send_message(message.chat.id, "هنوز کشوری ثبت نشده است.")
            return
        lines = ["🗺 لیست کشورهای ثبت‌شده:"]
        for cname, cdata in db["countries"].items():
            owner = db["users"].get(str(cdata.get("owner")), {})
            tag = format_user_tag(owner) if owner else "نامشخص"
            lines.append(f"• {cname} — {tag} | جمعیت: {cdata.get('population', 0):,}")
        bot.send_message(message.chat.id, "\n".join(lines))
        return

    if text == "⚔️ حمله":
        targets = [c for c in db["countries"] if c != user_data.get("country")]
        if not targets:
            bot.send_message(message.chat.id, "هدف دیگری برای حمله وجود ندارد.")
            return
        kb = types.InlineKeyboardMarkup(row_width=2)
        for c in targets:
            kb.add(types.InlineKeyboardButton(c, callback_data=f"atk_target:{c}"))
        bot.send_message(message.chat.id, "کشور هدف را انتخاب کنید:", reply_markup=kb)
        return

    if text == "🛒 خرید تجهیزات":
        kb = types.InlineKeyboardMarkup(row_width=1)
        for wc, w in WEAPONS.items():
            kb.add(types.InlineKeyboardButton(f"{w['name']} — {w['price']:,} کوین", callback_data=f"buy_w:{wc}"))
        bot.send_message(message.chat.id, f"موجودی شما: {user_data['coins']:,} کوین\nسلاح مورد نظر را انتخاب کنید:", reply_markup=kb)
        return

    if text == "💎 فروشگاه پکیج":
        pkgs = db.get("packages", {})
        if not pkgs:
            bot.send_message(message.chat.id, "فعلاً پکیجی در فروشگاه موجود نیست.")
            return
        kb = types.InlineKeyboardMarkup(row_width=1)
        for pid, p in pkgs.items():
            kb.add(types.InlineKeyboardButton(f"💎 {p['name']} ({pid}) — {p['price']}", callback_data=f"buy_pkg:{pid}"))
        bot.send_message(message.chat.id, "پکیج مورد نظر را انتخاب کنید:", reply_markup=kb)
        return

    if text == "👤 پروفایل کاربر":
        weps = [f"• {WEAPONS[wc]['name']}: {cnt}" for wc, cnt in user_data.get("weapons", {}).items() if cnt > 0 and wc in WEAPONS]
        weps_text = "\n".join(weps) if weps else "خالی"
        bot.send_message(
            message.chat.id,
            f"👤 پروفایل فرمانده\n"
            f"نام و شناسه: {format_user_tag(user_data)}\n"
            f"🌍 کشور: {user_data.get('country') or 'ندارد'}\n"
            f"💰 کوین: {user_data.get('coins', 0):,}\n"
            f"💥 آسیب کل: {user_data.get('damage', 0):,}\n\n"
            f"🔫 انبار سلاح:\n{weps_text}"
        )
        return

    if text == "📢 صدور بیانیه":
        user_states[tg_id] = {"action": "statement"}
        bot.send_message(message.chat.id, "متن بیانیه رسمی خود را ارسال کنید (+25 کوین):", reply_markup=get_back_menu())
        return

    if text == "🏆 رتبه‌بندی":
        top = sorted(db["users"].values(), key=lambda x: (x.get("damage", 0), x.get("coins", 0)), reverse=True)[:10]
        lines = ["🏆 ۱۰ فرمانده برتر:"]
        for i, u in enumerate(top, 1):
            lines.append(f"{i}. {format_user_tag(u)} — آسیب: {u.get('damage', 0):,} | کوین: {u.get('coins', 0):,}")
        bot.send_message(message.chat.id, "\n".join(lines))
        return

    if text == "🎁 پاداش روزانه":
        today = iran_today_str()
        if user_data.get("last_daily") == today:
            bot.send_message(message.chat.id, "⏳ پاداش امروز خود را قبلاً گرفته‌اید.")
            return
        with db_lock:
            user_data["last_daily"] = today
            user_data["coins"] = user_data.get("coins", 0) + 90
            trigger_save()
        bot.send_message(message.chat.id, "🎁 +90 کوین پاداش روزانه دریافت کردید!")
        return

    if text == "📰 گزارش جنگ‌ها":
        logs = db.get("war_logs", [])[-15:]
        bot.send_message(message.chat.id, "\n\n".join(logs) if logs else "هنوز گزارشی ثبت نشده است.")
        return

    if text == "🎟 کد جایزه":
        user_states[tg_id] = {"action": "redeem_code"}
        bot.send_message(message.chat.id, "کد جایزه را وارد کنید:", reply_markup=get_back_menu())
        return

    if text == "💸 انتقال سکه و سلاح":
        user_states[tg_id] = {"action": "transfer_item"}
        bot.send_message(
            message.chat.id,
            "💸 انتقال سکه یا سلاح به سایر فرماندهان\n"
            "• سکه: `USR-1002 coin 500` (سقف ۵,۰۰۰ در روز)\n"
            "• سلاح: `USR-1002 w1 2` (بر اساس سقف روزانه سلاح)",
            parse_mode="Markdown",
            reply_markup=get_back_menu()
        )
        return

    if text == "🏳️ خروج از کشور / تسلیم":
        c = user_data.get("country")
        if not c:
            bot.send_message(message.chat.id, "شما کشوری ندارید.")
            return
        with db_lock:
            db["countries"].pop(c, None)
            user_data["country"] = None
            user_data["weapons"] = {}
            trigger_save()
        add_war_log(f"🏳️ {format_user_tag(user_data)} از کشور {c} تسلیم و خارج شد.")
        bot.send_message(message.chat.id, f"🏳️ شما از کشور {c} خارج شدید.", reply_markup=get_main_menu())
        return

# ==================== وب‌سرور برای زنده ماندن در Render ====================
@app.route("/")
def home():
    return "World War Telegram Bot is running!"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    load_db_from_github()
    threading.Thread(target=background_sync_worker, daemon=True).start()
    threading.Thread(target=run_flask, daemon=True).start()
    try:
        bot.remove_webhook()
        time.sleep(1)
    except Exception:
        pass
    print("🤖 ربات در حال اجراست...")
    bot.infinity_polling(skip_pending=True)
