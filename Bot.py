import os, json, time, threading, urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from config import *

class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
    def do_OPTIONS(self): self.send_response(200); self.end_headers()

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 7860), H).serve_forever(), daemon=True).start()

db = load_d()
st_usr, msg_cache = {}, {}

VF_URL = "https://p2p.binance" + ".com/ar/trade/Vodafonecash/USDT?fiat=EGP"
IP_URL = "https://p2p.binance" + ".com/ar/trade/InstaPay/USDT?fiat=EGP"

def get_u(uid):
    u = str(uid)
    if u not in db["users"]:
        db["users"][u] = {
            "active": True, "welcome_active": False, "welcome_msg": "أهلاً بيك 👋",
            "welcomed_users": [], "auto_replies": {}, "muted_users": [], "banned_words": [],
            "payment_active": True, "payments": {}, "transfer_active": True,
            "manual_usdt_rate": 50.0, "social_links": "روابط السوشيال...",
            "bold_mode": False, "anti_delete": True
        }
        save_d(db)
    return db["users"][u]

def tg_api(method, payload):
    u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/{method}"
    req = urllib.request.Request(u, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return json.loads(r.read().decode())
    except Exception: return {}

def send_msg(cid, txt, kb=None, biz=None, entities=None):
    p = {"chat_id": cid, "text": txt}
    if entities:
        p["entities"] = entities
    else:
        p["parse_mode"] = "HTML"
    if kb: p["reply_markup"] = kb
    if biz: p["business_connection_id"] = biz
    return tg_api("sendMessage", p)

def edit_msg(cid, mid, txt, kb=None, biz=None):
    p = {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML"}
    if kb: p["reply_markup"] = kb
    if biz: p["business_connection_id"] = biz
    return tg_api("editMessageText", p)

def usd_reply_data(owner_id, usd, u_data):
    vf, ip = LIVE_RATES.get("vf", get_usdt(u_data)), LIVE_RATES.get("ip", get_usdt(u_data))
    msg = (
        f"💵 <b>حساب {usd:g}$ بسعر المنصة P2P:</b>\n\n"
        f"🔴 <b>فودافون كاش:</b> <code>{round(usd*vf, 2):g}</code> ج <i>({vf})</i>\n"
        f"🟣 <b>إنستا باي:</b> <code>{round(usd*ip, 2):g}</code> ج <i>({ip})</i>\n"
        f"🕒 <code>{LIVE_RATES.get('updated', '')}</code>"
    )
    kb = {"inline_keyboard": [
        [{"text": "🔄 تحديث السعر", "callback_data": f"refusd_{owner_id}_{usd}"}],
        [{"text": "سعر الكاش مباشر 🔴", "url": VF_URL}, {"text": "سعر الانستا مباشر 🟣", "url": IP_URL}]
    ]}
    return msg, kb

def user_panel(uid, u_data):
    s = "مفعّل ✅" if u_data["active"] else "معطّل ❌"
    t = f"🎛️ <b>لوحة التحكم الكاملة</b>\n💎 الحالة: {s}\n\n💡 <i>اربط البوت من: الإعدادات ⬅️ Telegram Business ⬅️ Chatbots</i>"
    rows = [
        [{"text": "التفعيل والتعطيل 👑", "callback_data": "toggle_bot"}],
        [{"text": "الردود التلقائية ⚙️", "callback_data": "menu_replies"}, {"text": "رسالة الترحيب ⚠️", "callback_data": "menu_welcome"}],
        [{"text": "المكتومين 🔇", "callback_data": "menu_muted"}, {"text": "الكلمات الممنوعة 🤬", "callback_data": "menu_banned"}],
        [{"text": "الإذاعة لعملائك 📢", "callback_data": "broadcast_clients"}, {"text": "السوشيال ميديا 💢", "callback_data": "menu_social"}],
        [{"text": "أسعار العملات 💲", "callback_data": "currency_rates"}, {"text": "طرق الدفع 💳", "callback_data": "menu_payment"}],
        [{"text": "الآلة الحاسبة ◀️", "callback_data": "info_calc"}, {"text": f"أكواد التحويل ({'✅' if u_data['transfer_active'] else '❌'})", "callback_data": "toggle_transfer"}],
        [{"text": f"الخط العريض ({'✅' if u_data.get('bold_mode') else '❌'})", "callback_data": "toggle_bold"}, {"text": f"رصد الحذف والتعديل ({'✅' if u_data['anti_delete'] else '❌'})", "callback_data": "toggle_antidel"}]
    ]
    if str(uid) == str(ADMIN_ID):
        rows.append([{"text": "👑 لوحة تحكم المالك (إدارة البوت والمشتركين)", "callback_data": "owner_panel"}])
    return t, {"inline_keyboard": rows}

def owner_panel_ui():
    gl = db["global_locks"]
    t = f"👑 <b>لوحة تحكم المالك</b>\n👥 إجمالي المستخدمين: <code>{len(db['users'])}</code>\n🚫 المحظورين من البوت: <code>{len(db['banned_bot_users'])}</code>"
    kb = {"inline_keyboard": [
        [{"text": f"طرق الدفع للجميع ({'✅' if gl['payment'] else '❌'})", "callback_data": "gl_payment"}, {"text": f"أكواد التحويل للجميع ({'✅' if gl['transfer'] else '❌'})", "callback_data": "gl_transfer"}],
        [{"text": f"أسعار العملات للجميع ({'✅' if gl['rates'] else '❌'})", "callback_data": "gl_rates"}, {"text": f"رصد الحذف للجميع ({'✅' if gl['antidel'] else '❌'})", "callback_data": "gl_antidel"}],
        [{"text": "🚫 حظر مستخدم ID", "callback_data": "ban_bot_user"}, {"text": "✅ فك حظر ID", "callback_data": "unban_bot_user"}],
        [{"text": "📢 إذاعة لكل مستخدمين البوت", "callback_data": "owner_broadcast"}],
        [{"text": "🔙 رجوع للوحة الرئيسية", "callback_data": "main_menu"}]
    ]}
    return t, kb
def get_owner_by_biz(biz_id):
    if biz_id in db["biz_map"]: return db["biz_map"][biz_id]
    res = tg_api("getBusinessConnection", {"business_connection_id": biz_id})
    owner = res.get("result", {}).get("user", {}).get("id")
    if owner:
        db["biz_map"][biz_id] = str(owner); save_d(db)
        return str(owner)
    return None

def handle_biz(m):
    biz = m.get("business_connection_id")
    owner_id = get_owner_by_biz(biz)
    if not owner_id or owner_id in db["banned_bot_users"]: return
    u_data = get_u(owner_id)
    if not u_data["active"]: return

    cid, mid = m["chat"]["id"], m["message_id"]
    sender = m.get("from", {})
    uid = str(sender.get("id"))
    uname = f"@{sender['username']}" if sender.get("username") else "لا يوجد يوزر"
    fname = sender.get("first_name", "مستخدم")
    txt = (m.get("text") or "").strip()

    if uid != owner_id:
        msg_cache[f"{cid}_{mid}"] = {"owner": owner_id, "name": fname, "user": uname, "id": uid, "text": txt or "[ميديا]"}
        if len(msg_cache) > 3000: msg_cache.pop(next(iter(msg_cache)))
        if int(uid) in u_data["muted_users"] or any(b in txt for b in u_data["banned_words"]):
            tg_api("deleteBusinessMessages", {"business_connection_id": biz, "message_ids": [mid]}); return
        if uid not in u_data["welcomed_users"]:
            u_data["welcomed_users"].append(uid); save_d(db)
            if u_data["welcome_active"]: send_msg(cid, u_data["welcome_msg"], biz=biz)

    if not txt: return
    gl = db["global_locks"]

    # يظهر فقط عند كتابة "طرق الدفع"
    if gl["payment"] and u_data["payment_active"] and u_data["payments"] and txt == "طرق الدفع":
        btns = [[{"text": PAY_GW.get(k, k), "callback_data": f"showpay_{owner_id}_{k}"}] for k, v in u_data["payments"].items() if v.strip()]
        if btns:
            send_msg(cid, "<b>طرق الدفع المتاحة</b>\n\nاختر الطريقة المطلوبة:", kb={"inline_keyboard": btns}, biz=biz)
            return

    if txt in ["سوشيال", "السوشيال", "روابط السوشيال"]:
        send_msg(cid, f"💢 <b>روابط التواصل:</b>\n\n{u_data.get('social_links', '')}", biz=biz); return

    ct = txt.lower().replace("usdt", "$").replace("دولار", "$").strip()
    if gl["rates"] and "$" in ct:
        try:
            usd = float(ct.replace("$", "").strip())
            update_binance_rates(u_data)
            msg, kb = usd_reply_data(owner_id, usd, u_data)
            send_msg(cid, msg, kb=kb, biz=biz)
            return
        except Exception: pass

    if gl["transfer"] and u_data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
            ph, am = ls[0], ls[1]
            kb = {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}
            send_msg(cid, f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> ج\n👇 اضغط لنسخ الكود تلقائياً:", kb=kb, biz=biz); return

    # الردود التلقائية بنفس تنسيق الخط (Mono / Bold / Italic)
    if txt in u_data["auto_replies"]:
        rep = u_data["auto_replies"][txt]
        if isinstance(rep, dict):
            send_msg(cid, rep["text"], biz=biz, entities=rep.get("entities"))
        else:
            send_msg(cid, rep, biz=biz)
        return

    if uid == owner_id:
        if any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
            try: edit_msg(cid, mid, f"{txt} = <b>{eval(txt)}</b>", biz=biz); return
            except Exception: pass
        if u_data.get("bold_mode"):
            try: edit_msg(cid, mid, f"<b>{txt}</b>", biz=biz)
            except Exception: pass
def handle_cb(cb):
    cid_q, uid, c = cb["id"], str(cb["from"]["id"]), cb.get("data", "")
    m = cb.get("message", {})
    cid, mid, biz = m.get("chat", {}).get("id"), m.get("message_id"), m.get("business_connection_id")

    if c.startswith("showpay_"):
        _, owner_id, k = c.split("_", 2)
        u_data = get_u(owner_id)
        val = u_data["payments"].get(k, "").strip()
        if not val:
            tg_api("answerCallbackQuery", {"callback_query_id": cid_q, "text": "هذه الوسيلة غير متوفرة حالياً.", "show_alert": True}); return
        tg_api("answerCallbackQuery", {"callback_query_id": cid_q})
        gw_name = PAY_GW.get(k, k)
        label = "رقم الهاتف" if k.startswith("eg_") or k in ["asiacell", "zain_cash"] else "ID"
        msg = f"<b>{gw_name}</b>\n{label}: <code>{val}</code> ✨\n━━━━━━━━━━━━━━━━━━\nأرسل لقطة شاشة للدفع من فضلك 👤"
        kb = {"inline_keyboard": [[{"text": "Click to copy", "copy_text": {"text": val}}]]}
        edit_msg(cid, mid, msg, kb=kb, biz=biz); return

    if c.startswith("refusd_"):
        _, owner_id, usd_s = c.split("_"); usd = float(usd_s); u_data = get_u(owner_id)
        tg_api("answerCallbackQuery", {"callback_query_id": cid_q, "text": "⏳ جاري تحديث السعر من المنصة..."})
        update_binance_rates(u_data)
        msg, kb = usd_reply_data(owner_id, usd, u_data)
        edit_msg(cid, mid, msg, kb=kb, biz=biz); return

    if c == "info_calc":
        tg_api("answerCallbackQuery", {"callback_query_id": cid_q, "text": "اكتب أي مسألة حسابية في الشات (مثل 50*4) وهتتحسب تلقائياً!", "show_alert": True}); return

    tg_api("answerCallbackQuery", {"callback_query_id": cid_q})
    if uid in db["banned_bot_users"] and uid != str(ADMIN_ID): return
    u_data = get_u(uid)

    if c == "main_menu": st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_bot": u_data["active"] = not u_data["active"]; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_transfer": u_data["transfer_active"] = not u_data["transfer_active"]; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_antidel": u_data["anti_delete"] = not u_data["anti_delete"]; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "toggle_bold": u_data["bold_mode"] = not u_data.get("bold_mode", False); save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_payment":
        st_usr.pop(uid, None)
        tl = "تعطيل الدفع 👑" if u_data["payment_active"] else "تفعيل الدفع 👑"
        kb = {"inline_keyboard": [
            [{"text": tl, "callback_data": "toggle_payment_sec"}],
            [{"text": "Binance 💠", "callback_data": "pay_binance"}, {"text": "باي بيت 👑", "callback_data": "pay_bybit"}],
            [{"text": "ماستر عراقي 👍", "callback_data": "pay_master_iq"}, {"text": "شام كاش ⬇️", "callback_data": "pay_sham_cash"}],
            [{"text": "آسياسيل ❌", "callback_data": "pay_asiacell"}, {"text": "زين كاش ◀️", "callback_data": "pay_zain_cash"}],
            [{"text": "تون كيبر ⚡️", "callback_data": "pay_tonkeeper"}, {"text": "شبكات مصرية 👋", "callback_data": "pay_eg_networks"}],
            [{"text": "USDT ⬅️", "callback_data": "pay_usdt"}, {"text": "GRAM 🤝", "callback_data": "pay_gram_ton"}],
            [{"text": "رجوع 👋", "callback_data": "main_menu"}]
        ]}
        edit_msg(cid, mid, "💳 <b>طرق الدفع</b>\nاختار الوسيلة لإدارتها:", kb)
    elif c == "toggle_payment_sec": u_data["payment_active"] = not u_data["payment_active"]; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "pay_eg_networks":
        kb = {"inline_keyboard": [
            [{"text": "اورنج كاش 🟠", "callback_data": "pay_eg_orange"}, {"text": "فودافون كاش 🔴", "callback_data": "pay_eg_vodafone"}],
            [{"text": "اتصالات كاش 🟢", "callback_data": "pay_eg_etisalat"}, {"text": "وي باي 🟣", "callback_data": "pay_eg_wepay"}],
            [{"text": "إنستا باي ⚡", "callback_data": "pay_eg_instapay"}],
            [{"text": "رجوع ↩️", "callback_data": "menu_payment"}]
        ]}
        edit_msg(cid, mid, "🇪🇬 <b>الشبكات المصرية</b>\nاختار المحفظة لإدارتها:", kb)
    elif c.startswith("pay_"):
        k = c[4:]; cur = u_data["payments"].get(k, "فارغ"); bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"💳 <b>{PAY_GW[k]}</b>\n<code>{cur}</code>", {"inline_keyboard": [[{"text": "✏️ تعديل", "callback_data": f"setpay_{k}"}, {"text": "🗑️ حذف", "callback_data": f"delpay_{k}"}], [{"text": "رجوع ↩️", "callback_data": bk}]]})
    elif c.startswith("setpay_"):
        k = c[7:]; st_usr[uid] = f"wait_pay_{k}"; bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"💭 أرسل الكود/الرقم لـ <b>{PAY_GW[k]}</b>:", {"inline_keyboard": [[{"text": "إلغاء ❌", "callback_data": bk}]]})
    elif c.startswith("delpay_"): k = c[7:]; u_data["payments"].pop(k, None); save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_replies":
        reps = u_data.get("auto_replies", {})
        rt = "\n\n".join([f"🔹 <b>الكلمة:</b> <code>{k}</code>\n💬 <b>الرد:</b> {v['text'] if isinstance(v, dict) else v}" for k, v in reps.items()]) if reps else "لا توجد ردود."
        edit_msg(cid, mid, f"⚙️ <b>ردودك التلقائية ({len(reps)}):</b>\n\n{rt}", {"inline_keyboard": [[{"text": "➕ إضافة رد", "callback_data": "add_reply"}, {"text": "🗑️ مسح الكل", "callback_data": "clear_replies"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "add_reply": st_usr[uid] = "wait_trigger"; edit_msg(cid, mid, "✍️ ابعت الكلمة المفتاحية:")
    elif c == "clear_replies": u_data["auto_replies"] = {}; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_welcome":
        edit_msg(cid, mid, f"⚠️ الترحيب ({'✅' if u_data['welcome_active'] else '❌'}):\n<code>{u_data['welcome_msg']}</code>", {"inline_keyboard": [[{"text": "تفعيل/تعطيل", "callback_data": "toggle_welcome"}, {"text": "✏️ تعديل", "callback_data": "edit_welcome"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "toggle_welcome": u_data["welcome_active"] = not u_data["welcome_active"]; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "edit_welcome": st_usr[uid] = "wait_welcome"; edit_msg(cid, mid, "✍️ ابعت نص الترحيب:")
    elif c == "menu_muted":
        edit_msg(cid, mid, f"🔇 المكتومين: <code>{len(u_data['muted_users'])}</code>", {"inline_keyboard": [[{"text": "➕ كتم ID", "callback_data": "add_mute"}, {"text": "🗑️ مسح الكل", "callback_data": "clear_mute"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "add_mute": st_usr[uid] = "wait_mute"; edit_msg(cid, mid, "✍️ ابعت ID الشخص لكتمه:")
    elif c == "clear_mute": u_data["muted_users"] = []; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_banned":
        edit_msg(cid, mid, f"🤬 الكلمات الممنوعة: {', '.join(u_data['banned_words']) or 'لا يوجد'}", {"inline_keyboard": [[{"text": "➕ إضافة كلمة", "callback_data": "add_ban"}, {"text": "🗑️ مسح الكل", "callback_data": "clear_ban"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "add_ban": st_usr[uid] = "wait_ban"; edit_msg(cid, mid, "✍️ ابعت الكلمة الممنوعة:")
    elif c == "clear_ban": u_data["banned_words"] = []; save_d(db); t, kb = user_panel(uid, u_data); edit_msg(cid, mid, t, kb)
    elif c == "menu_social":
        edit_msg(cid, mid, f"💢 <b>روابط السوشيال:</b>\n{u_data.get('social_links', '')}", {"inline_keyboard": [[{"text": "✏️ تعديل", "callback_data": "edit_social"}], [{"text": "🔙 رجوع", "callback_data": "main_menu"}]]})
    elif c == "edit_social": st_usr[uid] = "wait_social"; edit_msg(cid, mid, "✍️ ابعت روابط السوشيال الجديدة:")
    elif c == "broadcast_clients": st_usr[uid] = "wait_bc_clients"; edit_msg(cid, mid, "📢 ابعت نص الإذاعة لإرساله لعملائك:")
    elif c == "currency_rates":
        update_binance_rates(u_data)
        msg = f"💲 <b>أسعار USDT اللحظية (P2P):</b>\n🔴 كاش: <code>{LIVE_RATES['vf']}</code> ج\n🟣 إنستا باي: <code>{LIVE_RATES['ip']}</code> ج\n🕒 <code>{LIVE_RATES.get('updated','')}</code>"
        kb = {"inline_keyboard": [
            [{"text": "🔄 تحديث", "callback_data": "currency_rates"}, {"text": "✏️ سعر يدوي", "callback_data": "edit_usdt"}],
            [{"text": "سعر الكاش مباشر 🔴", "url": VF_URL}, {"text": "سعر الانستا مباشر 🟣", "url": IP_URL}],
            [{"text": "🔙 رجوع", "callback_data": "main_menu"}]
        ]}
        edit_msg(cid, mid, msg, kb)
    elif c == "edit_usdt": st_usr[uid] = "wait_usdt"; edit_msg(cid, mid, "✍️ ابعت السعر الاحتياطي:")
    elif c == "owner_panel" and uid == str(ADMIN_ID): t, kb = owner_panel_ui(); edit_msg(cid, mid, t, kb)
    elif c.startswith("gl_") and uid == str(ADMIN_ID):
        k = c[3:]; db["global_locks"][k] = not db["global_locks"][k]; save_d(db); t, kb = owner_panel_ui(); edit_msg(cid, mid, t, kb)
    elif c == "ban_bot_user" and uid == str(ADMIN_ID): st_usr[uid] = "wait_ban_bot"; edit_msg(cid, mid, "✍️ ابعت ID المستخدم لحظر استخدامه للبوت:")
    elif c == "unban_bot_user" and uid == str(ADMIN_ID): st_usr[uid] = "wait_unban_bot"; edit_msg(cid, mid, "✍️ ابعت ID المستخدم لفك حظره:")
    elif c == "owner_broadcast" and uid == str(ADMIN_ID): st_usr[uid] = "wait_owner_bc"; edit_msg(cid, mid, "📢 ابعت نص الإذاعة لكل مستخدمين البوت:")
def handle_msg(m):
    cid, uid, txt = m["chat"]["id"], str(m.get("from", {}).get("id")), (m.get("text") or "").strip()
    if not txt: return
    if uid in db["banned_bot_users"] and uid != str(ADMIN_ID):
        send_msg(cid, "🚫 تم إيقاف صلاحية استخدامك للبوت من قبل المالك."); return
    u_data = get_u(uid)

    ls = [l.strip() for l in txt.splitlines() if l.strip()]
    if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
        ph, am = ls[0], ls[1]
        kb = {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}
        send_msg(cid, f"📲 <b>أكواد التحويل:</b> <code>{ph}</code> | <code>{am}</code> ج", kb=kb); return

    if txt == "/start":
        st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, t, kb); return

    st = st_usr.get(uid)
    if not st: return
    if st.startswith("wait_pay_"):
        k = st[9:]; u_data["payments"][k] = txt; save_d(db); st_usr.pop(uid, None)
        send_msg(cid, "✅ تم الحفظ.", {"inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": "pay_eg_networks" if k.startswith("eg_") else "menu_payment"}]]})
    elif st == "wait_trigger": st_usr[f"{uid}_tmp"] = txt; st_usr[uid] = "wait_resp"; send_msg(cid, "✍️ ابعت الرد (تقدر تنسق الخط Mono أو Bold وهيتحفظ بنفس الشكل):")
    elif st == "wait_resp":
        trig = st_usr.pop(f"{uid}_tmp")
        u_data["auto_replies"][trig] = {"text": m.get("text", ""), "entities": m.get("entities", [])}
        save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم حفظ الرد بتنسيقه!", kb)
    elif st == "wait_welcome": u_data["welcome_msg"] = txt; save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_mute": u_data["muted_users"].append(int(txt)); save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم الكتم!", kb)
    elif st == "wait_ban": u_data["banned_words"].append(txt); save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم الإضافة!", kb)
    elif st == "wait_social": u_data["social_links"] = txt; save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_usdt": u_data["manual_usdt_rate"] = float(txt); save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_bc_clients":
        st_usr.pop(uid, None)
        biz_id = next((k for k, v in db["biz_map"].items() if v == uid), None)
        if biz_id:
            for c_id in u_data["welcomed_users"]: send_msg(int(c_id), txt, biz=biz_id); time.sleep(0.5)
        t, kb = user_panel(uid, u_data); send_msg(cid, "✅ تم إرسال الإذاعة!", kb)
    elif st == "wait_ban_bot" and uid == str(ADMIN_ID):
        if txt not in db["banned_bot_users"]: db["banned_bot_users"].append(txt); save_d(db)
        st_usr.pop(uid, None); t, kb = owner_panel_ui(); send_msg(cid, "✅ تم حظر المستخدم.", kb)
    elif st == "wait_unban_bot" and uid == str(ADMIN_ID):
        if txt in db["banned_bot_users"]: db["banned_bot_users"].remove(txt); save_d(db)
        st_usr.pop(uid, None); t, kb = owner_panel_ui(); send_msg(cid, "✅ تم فك الحظر.", kb)
    elif st == "wait_owner_bc" and uid == str(ADMIN_ID):
        st_usr.pop(uid, None)
        for u_id in db["users"]: send_msg(int(u_id), f"📢 <b>رسالة من إدارة البوت:</b>\n\n{txt}"); time.sleep(0.3)
        t, kb = owner_panel_ui(); send_msg(cid, "✅ تم الإرسال لجميع المشتركين!", kb)

threading.Thread(target=lambda: [update_binance_rates(db) or time.sleep(5) for _ in iter(int, 1)], daemon=True).start()
tg_api("deleteWebhook", {"drop_pending_updates": True})
tg_api("setMyCommands", {"commands": [{"command": "start", "description": "فتح لوحة التحكم الرئيسية"}]})
print("MULTI-USER BOT READY!")
offset = 0
while True:
    res = tg_api("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query", "business_connection", "business_message", "edited_business_message", "deleted_business_messages"]})
    for u in res.get("result", []):
        offset = u["update_id"] + 1
        try:
            if "business_connection" in u:
                bc = u["business_connection"]; db["biz_map"][bc["id"]] = str(bc["user"]["id"]); save_d(db)
            elif "message" in u: handle_msg(u["message"])
            elif "callback_query" in u: handle_cb(u["callback_query"])
            elif "business_message" in u: handle_biz(u["business_message"])
            elif "edited_business_message" in u:
                em = u["edited_business_message"]; key = f"{em['chat']['id']}_{em['message_id']}"
                if key in msg_cache and str(em.get("from", {}).get("id")) != msg_cache[key]["owner"]:
                    inf = msg_cache[key]
                    if get_u(inf["owner"])["anti_delete"] and db["global_locks"]["antidel"]:
                        old, new = inf["text"], em.get("text") or "[ميديا]"
                        if old != new:
                            msg_cache[key]["text"] = new
                            send_msg(int(inf["owner"]), f"✏️ <b>تعديل رسالة!</b>\n👤 الاسم: {inf['name']}\n🔗 اليوزر: {inf['user']}\n🆔 الآيدي: <code>{inf['id']}</code>\n📜 قبل: <code>{old}</code>\n🆕 بعد: <code>{new}</code>")
            elif "deleted_business_messages" in u:
                dm = u["deleted_business_messages"]; cid = dm["chat"]["id"]
                for mid in dm.get("message_ids", []):
                    inf = msg_cache.pop(f"{cid}_{mid}", None)
                    if inf and get_u(inf["owner"])["anti_delete"] and db["global_locks"]["antidel"]:
                        send_msg(int(inf["owner"]), f"🗑️ <b>رسالة محذوفة!</b>\n👤 الاسم: {inf['name']}\n🔗 اليوزر: {inf['user']}\n🆔 الآيدي: <code>{inf['id']}</code>\n💬 الرسالة: <code>{inf['text']}</code>")
        except Exception as e: print("Err:", e)
