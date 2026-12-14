import asyncio, json, os, re, threading, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateProfileRequest

API_ID, API_HASH = 30011927, "a65d66aa36a7df66800e2201737e53ad"
BOT_TOKEN, ADMIN_ID = "9063902915:AAGq8eeUlm3MhAlMWQeURcqbkdZ2EOSUdNU", 7472089649
SESSION_STRING = "1BJWap1sBuw9YOgeooDwxh3Fh27YcVZZqXZ9akniCGN1DomVzpiPqkXnCBtZjQ4tP_FpoUKPCwpUwTYM4ssPD0K-UEscKXrS2D1oKzhm3NRPnXLu7zvzBAUzov3RD7J5A9hTyEhrVSQQbx7HnFLZgAbl7qchdTqjGLs_Xd1Wa6uCltGutw2UnI84NdDNdyXFQlj3oigBidArd4wIBqX14ymabXnj6HLubJ7bcEU6ul-_70Wk_FKw64pshuyCEakUUCg9Od1tTnxHJLpw8rn39hC_DGy4o4vcZD4dOKnfQzgOGMJZahAz4YJiZsA6Tl2zHtwEaTusehoOJxkMLkiTBvfOsNvm1mLk="

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 7860), H).serve_forever(), daemon=True).start()

u_cli = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
b_cli = TelegramClient("bot_session", API_ID, API_HASH)
DATA_FILE = "userbot_data.json"

PAY_GW = {"binance": "Binance 💠", "bybit": "باي بيت 👑", "master_iq": "ماستر عراقي 👍", "sham_cash": "شام كاش ⬇️", "asiacell": "آسياسيل ❌", "zain_cash": "زين كاش ◀️", "tonkeeper": "تون كيبر ⚡️", "eg_networks": "شبكات مصرية 👋", "usdt": "USDT ⬅️", "gram_ton": "GRAM (TON) 🤝"}
CLK_ST = {"bold": ("🤍", str.maketrans("0123456789", "𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗")), "double": ("🪬", str.maketrans("0123456789", "𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡")), "mono": ("🇪🇬", str.maketrans("0123456789", "𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿")), "circle": ("💠", str.maketrans("0123456789", "⓪①②③④⑤⑥⑦⑧⑨"))}
EG_TZ = timezone(timedelta(hours=2))

def get_clk(k="bold"):
    n = datetime.now(EG_TZ)
    raw = (n.strftime("%I").lstrip("0") or "12") + ":" + n.strftime("%M")
    em, tr = CLK_ST.get(k, CLK_ST["bold"])
    return raw.translate(tr) + " " + em

def load_d():
    d = {"active": True, "welcome_active": False, "welcome_msg": "أهلاً بيك 👋", "welcomed_users": [], "auto_replies": {}, "muted_users": [], "banned_words": [], "payment_active": True, "payments": {}, "transfer_active": True, "manual_usdt_rate": 50.0, "social_links": "روابط السوشيال...", "live_clock": False, "clock_style": "bold", "orig_last_name": "", "bold_mode": False, "anti_delete": True, "mention_all": True, "auto_post_active": False, "auto_post_msg": "", "auto_post_delay": 60}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            d.update(json.load(f))
    return d

def save_d(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

data = load_d()
st_adm, cache, BOT_UN = {}, {}, ""

async def upd_clk():
    if data["live_clock"]:
        try:
            await u_cli(UpdateProfileRequest(last_name=get_clk(data.get("clock_style", "bold"))))
        except Exception:
            pass

def get_usdt():
    try:
        u = "https://binance.com"
        p = json.dumps({"asset": "USDT", "fiat": "EGP", "merchantCheck": False, "page": 1, "payTypes": [], "rows": 5, "tradeType": "BUY"}).encode()
        req = urllib.request.Request(u, data=p, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            pr = [float(i["adv"]["price"]) for i in json.loads(r.read().decode()).get("data", [])]
            if pr:
                return round(sum(pr) / len(pr), 2)
    except Exception:
        pass
    return float(data.get("manual_usdt_rate", 50.0))

def main_ui():
    s = "مفعّل ✅" if data["active"] else "معطّل ❌"
    return f"🎛️ **لوحة التحكم**\n💎 الحالة: {s}", [
        [Button.inline("التفعيل والتعطيل 👑", b"toggle_bot")],
        [Button.inline("الردود التلقائية ⚙️", b"menu_replies"), Button.inline("رسالة الترحيب ⚠️", b"menu_welcome")],
        [Button.inline("المكتومين 🔇", b"menu_muted"), Button.inline("الكلمات الممنوعة 🤬", b"menu_banned")],
        [Button.inline("الإذاعة 📢", b"broadcast"), Button.inline("السوشيال ميديا 💢", b"menu_social")],
        [Button.inline("أسعار العملات 💲", b"currency_rates"), Button.inline("طرق الدفع 💳", b"menu_payment")],
        [Button.inline("الآلة الحاسبة ◀️", b"info_calc"), Button.inline(f"التحويل ({'✅' if data['transfer_active'] else '❌'})", b"toggle_transfer")],
        [Button.inline("الخط العريض ◀️", b"toggle_bold"), Button.inline("الساعة الحية 🕒", b"menu_clock")],
        [Button.inline(f"رصد الحذف ({'✅' if data['anti_delete'] else '❌'})", b"toggle_antidel"), Button.inline(f"المنشن ({'✅' if data['mention_all'] else '❌'})", b"toggle_mention")],
        [Button.inline("نشر تلقائياً 📣", b"menu_autopost")]
    ]

def clk_ui():
    tb = "تعطيل الساعة 👑" if data["live_clock"] else "تفعيل الساعة 👑"
    c = data.get("clock_style", "bold")
    return "🕒 **الساعة الحية**\nاختار الشكل:", [
        [Button.inline(tb, b"toggle_clock_sec")],
        [Button.inline(get_clk("bold") + (" ✅" if c == "bold" else ""), b"clk_bold"), Button.inline(get_clk("double") + (" ✅" if c == "double" else ""), b"clk_double")],
        [Button.inline(get_clk("mono") + (" ✅" if c == "mono" else ""), b"clk_mono"), Button.inline(get_clk("circle") + (" ✅" if c == "circle" else ""), b"clk_circle")],
        [Button.inline("رجوع 👋", b"main_menu")]
    ]

def pay_ui():
    tl = "تعطيل الدفع 👑" if data["payment_active"] else "تفعيل الدفع 👑"
    return "💳 **طرق الدفع**\nاختار الوسيلة:", [
        [Button.inline(tl, b"toggle_payment_sec")],
        [Button.inline("Binance 💠", b"pay_binance"), Button.inline("باي بيت 👑", b"pay_bybit")],
        [Button.inline("ماستر عراقي 👍", b"pay_master_iq"), Button.inline("شام كاش ⬇️", b"pay_sham_cash")],
        [Button.inline("آسياسيل ❌", b"pay_asiacell"), Button.inline("زين كاش ◀️", b"pay_zain_cash")],
        [Button.inline("تون كيبر ⚡️", b"pay_tonkeeper"), Button.inline("شبكات مصرية 👋", b"pay_eg_networks")],
        [Button.inline("USDT ⬅️", b"pay_usdt"), Button.inline("GRAM 🤝", b"pay_gram_ton")],
        [Button.inline("رجوع 👋", b"main_menu")]
    ]

@b_cli.on(events.NewMessage(pattern="/start", from_users=ADMIN_ID))
async def start_h(e):
    st_adm.pop(ADMIN_ID, None)
    await e.respond(*main_ui())

@b_cli.on(events.InlineQuery)
async def inl_h(e):
    p = e.text.strip().split()
    if len(p) == 2 and p[0].isdigit() and p[1].replace(".", "", 1).isdigit():
        ph, am = p[0], p[1]
        btns = [[Button.inline("فودافون 🔴", f"tr_vf_{ph}_{am}".encode())], [Button.inline("اورنج 🟠", f"tr_or_{ph}_{am}".encode())], [Button.inline("اتصالات 🟢", f"tr_et_{ph}_{am}".encode())]]
        await e.answer([e.builder.article(title=f"تحويل {am} ج إلى {ph}", text=f"📲 **تحويل `{am}` ج للرقم `{ph}`**\n👇 اختار الشبكة:", buttons=btns)], cache_time=0)

@b_cli.on(events.CallbackQuery)
async def cb_h(e):
    c = e.data.decode()
    if c.startswith("tr_"):
        _, net, ph, am = c.split("_")
        codes = {"vf": f"*9*7*{ph}*{am}#", "or": f"#7115*1*1*1*{ph}*{am}#", "et": f"*777*1*{ph}*{am}#"}
        await e.edit(f"✅ **كود التحويل (اضغط للنسخ):**\n\n`{codes[net]}`")
        return
    if e.sender_id != ADMIN_ID:
        return
    if c == "main_menu":
        st_adm.pop(ADMIN_ID, None)
        await e.edit(*main_ui())
    elif c == "toggle_bot":
        data["active"] = not data["active"]
        save_d(data)
        await e.edit(*main_ui())
    elif c == "menu_clock":
        await e.edit(*clk_ui())
    elif c == "toggle_clock_sec":
        if not data["live_clock"]:
            me = await u_cli.get_me()
            if not any(s[0] in (me.last_name or "") for s in CLK_ST.values()):
                data["orig_last_name"] = me.last_name or ""
            data["live_clock"] = True
            save_d(data)
            await upd_clk()
        else:
            data["live_clock"] = False
            save_d(data)
            try:
                await u_cli(UpdateProfileRequest(last_name=data.get("orig_last_name", "")))
            except Exception:
                pass
        await e.edit(*clk_ui())
    elif c.startswith("clk_"):
        data["clock_style"] = c[4:]
        save_d(data)
        await upd_clk()
        await e.edit(*clk_ui())
    elif c == "menu_payment":
        st_adm.pop(ADMIN_ID, None)
        await e.edit(*pay_ui())
    elif c == "toggle_payment_sec":
        data["payment_active"] = not data["payment_active"]
        save_d(data)
        await e.edit(*pay_ui())
    elif c.startswith("pay_"):
        k = c[4:]
        cur = data["payments"].get(k, "فارغ")
        await e.edit(f"💳 **{PAY_GW[k]}**\n`{cur}`", buttons=[[Button.inline("✏️ تعديل", b"setpay_" + k.encode()), Button.inline("🗑️ حذف", b"delpay_" + k.encode())], [Button.inline("🔙 رجوع", b"menu_payment")]])
    elif c.startswith("setpay_"):
        st_adm[ADMIN_ID] = f"wait_pay_{c[7:]}"
        await e.edit(f"✍️ ابعت بيانات **{PAY_GW[c[7:]]}**:")
    elif c.startswith("delpay_"):
        data["payments"].pop(c[7:], None)
        save_d(data)
        await e.edit(*pay_ui())
    elif c == "toggle_transfer":
        data["transfer_active"] = not data["transfer_active"]
        save_d(data)
        await e.edit(*main_ui())
    elif c == "menu_replies":
        await e.edit(f"⚙️ الردود: {len(data['auto_replies'])}", buttons=[[Button.inline("➕ إضافة", b"add_reply"), Button.inline("🗑️ مسح", b"clear_replies")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_reply":
        st_adm[ADMIN_ID] = "wait_trigger"
        await e.edit("✍️ ابعت الكلمة:")
    elif c == "clear_replies":
        data["auto_replies"] = {}
        save_d(data)
        await e.edit(*main_ui())
    elif c == "menu_welcome":
