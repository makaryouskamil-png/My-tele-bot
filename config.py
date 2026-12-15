import os, json, gzip, urllib.request
from datetime import datetime, timedelta, timezone
from telethon import Button

API_ID, API_HASH = 30011927, "a65d66aa36a7df66800e2201737e53ad"
BOT_TOKEN, ADMIN_ID = "9083657603:AAEaDvw3oxHuHwqGDZfLsTmhwSBUvXsyT4o", 7472089649
SESSION_STRING = "1BJWap1wBu2XHbs817kDRkrU1U7FYhx8v4KXeszXSr1FZys0ytCX3-bdn8wMDTbAPHtr-PqGC2ScTxkZ6nJxkLDJTA_yothGHkjaunhZKwzqU_ERWFIYHBco-QhxTJZdXqU_6BTEdF-TBhRx2FBBIDtKnQViTrqF_xf-vVJ9BkBOvt2lj8HJ7GkOzOu6ZXx75VU--q3XHevHTkOG_S-DoReGnSwa_PKb0wy1FOXIW7IOy4Yua_Db6o1nfqzkBzvHfGEieRxqAfXZ5Qt4vGZxXt1dew9rsK1RzhnC0UOhlxc17oOj9VG7RI9EaU1KuEU6wZ-B6d-RPrMVQjnS1gZ1cHJHwho4Ngzk="
DATA_FILE = "userbot_data.json"

PAY_GW = {
    "binance": "Binance 💠", "bybit": "باي بيت 👑", "master_iq": "ماستر عراقي 👍",
    "sham_cash": "شام كاش ⬇️", "asiacell": "آسياسيل ❌", "zain_cash": "زين كاش ◀️",
    "tonkeeper": "تون كيبر ⚡️", "usdt": "USDT ⬅️", "gram_ton": "GRAM (TON) 🤝",
    "eg_orange": "اورنج كاش 🟠", "eg_vodafone": "فودافون كاش 🔴",
    "eg_etisalat": "اتصالات كاش 🟢", "eg_wepay": "وي باي 🟣"
}

CLK_ST = {
    "bold": ("🤍", str.maketrans("0123456789", "𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗")),
    "double": ("🪬", str.maketrans("0123456789", "𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡")),
    "mono": ("🇪🇬", str.maketrans("0123456789", "𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿")),
    "circle": ("💠", str.maketrans("0123456789", "⓪①②③④⑤⑥⑦⑧⑨"))
}

EGYPT_TZ = timezone(timedelta(hours=2))
EG_TZ = EGYPT_TZ
LIVE_RATES = {"vf": 0.0, "ip": 0.0, "updated": "جاري التحديث..."}

def get_clk(k="bold"):
    n = datetime.now(EG_TZ)
    raw = (n.strftime("%I").lstrip("0") or "12") + ":" + n.strftime("%M")
    em, tr = CLK_ST.get(k, CLK_ST["bold"])
    return raw.translate(tr) + " " + em

def load_d():
    d = {"active": True, "welcome_active": False, "welcome_msg": "أهلاً بيك 👋", "welcomed_users": [], "auto_replies": {}, "muted_users": [], "banned_words": [], "payment_active": True, "payments": {}, "transfer_active": True, "manual_usdt_rate": 50.0, "social_links": "روابط السوشيال...", "live_clock": False, "clock_style": "bold", "orig_last_name": "", "bold_mode": False, "anti_delete": True, "mention_all": True, "auto_post_active": False, "auto_post_msg": "", "auto_post_delay": 60}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f: d.update(json.load(f))
    return d

def save_d(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=2)

def _read_json(req):
    with urllib.request.urlopen(req, timeout=5) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))

def fetch_p2p(pay_type):
    try:
        host = "p2p.binance" + ".com"
        path = "/bapi/c2c/v2/friendly/c2c/adv/search"
        u = "https://" + host + path
        payload = {
            "fiat": "EGP",
            "page": 1,
            "rows": 5,
            "tradeType": "BUY",
            "asset": "USDT",
            "countries": [],
            "proMerchantAds": False,
            "shieldMerchantAds": False,
            "publisherType": None,
            "payTypes": [pay_type]
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "Origin": "https://" + host,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "clienttype": "web",
            "lang": "ar"
        }
        res = _read_json(urllib.request.Request(u, data=json.dumps(payload).encode(), headers=headers))
        items = res.get("data", [])
        for item in items:
            if item.get("privilegeType") is None:
                return float(item["adv"]["price"])
        if items:
            return float(items[0]["adv"]["price"])
    except Exception:
        pass
    return None

def fetch_okx_p2p(pay_method):
    try:
        host = "www.okx" + ".com"
        path = f"/v3/c2c/tradingOrders/books?quoteCurrency=EGP&baseCurrency=USDT&side=sell&paymentMethod={pay_method}&userType=all&showTrade=false&showFollow=false&showAlreadyTraded=false&isAbleFilter=false"
        u = "https://" + host + path
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Accept-Encoding": "identity"}
        res = _read_json(urllib.request.Request(u, headers=headers))
        orders = res.get("data", {}).get("sell", [])
        if orders:
            return float(orders[0]["price"])
    except Exception:
        pass
    return None

def fetch_market_usdt():
    try:
        host = "cdn.jsdelivr" + ".net"
        path = "/npm/@fawazahmed0/currency-api@latest/v1/currencies/usdt.json"
        u = "https://" + host + path
        res = _read_json(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}))
        val = res.get("usdt", {}).get("egp")
        if val: return round(float(val), 2)
    except Exception:
        pass
    return None

def update_binance_rates(data):
    vf = fetch_p2p("Vodafonecash") or fetch_okx_p2p("Vodafone+Cash")
    ip = fetch_p2p("InstaPay") or fetch_okx_p2p("InstaPay")
    if not vf or not ip:
        mkt = fetch_market_usdt()
        if mkt:
            vf = vf or mkt
            ip = ip or mkt
    fb = float(data.get("manual_usdt_rate", 50.0))
    if vf: LIVE_RATES["vf"] = vf
    elif not LIVE_RATES.get("vf"): LIVE_RATES["vf"] = fb
    if ip: LIVE_RATES["ip"] = ip
    elif not LIVE_RATES.get("ip"): LIVE_RATES["ip"] = fb
    LIVE_RATES["updated"] = datetime.now(EG_TZ).strftime("%I:%M:%S %p")
    return LIVE_RATES

def get_usdt(data):
    val = LIVE_RATES.get("vf", 0.0)
    return val if val > 0 else float(data.get("manual_usdt_rate", 50.0))

def main_ui(data):
    s = "مفعّل ✅" if data["active"] else "معطّل ❌"
    return f"🎛️ **لوحة التحكم**\n💎 الحالة: {s}", [
        [Button.inline("التفعيل والتعطيل 👑", b"toggle_bot")],
        [Button.inline("الردود التلقائية ⚙️", b"menu_replies"), Button.inline("رسالة الترحيب ⚠️", b"menu_welcome")],
        [Button.inline("المكتومين 🔇", b"menu_muted"), Button.inline("الكلمات الممنوعة 🤬", b"menu_banned")],
        [Button.inline("الإذاعة 📢", b"broadcast"), Button.inline("السوشيال ميديا 💢", b"menu_social")],
        [Button.inline("أسعار العملات 💲", b"currency_rates"), Button.inline("طرق الدفع 💳", b"menu_payment")],
        [Button.inline("الآلة الحاسبة ◀️", b"info_calc"), Button.inline(f"أكواد التحويل ({'✅' if data['transfer_active'] else '❌'})", b"toggle_transfer")],
        [Button.inline("الخط العريض ◀️", b"toggle_bold"), Button.inline("الساعة الحية 🕒", b"menu_clock")],
        [Button.inline(f"رصد الحذف ({'✅' if data['anti_delete'] else '❌'})", b"toggle_antidel"), Button.inline(f"المنشن ({'✅' if data['mention_all'] else '❌'})", b"toggle_mention")],
        [Button.inline("نشر تلقائياً 📣", b"menu_autopost")]
    ]

def clk_ui(data):
    tb = "تعطيل الساعة 👑" if data["live_clock"] else "تفعيل الساعة 👑"
    c = data.get("clock_style", "bold")
    return "🕒 **الساعة الحية**\nاختار الشكل:", [
        [Button.inline(tb, b"toggle_clock_sec")],
        [Button.inline(get_clk("bold") + (" ✅" if c == "bold" else ""), b"clk_bold"), Button.inline(get_clk("double") + (" ✅" if c == "double" else ""), b"clk_double")],
        [Button.inline(get_clk("mono") + (" ✅" if c == "mono" else ""), b"clk_mono"), Button.inline(get_clk("circle") + (" ✅" if c == "circle" else ""), b"clk_circle")],
        [Button.inline("رجوع 👋", b"main_menu")]
    ]

def pay_ui(data):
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

def eg_ui(data):
    return "🇪🇬 **الشبكات المصرية**\nاختار المحفظة لإدارتها:", [
        [Button.inline("اورنج كاش 🟠", b"pay_eg_orange"), Button.inline("فودافون كاش 🔴", b"pay_eg_vodafone")],
        [Button.inline("اتصالات كاش 🟢", b"pay_eg_etisalat"), Button.inline("وي باي 🟣", b"pay_eg_wepay")],
        [Button.inline("رجوع ↩️", b"menu_payment")]
    ]
