import asyncio, json, os, re, threading, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateProfileRequest

API_ID = 30011927
API_HASH = "a65d66aa36a7df66800e2201737e53ad"
BOT_TOKEN = "9063902915:AAGq8eeUlm3MhAlMWQeURcqbkdZ2EOSUdNU"
ADMIN_ID = 7472089649
SESSION_STRING = "1BJWap1sBuw9YOgeooDwxh3Fh27YcVZZqXZ9akniCGN1DomVzpiPqkXnCBtZjQ4tP_FpoUKPCwpUwTYM4ssPD0K-UEscKXrS2D1oKzhm3NRPnXLu7zvzBAUzov3RD7J5A9hTyEhrVSQQbx7HnFLZgAbl7qchdTqjGLs_Xd1Wa6uCltGutw2UnI84NdDNdyXFQlj3oigBidArd4wIBqX14ymabXnj6HLubJ7bcEU6ul-_70Wk_FKw64pshuyCEakUUCg9Od1tTnxHJLpw8rn39hC_DGy4o4vcZD4dOKnfQzgOGMJZahAz4YJiZsA6Tl2zHtwEaTusehoOJxkMLkiTBvfOsNvm1mLk="

class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running 24/7!")

threading.Thread(target=lambda: HTTPServer(('0.0.0.0', 7860), KeepAliveHandler).serve_forever(), daemon=True).start()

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
            [Button.inline("فودافون 🔴", f"tr_vf_{ph}_{am}".encode())],
            [Button.inline("اورنج 🟠", f"tr_or_{ph}_{am}".encode())],
            [Button.inline("اتصالات 🟢", f"tr_et_{ph}_{am}".encode())]
        ]
        await e.answer([e.builder.article(title=f"تحويل {am} ج إلى {ph}", text=f"📲 **تحويل `{am}` ج للرقم `{ph}`**\n👇 اختار الشبكة لإظهار الكود جاهز للنسخ:", buttons=btns)], cache_time=0)

@bot_client.on(events.CallbackQuery)
async def cb_all(e):
    c = e.data.decode()
    if c.startswith("tr_"):
        _, net, ph, am = c.split("_")
        codes = {"vf": f"*9*7*{ph}*{am}#", "or": f"#7115*1*{ph}*{am}#", "et": f"*777*1*{ph}*{am}#"}
        names = {"vf": "فودافون 🔴", "or": "اورنج 🟠", "et": "اتصالات 🟢"}
        await e.edit(f"✅ **كود {names[net]} جاهز (اضغط عليه للنسخ):**\n\n`{codes[net]}`")
        return

    if e.sender_id != ADMIN_ID:
        return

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
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "menu_welcome":
        await e.edit(f"⚠️ الترحيب ({'✅' if data['welcome_active'] else '❌'}):\n`{data['welcome_msg']}`", buttons=[[Button.inline("تفعيل/تعطيل", b"toggle_welcome"), Button.inline("✏️ تعديل", b"edit_welcome")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "toggle_welcome":
        data["welcome_active"] = not data["welcome_active"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "edit_welcome":
        admin_state[ADMIN_ID] = "wait_welcome"
        await e.edit("✍️ ابعت نص الترحيب:")
    elif c == "currency_rates":
        r = fetch_usdt_price()
        await e.edit(f"💲 1$ = **{r} جنيه مصري**", buttons=[[Button.inline("🔄 تحديث", b"currency_rates"), Button.inline("✏️ سعر يدوي", b"edit_usdt")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "edit_usdt":
        admin_state[ADMIN_ID] = "wait_usdt"
        await e.edit("✍️ ابعت السعر:")
    elif c == "menu_muted":
        await e.edit(f"🔇 المكتومين: {len(data['muted_users'])}", buttons=[[Button.inline("➕ كتم ID", b"add_mute"), Button.inline("🗑️ مسح", b"clear_mute")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_mute":
        admin_state[ADMIN_ID] = "wait_mute"
        await e.edit("✍️ ابعت الـ ID:")
    elif c == "clear_mute":
        data["muted_users"] = []
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "menu_banned":
        await e.edit(f"🤬 الممنوعات: {', '.join(data['banned_words'])}", buttons=[[Button.inline("➕ إضافة", b"add_ban"), Button.inline("🗑️ مسح", b"clear_ban")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_ban":
        admin_state[ADMIN_ID] = "wait_ban"
        await e.edit("✍️ ابعت الكلمة:")
    elif c == "clear_ban":
        data["banned_words"] = []
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "broadcast":
        admin_state[ADMIN_ID] = "wait_bc"
        await e.edit("📢 ابعت نص الإذاعة:")
    elif c == "menu_social":
        await e.edit(f"💢 السوشيال:\n{data['social_links']}", buttons=[[Button.inline("✏️ تعديل", b"edit_social")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "edit_social":
        admin_state[ADMIN_ID] = "wait_social"
        await e.edit("✍️ ابعت الروابط:")
    elif c == "toggle_bold":
        data["bold_mode"] = not data["bold_mode"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "toggle_antidel":
        data["anti_delete"] = not data["anti_delete"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "toggle_mention":
        data["mention_all"] = not data["mention_all"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "menu_autopost":
        await e.edit(f"📣 النشر ({'✅' if data['auto_post_active'] else '❌'}) كل {data['auto_post_delay']} د", buttons=[[Button.inline("تفعيل/تعطيل", b"toggle_ap"), Button.inline("✏️ ضبط", b"set_ap")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "toggle_ap":
        data["auto_post_active"] = not data["auto_post_active"]
        save_data(data)
        await e.edit(*get_main_panel())
    elif c == "set_ap":
        admin_state[ADMIN_ID] = "wait_ap_msg"
        await e.edit("✍️ ابعت نص الإعلان:")
    else:
        await e.answer("اكتب مسألة حسابية في أي شات للحساب التلقائي!", alert=True)

@bot_client.on(events.NewMessage(from_users=ADMIN_ID))
async def adm_txt(e):
    if e.text and e.text.startswith('/'):
        return
    st = admin_state.get(ADMIN_ID)
    if not st:
        return
    if st.startswith("wait_pay_"):
        k = st[9:]
        data["payments"][k] = e.text
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم الحفظ!", buttons=get_payment_panel()[1])
    elif st == "wait_trigger":
        admin_state["tmp"] = e.text.strip()
        admin_state[ADMIN_ID] = "wait_resp"
        await e.respond("✍️ ابعت الرد:")
    elif st == "wait_resp":
        data["auto_replies"][admin_state.pop("tmp")] = e.text
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
    elif st == "wait_welcome":
        data["welcome_msg"] = e.text
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
    elif st == "wait_usdt":
        data["manual_usdt_rate"] = float(e.text.strip())
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
    elif st == "wait_mute":
        data["muted_users"].append(int(e.text.strip()))
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
    elif st == "wait_ban":
        data["banned_words"].append(e.text.strip())
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
    elif st == "wait_bc":
        admin_state.pop(ADMIN_ID, None)
        for u in data["welcomed_users"]:
            try:
                await user_client.send_message(u, e.text)
                await asyncio.sleep(1)
            except Exception:
                pass
        await e.respond("✅ تم الإرسال!", buttons=get_main_panel()[1])
    elif st == "wait_social":
        data["social_links"] = e.text
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
    elif st == "wait_ap_msg":
        data["auto_post_msg"] = e.text
        admin_state[ADMIN_ID] = "wait_ap_del"
        await e.respond("⏱️ كل كام دقيقة؟")
    elif st == "wait_ap_del":
        data["auto_post_delay"] = int(e.text.strip())
        data["auto_post_active"] = True
        save_data(data)
        admin_state.pop(ADMIN_ID, None)
        await e.respond("✅ تم!", buttons=get_main_panel()[1])
