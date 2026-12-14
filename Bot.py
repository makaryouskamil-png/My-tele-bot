import asyncio
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateProfileRequest
from telethon.tl.types import KeyboardButtonCopy

API_ID = 30011927
API_HASH = "a65d66aa36a7df66800e2201737e53ad"
BOT_TOKEN = "9063902915:AAGq8eeUlm3MhAlMWQeURcqbkdZ2EOSUdNU"
ADMIN_ID = 7472089649
SESSION_STRING = "PUT_YOUR_SESSION_STRING_HERE"

user_client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
bot_client = TelegramClient('bot_session', API_ID, API_HASH)
DATA_FILE = "userbot_data.json"

PAYMENT_GATEWAYS = {
    "binance": "Binance 💠", "bybit": "باي بيت 👑", "master_iq": "ماستر عراقي 👍",
    "sham_cash": "شام كاش ⬇️", "asiacell": "آسياسيل ❌", "zain_cash": "زين كاش ◀️",
    "tonkeeper": "تون كيبر ⚡️", "eg_networks": "شبكات مصرية 👋", "usdt": "USDT ⬅️", "gram_ton": "GRAM (TON) 🤝"
}

CLOCK_STYLES = {
    "bold": {"emoji": "🤍", "digits": str.maketrans("0123456789", "𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗")},
    "double": {"emoji": "🪬", "digits": str.maketrans("0123456789", "𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡")},
    "mono": {"emoji": "🇪🇬", "digits": str.maketrans("0123456789", "𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿")},
    "circle": {"emoji": "💠", "digits": str.maketrans("0123456789", "⓪①②③④⑤⑥⑦⑧⑨")}
}

EGYPT_TZ = timezone(timedelta(hours=2))

def format_egypt_clock(style_key="bold"):
    now = datetime.now(EGYPT_TZ)
    raw = f"{now.strftime('%I').lstrip('0') or '12'}:{now.strftime('%M')}"
    st = CLOCK_STYLES.get(style_key, CLOCK_STYLES["bold"])
    return f"{raw.translate(st['digits'])} {st['emoji']}"

def load_data():
    d = {
        "active": True, "welcome_active": False, "welcome_msg": "أهلاً بيك 👋",
        "welcomed_users": [], "auto_replies": {}, "muted_users": [], "banned_words": [],
        "payment_active": True, "payments": {}, "transfer_active": True, "manual_usdt_rate": 50.0,
        "social_links": "روابط السوشيال ميديا...", "live_clock": False, "clock_style": "bold",
        "orig_last_name": "", "bold_mode": False, "anti_delete": True, "mention_all": True,
        "auto_post_active": False, "auto_post_msg": "", "auto_post_delay": 60
    }
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            d.update(json.load(f))
    return d

def save_data(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=4)

data = load_data()
admin_state, msg_cache, BOT_USERNAME = {}, {}, ""

async def update_clock_now():
    if data["live_clock"]:
        try:
            await user_client(UpdateProfileRequest(last_name=format_egypt_clock(data.get("clock_style", "bold"))))
        except Exception:
            pass

def fetch_usdt_price():
    try:
        url = "https://binance.com"
        payload = json.dumps({"asset": "USDT", "fiat": "EGP", "merchantCheck": False, "page": 1, "payTypes": [], "rows": 5, "tradeType": "BUY"}).encode()
        req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as r:
            prices = [float(i['adv']['price']) for i in json.loads(r.read().decode()).get('data', [])]
            if prices:
                return round(sum(prices) / len(prices), 2)
    except Exception:
        pass
    return float(data.get("manual_usdt_rate", 50.0))

def get_main_panel():
    st = "مفعّل ✅" if data["active"] else "معطّل ❌"
    txt = f"🎛️ **لوحة التحكم**\n💎 الحالة: {st}"
    btns = [
        [Button.inline("التفعيل والتعطيل 👑", b"toggle_bot")],
        [Button.inline("إدارة الردود التلقائية ⚙️", b"menu_replies"), Button.inline("إدارة رسالة الترحيب ⚠️", b"menu_welcome")],
        [Button.inline("إدارة المكتومين 🔇", b"menu_muted"), Button.inline("الكلمات الممنوعة 🤬", b"menu_banned")],
        [Button.inline("الإذاعة للعملاء 📢", b"broadcast"), Button.inline("اشتراك الإجباري", b"sub_info")],
        [Button.inline("إدارة الميديا 🔘", b"media_info"), Button.inline("إدارة السوشيال ميديا 💢", b"menu_social")],
        [Button.inline("أسعار العملات 💲", b"currency_rates"), Button.inline("طرق الدفع", b"menu_payment")],
        [Button.inline("الآلة الحاسبة ◀️", b"info_calc"), Button.inline(f"أكواد التحويل ({'✅' if data['transfer_active'] else '❌'}) ⛔", b"toggle_transfer")],
        [Button.inline("تخصيص أشكال الرسائل ◀️", b"toggle_bold"), Button.inline("الساعة الحية 🕒", b"menu_clock")],
        [Button.inline(f"رصد الحذف والتعديل ({'✅' if data['anti_delete'] else '❌'})", b"toggle_antidel")],
        [Button.inline(f"المنشن في الجروبات ({'✅' if data['mention_all'] else '❌'}) 🫥", b"toggle_mention")],
        [Button.inline("نشر تلقائياً", b"menu_autopost")],
        [Button.inline("رجوع للقائمة الرئيسية ⚠️", b"main_menu")]
    ]
    return txt, btns

def get_clock_panel():
    tb = "تعطيل الساعة الحية 👑" if data["live_clock"] else "تفعيل الساعة الحية 👑"
    cur = data.get("clock_style", "bold")
    btns = [
        [Button.inline(tb, b"toggle_clock_sec")],
        [Button.inline(format_egypt_clock("bold") + (" ✅" if cur == "bold" else ""), b"clk_bold"), Button.inline(format_egypt_clock("double") + (" ✅" if cur == "double" else ""), b"clk_double")],
        [Button.inline(format_egypt_clock("mono") + (" ✅" if cur == "mono" else ""), b"clk_mono"), Button.inline(format_egypt_clock("circle") + (" ✅" if cur == "circle" else ""), b"clk_circle")],
        [Button.inline("رجوع 👋", b"main_menu")]
    ]
    return "🕒 **الساعة الحية**\nاختار الشكل المناسب:", btns

def get_payment_panel():
    tl = "تعطيل قسم طرق الدفع 👑" if data["payment_active"] else "تفعيل قسم طرق الدفع 👑"
    btns = [
        [Button.inline(tl, b"toggle_payment_sec")],
        [Button.inline("Binance 💠", b"pay_binance"), Button.inline("باي بيت 👑", b"pay_bybit")],
        [Button.inline("ماستر عراقي 👍", b"pay_master_iq"), Button.inline("شام كاش ⬇️", b"pay_sham_cash")],
        [Button.inline("آسياسيل ❌", b"pay_asiacell"), Button.inline("زين كاش ◀️", b"pay_zain_cash")],
        [Button.inline("تون كيبر ⚡️", b"pay_tonkeeper"), Button.inline("شبكات مصرية 👋", b"pay_eg_networks")],
        [Button.inline("USDT ⬅️", b"pay_usdt"), Button.inline("GRAM (TON) 🤝", b"pay_gram_ton")],
        [Button.inline("رجوع 👋", b"main_menu")]
    ]
    return "💳 **طرق الدفع**\nاختار الوسيلة لإدارتها:", btns

@bot_client.on(events.NewMessage(pattern='/start', from_users=ADMIN_ID))
async def start_h(e):
    admin_state.pop(ADMIN_ID, None)
    await e.respond(*get_main_panel())

@bot_client.on(events.InlineQuery)
async def inline_h(e):
    p = e.text.strip().split()
    if len(p) == 2 and p[0].isdigit() and p[1].replace('.', '', 1).isdigit():
        ph, am = p[0], p[1]
        btns = [
            [KeyboardButtonCopy("فودافون 🔴", f"*9*7*{ph}*{am}#")],
            [KeyboardButtonCopy("اورنج 🟠", f"#7115*1*{ph}*{am}#")],
            [KeyboardButtonCopy("اتصالات 🟢", f"*777*1*{ph}*{am}#")]
        ]
        await e.answer([e.builder.article(title=f"تحويل {am} ج إلى {ph}", text=f"📲 تحويل `{am}` ج للرقم `{ph}`:\nاضغط للنسخ:", buttons=btns)], cache_time=0)

@bot_client.on(events.CallbackQuery(from_users=ADMIN_ID))
async def cb_h(e):
    c = e.data.decode()
    if c == "main_menu":
        admin_state.pop(ADMIN_ID, None)
        await e.edit(*get_main_panel())
    elif c == "toggle_bot":
        data["active"] = not data["active"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "menu_clock":
        await e.edit(*get_clock_panel())
    elif c == "toggle_clock_sec":
        if not data["live_clock"]:
            me = await user_client.get_me()
            if not any(s["emoji"] in (me.last_name or "") for s in CLOCK_STYLES.values()):
                data["orig_last_name"] = me.last_name or ""
            data["live_clock"] = True
            save_data(data)
            await update_clock_now()
        else:
            data["live_clock"] = False
            save_data(data)
            try:
                await user_client(UpdateProfileRequest(last_name=data.get("orig_last_name", "")))
            except Exception:
                pass
        await e.edit(*get_clock_panel())
    elif c.startswith("clk_"):
        data["clock_style"] = c[4:]
        save_data(data)
        await update_clock_now()
        await e.edit(*get_clock_panel())
    elif c == "menu_payment":
        admin_state.pop(ADMIN_ID, None)
        await e.edit(*get_payment_panel())
    elif c == "toggle_payment_sec":
        data["payment_active"] = not data["payment_active"]
        save_data(data)
        await e.edit(*get_payment_panel())
    elif c.startswith("pay_"):
        k = c[4:]
        cur = data["payments"].get(k, "فارغ")
        await e.edit(f"💳 **{PAYMENT_GATEWAYS[k]}**\n`{cur}`", buttons=[[Button.inline("✏️ تعديل", b"setpay_" + k.encode()), Button.inline("🗑️ حذف", b"delpay_" + k.encode())], [Button.inline("🔙 رجوع", b"menu_payment")]])
    elif c.startswith("setpay_"):
        k = c[7:]
        admin_state[ADMIN_ID] = f"wait_pay_{k}"
        await e.edit(f"✍️ ابعت بيانات **{PAYMENT_GATEWAYS[k]}**:")
    elif c.startswith("delpay_"):
        data["payments"].pop(c[7:], None)
        save_data(data)
        await e.edit(*get_payment_panel())
    elif c == "toggle_transfer":
        data["transfer_active"] = not data["transfer_active"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "menu_replies":
        await e.edit(f"⚙️ الردود: {len(data['auto_replies'])}", buttons=[[Button.inline("➕ إضافة", b"add_reply"), Button.inline("🗑️ مسح", b"clear_replies")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_reply":
        admin_state[ADMIN_ID] = "wait_trigger"
        await e.edit("✍️ ابعت الكلمة:")
    elif c == "clear_replies":
        data["auto_replies"] = {}
