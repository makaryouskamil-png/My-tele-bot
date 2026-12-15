import os, json, time, threading, urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from config import *

class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
    def do_OPTIONS(self): self.send_response(200); self.end_headers()

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 7860), H).serve_forever(), daemon=True).start()

db = load_d()
if "users" not in db: db["users"] = {}
if "biz_map" not in db: db["biz_map"] = {}
st_usr, msg_cache = {}, {}

def get_u(uid):
    u = str(uid)
    if u not in db["users"]:
        db["users"][u] = {
            "active": True, "welcome_active": False, "welcome_msg": "أهلاً بيك 👋",
            "welcomed_users": [], "auto_replies": {}, "muted_users": [], "banned_words": [],
            "payment_active": True, "payments": {}, "transfer_active": True,
            "manual_usdt_rate": 50.0, "anti_delete": True
        }
        save_d(db)
    return db["users"][u]

def tg_api(method, payload):
    u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/{method}"
    req = urllib.request.Request(u, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return json.loads(r.read().decode())
    except Exception: return {}

def send_msg(cid, txt, kb=None, biz=None):
    p = {"chat_id": cid, "text": txt, "parse_mode": "HTML"}
    if kb: p["reply_markup"] = kb
    if biz: p["business_connection_id"] = biz
    return tg_api("sendMessage", p)

def edit_msg(cid, mid, txt, kb=None, biz=None):
    p = {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML"}
    if kb: p["reply_markup"] = kb
    if biz: p["business_connection_id"] = biz
    return tg_api("editMessageText", p)

def user_panel(u_data):
    s = "مفعّل ✅" if u_data["active"] else "معطّل ❌"
    t = f"🎛️ <b>لوحة التحكم الخاصة بك</b>\n💎 الحالة: {s}\n\n💡 <i>اربط البوت من: الإعدادات ⬅️ Telegram Business ⬅️ Chatbots</i>"
    kb = {"inline_keyboard": [
        [{"text": "التفعيل والتعطيل 👑", "callback_data": "toggle_bot"}],
        [{"text": "الردود التلقائية ⚙️", "callback_data": "menu_replies"}, {"text": "رسالة الترحيب ⚠️", "callback_data": "menu_welcome"}],
        [{"text": "طرق الدفع 💳", "callback_data": "menu_payment"}, {"text": "أسعار العملات 💲", "callback_data": "currency_rates"}],
        [{"text": f"أكواد التحويل ({'✅' if u_data['transfer_active'] else '❌'})", "callback_data": "toggle_transfer"}, {"text": f"رصد الحذف ({'✅' if u_data['anti_delete'] else '❌'})", "callback_data": "toggle_antidel"}]
    ]}
    return t, kb

def get_owner_by_biz(biz_id):
    if biz_id in db["biz_map"]: return db["biz_map"][biz_id]
    res = tg_api("getBusinessConnection", {"business_connection_id": biz_id})
    owner = res.get("result", {}).get("user", {}).get("id")
    if owner:
        db["biz_map"][biz_id] = str(owner)
        save_d(db)
        return str(owner)
    return None

def handle_biz(m):
    biz = m.get("business_connection_id")
    owner_id = get_owner_by_biz(biz)
    if not owner_id: return
    u_data = get_u(owner_id)
    if not u_data["active"]: return

    cid, mid = m["chat"]["id"], m["message_id"]
    uid = str(m.get("from", {}).get("id"))
    txt = (m.get("text") or "").strip()

    if uid != owner_id:
        msg_cache[f"{cid}_{mid}"] = {"owner": owner_id, "name": m.get("from", {}).get("first_name", ""), "id": uid, "text": txt or "[ميديا]"}
        if uid not in u_data["welcomed_users"]:
            u_data["welcomed_users"].append(uid); save_d(db)
            if u_data["welcome_active"]: send_msg(cid, u_data["welcome_msg"], biz=biz)

    if not txt: return

    if u_data["payment_active"] and u_data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة", "كاشك"]):
        items = [f"🔹 <b>{PAY_GW.get(k, k)}</b>\n<code>{v.strip()}</code>" for k, v in u_data["payments"].items() if v.strip()]
        if items: send_msg(cid, "💳 <b>طرق الدفع المتاحة (اضغط على الكود للنسخ):</b>\n\n" + "\n\n".join(items), biz=biz); return

    ct = txt.lower().replace("usdt", "$").replace("دولار", "$").strip()
    if "$" in ct:
        try:
            usd = float(ct.replace("$", "").strip())
            update_binance_rates(u_data)
            vf, ip = LIVE_RATES.get("vf", get_usdt(u_data)), LIVE_RATES.get("ip", get_usdt(u_data))
            msg = f"💵 <b>حساب {usd:g}$ بسعر المنصة:</b>\n\n🔴 <b>فودافون كاش:</b> <code>{round(usd*vf,2):g}</code> ج <i>({vf})</i>\n🟣 <b>إنستا باي:</b> <code>{round(usd*ip,2):g}</code> ج <i>({ip})</i>\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
            send_msg(cid, msg, kb={"inline_keyboard": [[{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{owner_id}_{usd}"}]]}, biz=biz); return
        except Exception: pass

    if u_data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
            ph, am = ls[0], ls[1]
            kb = {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}
            send_msg(cid, f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> ج\n👇 اضغط لنسخ الكود تلقائياً:", kb=kb, biz=biz); return

    if txt in u_data["auto_replies"]:
        send_msg(cid, u_data["auto_replies"][txt], biz=biz); return

    if uid == owner_id and any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
        try: edit_msg(cid, mid, f"{txt} = <b>{eval(txt)}</b>", biz=biz)
        except Exception: pass
def handle_cb(cb):
    cid_q, uid, c = cb["id"], str(cb["from"]["id"]), cb.get("data", "")
    m = cb.get("message", {})
    cid, mid, biz = m.get("chat", {}).get("id"), m.get("message_id"), m.get("business_connection_id")

    if c.startswith("refusd_"):
        _, owner_id, usd_s = c.split("_")
        usd = float(usd_s)
        u_data = get_u(owner_id)
        tg_api("answerCallbackQuery", {"callback_query_id": cid_q, "text": "⏳ جاري تحديث السعر..."})
        update_binance_rates(u_data)
        vf, ip = LIVE_RATES.get("vf", get_usdt(u_data)), LIVE_RATES.get("ip", get_usdt(u_data))
        msg = f"💵 <b>حساب {usd:g}$ بسعر المنصة:</b>\n\n🔴 <b>فودافون كاش:</b> <code>{round(usd*vf,2):g}</code> ج <i>({vf})</i>\n🟣 <b>إنستا باي:</b> <code>{round(usd*ip,2):g}</code> ج <i>({ip})</i>\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
        edit_msg(cid, mid, msg, kb={"inline_keyboard": [[{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{owner_id}_{usd}"}]]}, biz=biz); return

    tg_api("answerCallbackQuery", {"callback_query_id": cid_q})
    u_data = get_u(uid)

    if c == "main_menu": st_usr.pop(uid, None); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_bot": u_data["active"] = not u_data["active"]; save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_transfer": u_data["transfer_active"] = not u_data["transfer_active"]; save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_antidel": u_data["anti_delete"] = not u_data["anti_delete"]; save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_payment":
        st_usr.pop(uid, None)
        _, btns = pay_ui(u_data)
        kb = {"inline_keyboard": [[{"text": b.text, "callback_data": b.data.decode()} for b in r] for r in btns]}
        edit_msg(cid, mid, "💳 <b>طرق الدفع الخاصة بك:</b>\nاختار الوسيلة لإضافة أو تعديل الكود:", kb)
    elif c == "toggle_payment_sec": u_data["payment_active"] = not u_data["payment_active"]; save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "pay_eg_networks":
        _, btns = eg_ui(u_data)
        kb = {"inline_keyboard": [[{"text": b.text, "callback_data": b.data.decode()} for b in r] for r in btns]}
        edit_msg(cid, mid, "🇪🇬 <b>الشبكات المصرية:</b>", kb)
    elif c.startswith("pay_"):
        k = c[4:]; cur = u_data["payments"].get(k, "فارغ"); bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"💳 <b>{PAY_GW[k]}</b>\n<code>{cur}</code>", {"inline_keyboard": [[{"text": "✏️ تعديل", "callback_data": f"setpay_{k}"}, {"text": "🗑️ حذف", "callback_data": f"delpay_{k}"}], [{"text": "رجوع ↩️", "callback_data": bk}]]})
    elif c.startswith("setpay_"):
        k = c[7:]; st_usr[uid] = f"wait_pay_{k}"; bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"💭 أرسل الكود/الرقم لـ <b>{PAY_GW[k]}</b> الآن:", {"inline_keyboard": [[{"text": "إلغاء ❌", "callback_data": bk}]]})
    elif c.startswith("delpay_"): k = c[7:]; u_data["payments"].pop(k, None); save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_replies":
        reps = u_data.get("auto_replies", {})
        rt = "\n\n".join([f"🔹 <b>الكلمة:</b> <code>{k}</code>\n💬 <b>الرد:</b> {v}" for k, v in reps.items()]) if reps else "لا توجد ردود مضافة حالياً."
        edit_msg(cid, mid, f"⚙️ <b>ردودك التلقائية ({len(reps)}):</b>\n\n{rt}", {"inline_keyboard": [[{"text": "➕ إضافة رد", "callback_data": "add_reply"}, {"text": "🗑️ مسح الكل", "callback_data": "clear_replies"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "add_reply": st_usr[uid] = "wait_trigger"; edit_msg(cid, mid, "✍️ ابعت الكلمة المفتاحية:")
    elif c == "clear_replies": u_data["auto_replies"] = {}; save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_welcome":
        edit_msg(cid, mid, f"⚠️ الترحيب ({'✅' if u_data['welcome_active'] else '❌'}):\n<code>{u_data['welcome_msg']}</code>", {"inline_keyboard": [[{"text": "تفعيل/تعطيل", "callback_data": "toggle_welcome"}, {"text": "✏️ تعديل", "callback_data": "edit_welcome"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "toggle_welcome": u_data["welcome_active"] = not u_data["welcome_active"]; save_d(db); t, kb = user_panel(u_data); edit_msg(cid, mid, t, kb)
    elif c == "edit_welcome": st_usr[uid] = "wait_welcome"; edit_msg(cid, mid, "✍️ ابعت نص الترحيب:")
    elif c == "currency_rates":
        update_binance_rates(u_data)
        msg = f"💲 <b>أسعار USDT اللحظية:</b>\n🔴 كاش: <code>{LIVE_RATES['vf']}</code> ج\n🟣 إنستا باي: <code>{LIVE_RATES['ip']}</code> ج\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
        edit_msg(cid, mid, msg, {"inline_keyboard": [[{"text": "🔄 تحديث", "callback_data": "currency_rates"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})

def handle_msg(m):
    cid, uid, txt = m["chat"]["id"], str(m.get("from", {}).get("id")), (m.get("text") or "").strip()
    if not txt: return
    u_data = get_u(uid)

    ls = [l.strip() for l in txt.splitlines() if l.strip()]
    if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
        ph, am = ls[0], ls[1]
        kb = {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}
        send_msg(cid, f"📲 <b>أكواد التحويل:</b> <code>{ph}</code> | <code>{am}</code> ج", kb=kb); return

    if txt == "/start":
        st_usr.pop(uid, None); t, kb = user_panel(u_data); send_msg(cid, t, kb); return

    st = st_usr.get(uid)
    if not st: return
    if st.startswith("wait_pay_"):
        k = st[9:]; u_data["payments"][k] = txt; save_d(db); st_usr.pop(uid, None)
        send_msg(cid, "✅ تم حفظ بيانات المحفظة.", {"inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": "pay_eg_networks" if k.startswith("eg_") else "menu_payment"}]]})
    elif st == "wait_trigger": st_usr[f"{uid}_tmp"] = txt; st_usr[uid] = "wait_resp"; send_msg(cid, "✍️ ابعت الرد:")
    elif st == "wait_resp": u_data["auto_replies"][st_usr.pop(f"{uid}_tmp")] = txt; save_d(db); st_usr.pop(uid, None); t, kb = user_panel(u_data); send_msg(cid, "✅ تم حفظ الرد!", kb)
    elif st == "wait_welcome": u_data["welcome_msg"] = txt; save_d(db); st_usr.pop(uid, None); t, kb = user_panel(u_data); send_msg(cid, "✅ تم!", kb)

threading.Thread(target=lambda: [update_binance_rates(db) or time.sleep(5) for _ in iter(int, 1)], daemon=True).start()
tg_api("deleteWebhook", {"drop_pending_updates": True})
print("MULTI-USER BOT READY!")
offset = 0
while True:
    res = tg_api("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query", "business_connection", "business_message", "deleted_business_messages"]})
    for u in res.get("result", []):
        offset = u["update_id"] + 1
        try:
            if "business_connection" in u:
                bc = u["business_connection"]
                db["biz_map"][bc["id"]] = str(bc["user"]["id"]); save_d(db)
            elif "message" in u: handle_msg(u["message"])
            elif "callback_query" in u: handle_cb(u["callback_query"])
            elif "business_message" in u: handle_biz(u["business_message"])
            elif "deleted_business_messages" in u:
                dm = u["deleted_business_messages"]
                for mid in dm.get("message_ids", []):
                    inf = msg_cache.pop(f"{dm['chat']['id']}_{mid}", None)
                    if inf and get_u(inf["owner"])["anti_delete"]:
                        send_msg(int(inf["owner"]), f"🗑️ <b>رسالة محذوفة في حسابك:</b>\n👤 {inf['name']}\n💬 <code>{inf['text']}</code>")
        except Exception as e: print("Err:", e)
