import os, json, time, threading, urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from config import *

class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
    def do_OPTIONS(self): self.send_response(200); self.end_headers()

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 7860), H).serve_forever(), daemon=True).start()

data = load_d()
st_adm, msg_cache = {}, {}

def tg_api(method, payload):
    u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/{method}"
    req = urllib.request.Request(u, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return json.loads(r.read().decode())
    except Exception as ex:
        print("API Err:", ex); return {}

def get_panel(fn):
    t, btns = fn(data)
    t_html = t.replce("**", "") 
    kb = {"inline_keyboard": [[{"text": b.text, "callback_data": b.data.decode() if isinstance(b.data, bytes) else b.data} for b in r] for r in btns]}
    return t_html, kb

def send_msg(cid, txt, kb=None, biz=None, pm="HTML"):
    p = {"chat_id": cid, "text": txt, "parse_mode": pm}
    if kb: p["reply_markup"] = kb
    if biz: p["business_connection_id"] = biz
    return tg_api("sendMessage", p)

def edit_msg(cid, mid, txt, kb=None, biz=None, pm="HTML"):
    p = {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": pm}
    if kb: p["reply_markup"] = kb
    if biz: p["business_connection_id"] = biz
    return tg_api("editMessageText", p)

def handle_biz(m):
    if not data["active"]: return
    biz, cid, mid = m.get("business_connection_id"), m["chat"]["id"], m["message_id"]
    uid = m.get("from", {}).get("id")
    txt = (m.get("text") or "").strip()
    if uid != ADMIN_ID:
        msg_cache[f"{cid}_{mid}"] = {"name": m.get("from", {}).get("first_name", ""), "id": uid, "text": txt or "[ميديا]"}
        if uid in data["muted_users"] or any(b in txt for b in data["banned_words"]):
            tg_api("deleteBusinessMessages", {"business_connection_id": biz, "message_ids": [mid]}); return
        if uid not in data["welcomed_users"]:
            data["welcomed_users"].append(uid); save_d(data)
            if data["welcome_active"]: send_msg(cid, data["welcome_msg"], biz=biz)
    if not txt: return
    if data["payment_active"] and data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة", "كاشك"]):
        items = [f"🔹 <b>{PAY_GW.get(k, k)}</b>\n<code>{v.strip()}</code>" for k, v in data["payments"].items() if v.strip()]
        if items: send_msg(cid, "💳 <b>طرق الدفع المتاحة (اضغط للنسخ):</b>\n\n" + "\n\n".join(items), biz=biz); return
    ct = txt.lower().replace("usdt", "$").replace("دولار", "$").strip()
    if "$" in ct:
        try:
            usd = float(ct.replace("$", "").strip())
            update_binance_rates(data)
            vf, ip = LIVE_RATES.get("vf", get_usdt(data)), LIVE_RATES.get("ip", get_usdt(data))
            msg = f"💵 <b>حساب {usd:g}$ بسعر المنصة:</b>\n\n🔴 <b>فودافون كاش:</b> <code>{round(usd*vf,2):g}</code> ج <i>({vf})</i>\n🟣 <b>إنستا باي:</b> <code>{round(usd*ip,2):g}</code> ج <i>({ip})</i>\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
            send_msg(cid, msg, kb={"inline_keyboard": [[{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{usd}"}]]}, biz=biz); return
        except Exception: pass
    if data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
            ph, am = ls[0], ls[1]
            kb = {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}
            send_msg(cid, f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> ج\n👇 اضغط لنسخ الكود:", kb=kb, biz=biz); return
    if txt in data["auto_replies"]: send_msg(cid, data["auto_replies"][txt], biz=biz); return
    if uid == ADMIN_ID and any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
        try: edit_msg(cid, mid, f"{txt} = <b>{eval(txt)}</b>", biz=biz)
        except Exception: pass

def handle_cb(cb):
    cid_q, uid, c = cb["id"], cb["from"]["id"], cb.get("data", "")
    m = cb.get("message", {})
    cid, mid, biz = m.get("chat", {}).get("id"), m.get("message_id"), m.get("business_connection_id")
    if c.startswith("refusd_"):
        usd = float(c[7:])
        tg_api("answerCallbackQuery", {"callback_query_id": cid_q, "text": "⏳ جاري التحديث..."})
        update_binance_rates(data)
        vf, ip = LIVE_RATES.get("vf", get_usdt(data)), LIVE_RATES.get("ip", get_usdt(data))
        msg = f"💵 <b>حساب {usd:g}$ بسعر المنصة:</b>\n\n🔴 <b>فودافون كاش:</b> <code>{round(usd*vf,2):g}</code> ج <i>({vf})</i>\n🟣 <b>إنستا باي:</b> <code>{round(usd*ip,2):g}</code> ج <i>({ip})</i>\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
        edit_msg(cid, mid, msg, kb={"inline_keyboard": [[{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{usd}"}]]}, biz=biz); return
    tg_api("answerCallbackQuery", {"callback_query_id": cid_q})
    if uid != ADMIN_ID: return
    if c == "main_menu": st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "toggle_bot": data["active"] = not data["active"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "menu_payment": st_adm.pop(ADMIN_ID, None); t, kb = get_panel(pay_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "toggle_payment_sec": data["payment_active"] = not data["payment_active"]; save_d(data); t, kb = get_panel(pay_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "pay_eg_networks": st_adm.pop(ADMIN_ID, None); t, kb = get_panel(eg_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c.startswith("pay_"):
        k = c[4:]; cur = data["payments"].get(k, "فارغ"); bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"💳 <b>{PAY_GW[k]}</b>\n<code>{cur}</code>", {"inline_keyboard": [[{"text": "✏️ تعديل", "callback_data": f"setpay_{k}"}, {"text": "🗑️ حذف", "callback_data": f"delpay_{k}"}], [{"text": "رجوع ↩️", "callback_data": bk}]]})
    elif c.startswith("setpay_"):
        k = c[7:]; st_adm[ADMIN_ID] = f"wait_pay_{k}"; bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"💭 أرسل البيانات لـ <b>{PAY_GW[k]}</b>:", {"inline_keyboard": [[{"text": "إلغاء ❌", "callback_data": bk}]]})
    elif c.startswith("delpay_"): k = c[7:]; data["payments"].pop(k, None); save_d(data); t, kb = get_panel(eg_ui if k.startswith("eg_") else pay_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "toggle_transfer": data["transfer_active"] = not data["transfer_active"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "menu_replies":
        reps = data.get("auto_replies", {})
        rt = "\n\n".join([f"🔹 <b>{k}:</b> {v}" for k, v in reps.items()]) if reps else "لا توجد ردود."
        edit_msg(cid, mid, f"⚙️ <b>الردود ({len(reps)}):</b>\n\n{rt}", {"inline_keyboard": [[{"text": "➕ إضافة", "callback_data": "add_reply"}, {"text": "🗑️ مسح", "callback_data": "clear_replies"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "add_reply": st_adm[ADMIN_ID] = "wait_trigger"; edit_msg(cid, mid, "✍️ ابعت الكلمة:")
    elif c == "clear_replies": data["auto_replies"] = {}; save_d(data); t, kb = get_panel(main_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "menu_welcome": edit_msg(cid, mid, f"⚠️ الترحيب ({'✅' if data['welcome_active'] else '❌'}):\n<code>{data['welcome_msg']}</code>", {"inline_keyboard": [[{"text": "تفعيل/تعطيل", "callback_data": "toggle_welcome"}, {"text": "✏️ تعديل", "callback_data": "edit_welcome"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "toggle_welcome": data["welcome_active"] = not data["welcome_active"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(cid, mid, t, kb, pm="Markdown")
    elif c == "edit_welcome": st_adm[ADMIN_ID] = "wait_welcome"; edit_msg(cid, mid, "✍️ ابعت نص الترحيب:")
    elif c == "currency_rates":
        update_binance_rates(data)
        msg = f"💲 <b>أسعار USDT:</b>\n🔴 كاش: <code>{LIVE_RATES['vf']}</code> ج\n🟣 إنستا باي: <code>{LIVE_RATES['ip']}</code> ج\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
        edit_msg(cid, mid, msg, {"inline_keyboard": [[{"text": "🔄 تحديث", "callback_data": "currency_rates"}, {"text": "✏️ يدوي", "callback_data": "edit_usdt"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "edit_usdt": st_adm[ADMIN_ID] = "wait_usdt"; edit_msg(cid, mid, "✍️ ابعت السعر:")
    elif c == "toggle_antidel": data["anti_delete"] = not data["anti_delete"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(cid, mid, t, kb, pm="Markdown")

def handle_msg(m):
    cid, uid, txt = m["chat"]["id"], m.get("from", {}).get("id"), (m.get("text") or "").strip()
    if not txt: return
    ls = [l.strip() for l in txt.splitlines() if l.strip()]
    if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
        ph, am = ls[0], ls[1]
        kb = {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}
        send_msg(cid, f"📲 <b>أكواد التحويل:</b> <code>{ph}</code> | <code>{am}</code> ج", kb=kb); return
    if uid != ADMIN_ID: return
    if txt == "/start": st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(cid, t, kb, pm="html"); return
    st = st_adm.get(ADMIN_ID)
    if not st: return
    if st.startswith("wait_pay_"):
        k = st[9:]; data["payments"][k] = txt; save_d(data); st_adm.pop(ADMIN_ID, None)
        send_msg(cid, "✅ تم الحفظ.", {"inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": "pay_eg_networks" if k.startswith("eg_") else "menu_payment"}]]})
    elif st == "wait_trigger": st_adm["tmp"] = txt; st_adm[ADMIN_ID] = "wait_resp"; send_msg(cid, "✍️ ابعت الرد:")
    elif st == "wait_resp": data["auto_replies"][st_adm.pop("tmp")] = txt; save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(cid, "✅ تم!", kb, pm="Markdown")
    elif st == "wait_welcome": data["welcome_msg"] = txt; save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(cid, "✅ تم!", kb, pm="Markdown")
    elif st == "wait_usdt": data["manual_usdt_rate"] = float(txt); save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(cid, "✅ تم!", kb, pm="Markdown")

threading.Thread(target=lambda: [update_binance_rates(data) or time.sleep(5) for _ in iter(int, 1)], daemon=True).start()
tg_api("deleteWebhook", {"drop_pending_updates": True})
print("BOT READY!")
offset = 0
while True:
    res = tg_api("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query", "business_message", "edited_business_message", "deleted_business_messages"]})
    for u in res.get("result", []):
        offset = u["update_id"] + 1
        try:
            if "message" in u: handle_msg(u["message"])
            elif "callback_query" in u: handle_cb(u["callback_query"])
            elif "business_message" in u: handle_biz(u["business_message"])
            elif "deleted_business_messages" in u and data["active"] and data["anti_delete"]:
                dm = u["deleted_business_messages"]
                for mid in dm.get("message_ids", []):
                    inf = msg_cache.pop(f"{dm['chat']['id']}_{mid}", None)
                    if inf: send_msg(ADMIN_ID, f"🗑️ <b>محذوفة:</b> {inf['name']}\n💬 {inf['text']}")
        except Exception as e: print("Err:", e)
