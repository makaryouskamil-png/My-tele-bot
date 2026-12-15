import os, json, time, threading, urllib.request
from datetime import datetime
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
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode())
    except Exception:
        return {}

def build_kb(rows):
    return {"inline_keyboard": [[{"text": b.text, "callback_data": b.data.decode() if isinstance(b.data, bytes) else b.data} for b in row] for row in rows]}

def get_panel(fn):
    t, btns = fn(data)
    return t.replace("**", "*"), build_kb(btns)

def send_msg(chat_id, text, kb=None, biz_id=None, parse_mode="Markdown"):
    p = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
    if kb: p["reply_markup"] = kb
    if biz_id: p["business_connection_id"] = biz_id
    return tg_api("sendMessage", p)

def edit_msg(chat_id, msg_id, text, kb=None, biz_id=None, parse_mode="Markdown"):
    p = {"chat_id": chat_id, "message_id": msg_id, "text": text, "parse_mode": parse_mode}
    if kb: p["reply_markup"] = kb
    if biz_id: p["business_connection_id"] = biz_id
    return tg_api("editMessageText", p)

def handle_biz_message(m):
    if not data["active"]: return
    biz_id = m.get("business_connection_id")
    chat_id = m["chat"]["id"]
    msg_id = m["message_id"]
    sender = m.get("from", {})
    sender_id = sender.get("id")
    txt = (m.get("text") or "").strip()

    if sender_id != ADMIN_ID:
        msg_cache[f"{chat_id}_{msg_id}"] = {"name": sender.get("first_name", ""), "id": sender_id, "text": txt or "[ميديا]"}
        if len(msg_cache) > 2000: msg_cache.pop(next(iter(msg_cache)))
        if sender_id in data["muted_users"] or any(b in txt for b in data["banned_words"]):
            tg_api("deleteBusinessMessages", {"business_connection_id": biz_id, "message_ids": [msg_id]})
            return
        if sender_id not in data["welcomed_users"]:
            data["welcomed_users"].append(sender_id); save_d(data)
            if data["welcome_active"]:
                send_msg(chat_id, data["welcome_msg"], biz_id=biz_id, parse_mode="HTML")

    if not txt: return

    # 1. طرق الدفع (نسخ الكود فقط)
    if data["payment_active"] and data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة", "كاشك"]):
        items = [f"🔹 <b>{PAY_GW.get(k, k)}</b>\n<code>{v.strip()}</code>" for k, v in data["payments"].items() if v.strip()]
        if items:
            send_msg(chat_id, "💳 <b>طرق الدفع المتاحة (اضغط على الكود للنسخ):</b>\n\n" + "\n\n".join(items), biz_id=biz_id, parse_mode="HTML")
            return

    # 2. حاسبة الدولار بسعر المنصة + زرار تحديث
    clean_t = txt.lower().replace("usdt", "$").replace("دولار", "$").strip()
    if "$" in clean_t:
        num_str = clean_t.replace("$", "").strip()
        try:
            usd = float(num_str)
            update_binance_rates(data)
            vf_r, ip_r = LIVE_RATES.get("vf", get_usdt(data)), LIVE_RATES.get("ip", get_usdt(data))
            msg = f"💵 <b>حساب {usd:g}$ بسعر المنصة اللحظي:</b>\n\n🔴 <b>فودافون كاش:</b> <code>{round(usd * vf_r, 2):g}</code> جنيه <i>(الدولار: {vf_r})</i>\n🟣 <b>إنستا باي:</b> <code>{round(usd * ip_r, 2):g}</code> جنيه <i>(الدولار: {ip_r})</i>\n🕒 <b>التحديث:</b> <code>{LIVE_RATES.get('updated', 'الآن')}</code>"
            kb = {"inline_keyboard": [[{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{usd}"}]]}
            send_msg(chat_id, msg, kb=kb, biz_id=biz_id, parse_mode="HTML")
            return
        except Exception:
            pass

    # 3. أكواد التحويل بأزرار النسخ التلقائي المباشر
    if data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
            ph, am = ls[0], ls[1]
            kb = {"inline_keyboard": [
                [{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}],
                [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}],
                [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]
            ]}
            send_msg(chat_id, f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> جنيه\n👇 اضغط على الزرار لنسخ الكود تلقائياً:", kb=kb, biz_id=biz_id, parse_mode="HTML")
            return

    # 4. الردود التلقائية
    if txt in data["auto_replies"]:
        send_msg(chat_id, data["auto_replies"][txt], biz_id=biz_id, parse_mode="HTML")
        return

    # 5. الآلة الحاسبة لرسائلك
    if sender_id == ADMIN_ID and any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
        try:
            edit_msg(chat_id, msg_id, f"{txt} = <b>{eval(txt)}</b>", biz_id=biz_id, parse_mode="HTML")
        except Exception:
            pass
def handle_callback(cb):
    cid = cb["id"]
    uid = cb["from"]["id"]
    c = cb.get("data", "")
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    msg_id = msg.get("message_id")
    biz_id = msg.get("business_connection_id")

    if c.startswith("refusd_"):
        usd = float(c[7:])
        tg_api("answerCallbackQuery", {"callback_query_id": cid, "text": "⏳ جاري تحديث السعر من المنصة..."})
        update_binance_rates(data)
        vf_r, ip_r = LIVE_RATES.get("vf", get_usdt(data)), LIVE_RATES.get("ip", get_usdt(data))
        txt = f"💵 <b>حساب {usd:g}$ بسعر المنصة اللحظي:</b>\n\n🔴 <b>فودافون كاش:</b> <code>{round(usd * vf_r, 2):g}</code> جنيه <i>(الدولار: {vf_r})</i>\n🟣 <b>إنستا باي:</b> <code>{round(usd * ip_r, 2):g}</code> جنيه <i>(الدولار: {ip_r})</i>\n🕒 <b>التحديث:</b> <code>{LIVE_RATES.get('updated', 'الآن')}</code>"
        kb = {"inline_keyboard": [[{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{usd}"}]]}
        edit_msg(chat_id, msg_id, txt, kb=kb, biz_id=biz_id, parse_mode="HTML")
        return

    if uid != ADMIN_ID:
        tg_api("answerCallbackQuery", {"callback_query_id": cid})
        return

    tg_api("answerCallbackQuery", {"callback_query_id": cid})
    if c == "main_menu":
        st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "toggle_bot":
        data["active"] = not data["active"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "menu_payment":
        st_adm.pop(ADMIN_ID, None); t, kb = get_panel(pay_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "toggle_payment_sec":
        data["payment_active"] = not data["payment_active"]; save_d(data); t, kb = get_panel(pay_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "pay_eg_networks":
        st_adm.pop(ADMIN_ID, None); t, kb = get_panel(eg_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c.startswith("pay_"):
        k = c[4:]; cur = data["payments"].get(k, "فارغ")
        bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        kb = {"inline_keyboard": [[{"text": "✏️ تعديل", "callback_data": f"setpay_{k}"}, {"text": "🗑️ حذف", "callback_data": f"delpay_{k}"}], [{"text": "رجوع ↩️", "callback_data": bk}]]}
        edit_msg(chat_id, msg_id, f"💳 <b>{PAY_GW[k]}</b>\n<code>{cur}</code>", kb, parse_mode="HTML")
    elif c.startswith("setpay_"):
        k = c[7:]; st_adm[ADMIN_ID] = f"wait_pay_{k}"
        bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(chat_id, msg_id, f"💭 أرسل البيانات لـ <b>{PAY_GW[k]}</b> الآن:", {"inline_keyboard": [[{"text": "إلغاء ❌", "callback_data": bk}]]}, parse_mode="HTML")
    elif c.startswith("delpay_"):
        k = c[7:]; data["payments"].pop(k, None); save_d(data)
        t, kb = get_panel(eg_ui if k.startswith("eg_") else pay_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "toggle_transfer":
        data["transfer_active"] = not data["transfer_active"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "menu_replies":
        reps = data.get("auto_replies", {})
        rep_txt = "\n\n".join([f"🔹 <b>الكلمة:</b> <code>{k}</code>\n💬 <b>الرد:</b> {v}" for k, v in reps.items()]) if reps else "لا توجد ردود مضافة حالياً."
        kb = {"inline_keyboard": [[{"text": "➕ إضافة رد", "callback_data": "add_reply"}, {"text": "🗑️ مسح الكل", "callback_data": "clear_replies"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]}
        edit_msg(chat_id, msg_id, f"⚙️ <b>الردود التلقائية ({len(reps)}):</b>\n\n{rep_txt}", kb, parse_mode="HTML")
    elif c == "add_reply":
        st_adm[ADMIN_ID] = "wait_trigger"; edit_msg(chat_id, msg_id, "✍️ ابعت الكلمة المفتاحية:")
    elif c == "clear_replies":
        data["auto_replies"] = {}; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "menu_welcome":
        kb = {"inline_keyboard": [[{"text": "تفعيل/تعطيل", "callback_data": "toggle_welcome"}, {"text": "✏️ تعديل", "callback_data": "edit_welcome"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]}
        edit_msg(chat_id, msg_id, f"⚠️ الترحيب ({'✅' if data['welcome_active'] else '❌'}):\n<code>{data['welcome_msg']}</code>", kb, parse_mode="HTML")
    elif c == "toggle_welcome":
        data["welcome_active"] = not data["welcome_active"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "edit_welcome":
        st_adm[ADMIN_ID] = "wait_welcome"; edit_msg(chat_id, msg_id, "✍️ ابعت نص الترحيب:")
    elif c == "currency_rates":
        update_binance_rates(data)
        txt = f"💲 <b>أسعار USDT اللحظية (Binance P2P):</b>\n\n🔴 <b>فودافون كاش:</b> <code>{LIVE_RATES['vf']}</code> جنيه\n🟣 <b>إنستا باي:</b> <code>{LIVE_RATES['ip']}</code> جنيه\n🕒 <b>التحديث:</b> <code>{LIVE_RATES.get('updated', 'الآن')}</code>\n⚙️ <b>الاحتياطي:</b> <code>{data.get('manual_usdt_rate', 50.0)}</code> جنيه"
        kb = {"inline_keyboard": [[{"text": "🔄 تحديث الآن", "callback_data": "currency_rates"}, {"text": "✏️ سعر يدوي", "callback_data": "edit_usdt"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]}
        edit_msg(chat_id, msg_id, txt, kb, parse_mode="HTML")
    elif c == "edit_usdt":
        st_adm[ADMIN_ID] = "wait_usdt"; edit_msg(chat_id, msg_id, "✍️ ابعت السعر الاحتياطي:")
    elif c == "menu_muted":
        kb = {"inline_keyboard": [[{"text": "➕ كتم ID", "callback_data": "add_mute"}, {"text": "🗑️ مسح", "callback_data": "clear_mute"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]}
        edit_msg(chat_id, msg_id, f"🔇 المكتومين: {len(data['muted_users'])}", kb)
    elif c == "add_mute": st_adm[ADMIN_ID] = "wait_mute"; edit_msg(chat_id, msg_id, "✍️ ابعت الـ ID:")
    elif c == "clear_mute": data["muted_users"] = []; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "menu_banned":
        kb = {"inline_keyboard": [[{"text": "➕ إضافة", "callback_data": "add_ban"}, {"text": "🗑️ مسح", "callback_data": "clear_ban"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]}
        edit_msg(chat_id, msg_id, f"🤬 الممنوعات: {', '.join(data['banned_words'])}", kb)
    elif c == "add_ban": st_adm[ADMIN_ID] = "wait_ban"; edit_msg(chat_id, msg_id, "✍️ ابعت الكلمة:")
    elif c == "clear_ban": data["banned_words"] = []; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "toggle_antidel":
        data["anti_delete"] = not data["anti_delete"]; save_d(data); t, kb = get_panel(main_ui); edit_msg(chat_id, msg_id, t, kb)
    elif c == "menu_social":
        edit_msg(chat_id, msg_id, f"💢 السوشيال:\n{data['social_links']}", {"inline_keyboard": [[{"text": "✏️ تعديل", "callback_data": "edit_social"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "edit_social": st_adm[ADMIN_ID] = "wait_social"; edit_msg(chat_id, msg_id, "✍️ ابعت الروابط:")

def handle_direct_msg(m):
    chat_id = m["chat"]["id"]
    uid = m.get("from", {}).get("id")
    txt = (m.get("text") or "").strip()
    if not txt: return

    # لو شخص بعت رقم ومبلغ في شات البوت مباشرة
    ls = [l.strip() for l in txt.splitlines() if l.strip()]
    if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
        ph, am = ls[0], ls[1]
        kb = {"inline_keyboard": [
            [{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}],
            [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}],
            [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]
        ]}
        send_msg(chat_id, f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> جنيه\n👇 اضغط على الزرار لنسخ الكود تلقائياً:", kb=kb, parse_mode="HTML")
        return

    if uid != ADMIN_ID: return
    if txt == "/start":
        st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, t, kb); return

    st = st_adm.get(ADMIN_ID)
    if not st: return
    if st.startswith("wait_pay_"):
        k = st[9:]; data["payments"][k] = txt; save_d(data); st_adm.pop(ADMIN_ID, None)
        bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        send_msg(chat_id, "✅ تم حفظ بيانات المحفظة.", {"inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": bk}]]})
    elif st == "wait_trigger": st_adm["tmp"] = txt; st_adm[ADMIN_ID] = "wait_resp"; send_msg(chat_id, "✍️ ابعت الرد:")
    elif st == "wait_resp": data["auto_replies"][st_adm.pop("tmp")] = txt; save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, "✅ تم حفظ الرد!", kb)
    elif st == "wait_welcome": data["welcome_msg"] = txt; save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, "✅ تم!", kb)
    elif st == "wait_usdt": data["manual_usdt_rate"] = float(txt); save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, "✅ تم!", kb)
    elif st == "wait_mute": data["muted_users"].append(int(txt)); save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, "✅ تم!", kb)
    elif st == "wait_ban": data["banned_words"].append(txt); save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, "✅ تم!", kb)
    elif st == "wait_social": data["social_links"] = txt; save_d(data); st_adm.pop(ADMIN_ID, None); t, kb = get_panel(main_ui); send_msg(chat_id, "✅ تم!", kb)

def rates_worker():
    while True:
        update_binance_rates(data)
        time.sleep(5)

threading.Thread(target=rates_worker, daemon=True).start()

offset = 0
print("Business Chatbot Started...")
while True:
    res = tg_api("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query", "business_message", "edited_business_message", "deleted_business_messages"]})
    for u in res.get("result", []):
        offset = u["update_id"] + 1
        try:
            if "message" in u: handle_direct_msg(u["message"])
            elif "callback_query" in u: handle_callback(u["callback_query"])
            elif "business_message" in u: handle_biz_message(u["business_message"])
            elif "edited_business_message" in u and data["active"] and data["anti_delete"]:
                em = u["edited_business_message"]
                key = f"{em['chat']['id']}_{em['message_id']}"
                if key in msg_cache and em.get("from", {}).get("id") != ADMIN_ID:
                    old = msg_cache[key]["text"]
                    new = em.get("text") or "[ميديا]"
                    if old != new:
                        msg_cache[key]["text"] = new
                        send_msg(ADMIN_ID, f"✏️ **تعديل رسالة!**\n👤 {msg_cache[key]['name']}\n📜 قبل: {old}\n🆕 بعد: {new}", parse_mode="HTML")
            elif "deleted_business_messages" in u and data["active"] and data["anti_delete"]:
                dm = u["deleted_business_messages"]
                cid = dm["chat"]["id"]
                for mid in dm.get("message_ids", []):
                    key = f"{cid}_{mid}"
                    if key in msg_cache:
                        inf = msg_cache.pop(key)
                        send_msg(ADMIN_ID, f"🗑️ **رسالة محذوفة!**\n👤 {inf['name']} (`{inf['id']}`)\n💬 {inf['text']}", parse_mode="HTML")
        except Exception as ex:
            print("Update Error:", ex)
