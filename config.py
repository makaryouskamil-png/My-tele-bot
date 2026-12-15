import os, json, gzip, urllib.request
from datetime import datetime, timedelta, timezone
from telethon import Button

API_ID, API_HASH = 30011927, "a65d66aa36a7df66800e2201737e53ad"
BOT_TOKEN, ADMIN_ID = "9083657603:AAEaDvw3oxHuHwqGDZfLsTmhwSBUvXsyT4o", 7472089649
DATA_FILE = "userbot_data.json"

PAY_GW = {
    "binance": "Binance 💠", "bybit": "باي بيت 👑", "master_iq": "ماستر عراقي 👍",
    "sham_cash": "شام كاش ⬇️", "asiacell": "آسياسيل ❌", "zain_cash": "زين كاش ◀️",
    "tonkeeper": "تون كيبر ⚡️", "usdt": "USDT ⬅️", "gram_ton": "GRAM (TON) 🤝",
    "eg_orange": "اورنج كاش 🟠", "eg_vodafone": "فودافون كاش 🔴",
    "eg_etisalat": "اتصالات كاش 🟢", "eg_wepay": "وي باي 🟣",
    "eg_instapay": "إنستا باي ⚡"
}

EG_TZ = timezone(timedelta(hours=2))
LIVE_RATES = {"vf": 0.0, "ip": 0.0, "updated": "جاري التحديث..."}

def load_d():
    d = {"users": {}, "biz_map": {}, "banned_bot_users": [], "global_locks": {"payment": True, "transfer": True, "rates": True, "antidel": True}}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f: d.update(json.load(f))
    return d

def save_d(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=2)

def _read_json(req):
    with urllib.request.urlopen(req, timeout=6) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))

def fetch_p2p(pay_type):
    try:
        host = "p2p.binance" + ".com"
        path = "/bapi/c2c/v2/friendly/c2c/adv/search"
        u = "https://" + host + path
        payload = {"fiat": "EGP", "page": 1, "rows": 5, "tradeType": "BUY", "asset": "USDT", "countries": [], "proMerchantAds": False, "shieldMerchantAds": False, "publisherType": None, "payTypes": [pay_type]}
        headers = {"Content-Type": "application/json", "Accept": "*/*", "Accept-Encoding": "identity", "Origin": "https://" + host, "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "clienttype": "web", "lang": "ar"}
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

def update_binance_rates(data):
    vf = fetch_p2p("Vodafonecash") or fetch_okx_p2p("Vodafone+Cash")
    ip = fetch_p2p("InstaPay") or fetch_okx_p2p("InstaPay")
    fb = float(data.get("manual_usdt_rate", 50.0))
    if vf and vf > 0: LIVE_RATES["vf"] = vf
    elif LIVE_RATES.get("vf", 0) <= 0: LIVE_RATES["vf"] = fb
    if ip and ip > 0: LIVE_RATES["ip"] = ip
    elif LIVE_RATES.get("ip", 0) <= 0: LIVE_RATES["ip"] = fb
    LIVE_RATES["updated"] = datetime.now(EG_TZ).strftime("%I:%M:%S %p")
    return LIVE_RATES

def get_usdt(data):
    val = LIVE_RATES.get("vf", 0.0)
    return val if val > 0 else float(data.get("manual_usdt_rate", 50.0))
