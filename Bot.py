import urllib3
_TG_POOL = urllib3.PoolManager(num_pools=10, maxsize=20, retries=False)
import os, json, time, html, re, threading, urllib.request
from datetime import datetime
from config import EG_TZ
from config import *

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

_reply = threading.local()

def tg_api(method, payload):
    to = getattr(_reply, "to", None)
    if to and method in ("sendMessage", "sendSticker") and str(payload.get("chat_id")) == str(to[0]):
        payload["reply_parameters"] = {"message_id": to[1], "allow_sending_without_reply": True}
    u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/{method}"
    req = urllib.request.Request(u, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode())
    except Exception:
        return {}

def send_msg(cid, txt, kb=None, biz=None, entities=None):
    p = {"chat_id": cid, "text": txt}
    if entities:
        p["entities"] = entities
    else:
        p["parse_mode"] = "HTML"
    if kb:
        p["reply_markup"] = kb
    if biz:
        p["business_connection_id"] = biz
    return tg_api("sendMessage", p)

def edit_msg(cid, mid, txt, kb=None, biz=None):
    p = {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML"}
    if kb:
        p["reply_markup"] = kb
    if biz:
        p["business_connection_id"] = biz
    return tg_api("editMessageText", p)

def parse_tr(txt):
    t = txt.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")).strip()
    ps = t.split()
    if len(ps) != 2:
        return None, None
    for ph, am in (ps, ps[::-1]):
        if re.fullmatch(r"01[0125]\d{8}", ph) and re.fullmatch(r"\d+(\.\d+)?", am):
            return ph, am
    return None, None

def tr_kb(ph, am):
    return {"inline_keyboard": [
        [{"text": "فودافون كاش", "copy_text": {"text": f"*9*7*{ph}*{am}#"}, "style": "danger"}],
        [{"text": "أورنج كاش", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}, "style": "success"}],
        [{"text": "اتصالات كاش", "copy_text": {"text": f"*777*1*{ph}*{am}#"}, "style": "primary"}]
    ]}

def tr_msg(ph, am):
    net = {"010": "فودافون", "011": "اتصالات", "012": "أورنج", "015": "وي"}[ph[:3]]
    return (f"🧾 <b>معاملة كاش جديدة</b>\n📶 <b>{net}</b>\n💵 <b>القيمة: {am} ج.م</b>\n"
            f"📱 <b>إلى:</b> <code>{ph}</code>\n👇 <b>اضغط للنسخ</b>")

def live_kb(refresh):
    return {"inline_keyboard": [
        [{"text": "سعر الكاش مباشر", "url": VF_URL, "style": "success"}, {"text": "سعر إنستاباي مباشر", "url": IP_URL, "style": "success"}],
        [{"text": "تحديث 🔄", "callback_data": refresh, "style": "primary"}]
    ]}

def rates_text(ud, usd=None):
    fast_update_rates(ud)
    vf, ip = LIVE_RATES.get("vf", 0), LIVE_RATES.get("ip", 0)
    if usd is None:
        f = lambda v: f"EGP {v:.2f}" if v > 0 else "غير متاح حالياً"
        msg = f"🔶 <b>سعر USDT مقابل الجنيه المصري</b>\n\nكاش: {f(vf)}\nإنستا: {f(ip)}"
    else:
        f = lambda v: f"{usd * v:.2f} ج <i>({v:.2f})</i>" if v > 0 else "غير متاح حالياً"
        msg = f"🔶 <b>سعر {usd:g} USDT مقابل الجنيه المصري</b>\n\n<b>فودافون كاش:</b> {f(vf)}\n<b>إنستا باي:</b> {f(ip)}"
    if vf > 0 and ip > 0 and vf != ip:
        hi, lo = ("الكاش", "الإنستا") if vf > ip else ("الإنستا", "الكاش")
        msg += f"\n{hi} أعلى من {lo} بـ EGP {(usd or 1) * abs(vf - ip):.2f}"
    return msg + f"\n\n🕒 آخر تحديث: {datetime.now(EG_TZ).strftime('%H:%M:%S')}"

def norm_kw(t):
    t = re.sub("[أإآ]", "ا", t.lower()).replace("ة", "ه")
    return " " + " ".join(re.findall(r"\w+", t)) + " "

def pay_menu(oid, ud):
    btns = [[{"text": PAY_GW.get(k, k), "callback_data": f"showpay_{oid}_{k}", "style": "primary"}]
            for k, v in ud["payments"].items() if v.strip()]
    own = ud.get("pay_kw_msg") or {}
    return own.get("text") or "💳 طرق الدفع المتاحة", own.get("entities"), btns

def send_price_or_pay(cid, oid, ud, txt, biz=None):
    """كلمات الدفع، وسعر الكاش، ومبلغ بالدولار"""
    gl, t = db["global_locks"], norm_kw(txt)
    kws = ["طرق الدفع", "وسائل الدفع"] + ud.get("custom_pay_kw", [])
    if gl["payment"] and ud["payment_active"] and any(norm_kw(w).strip() and norm_kw(w) in t for w in kws):
        text, ents, btns = pay_menu(oid, ud)
        if btns:
            if ents is None and ud.get("pay_kw_msg"):
                ents = []
            send_msg(cid, text, kb={"inline_keyboard": btns}, biz=biz, entities=ents)
            return True
    if not gl["rates"]:
        return False
    if any(norm_kw(w) == t for w in ["سعر الكاش", "سعر الدولار", "سعر انستا"]):
        send_msg(cid, rates_text(ud), kb=live_kb("refrates"), biz=biz)
        return True
    m = re.fullmatch(r"\s*(?:\$\s*)?(\d+(?:\.\d+)?)\s*(\$|usdt|دولار)?\s*", txt.lower())
    if m and ("$" in txt or m.group(2)):
        msg, kb = usd_data(oid, float(m.group(1)), ud)
        send_msg(cid, msg, kb=kb, biz=biz)
        return True
    return False

import time as _t_mod, threading as _th_mod
_LAST_RATE_FETCH = 0.0
_RATE_LOCK = _th_mod.Lock()

def fast_update_rates(ud):
    # السعر المحفوظ بيتستخدم فورا، والسحب من جديد كل 15 ثانية بالكتير
    global _LAST_RATE_FETCH
    now = _t_mod.time()
    if now - _LAST_RATE_FETCH > 15:
        _LAST_RATE_FETCH = now
        update_binance_rates(ud)
    return LIVE_RATES

def usd_data(oid, usd, ud):
    return rates_text(ud, usd), live_kb(f"refusd_{oid}_{usd}")

def p_btn(ud, k):
    has_val = bool(ud["payments"].get(k, "").strip())
    return {"text": PAY_GW.get(k, k), "callback_data": f"pay_{k}", "style": "primary" if has_val else "danger"}

def user_panel(uid, ud):
    t = f"🎛️ <b>لوحة التحكم الكاملة</b>\n💎 الحالة: {'مفعّل ✅' if ud['active'] else 'معطّل ❌'}\n\n💡 <i>اربط البوت من: الإعدادات ⬅️ Telegram Business ⬅️ Chatbots</i>"
    rows = [
        [{"text": "تعطيل البوت " if ud["active"] else "تفعيل البوت ", "callback_data": "toggle_bot", "style": "danger" if ud["active"] else "success"}],
        [{"text": "الردود التلقائية ⚙️", "callback_data": "menu_replies", "style": "primary"}, {"text": "رسالة الترحيب 👋", "callback_data": "menu_welcome", "style": "primary"}],
        [{"text": "المكتومين 🔇", "callback_data": "menu_muted", "style": "primary"}, {"text": "الكلمات الممنوعة 🤬", "callback_data": "menu_banned", "style": "primary"}],
        [{"text": "الإذاعة لعملائك 📢", "callback_data": "broadcast_clients", "style": "primary"}],
        [{"text": "أسعار العملات 💲", "callback_data": "currency_rates", "style": "primary"}, {"text": "طرق الدفع 💳", "callback_data": "menu_payment", "style": "primary"}],
        [{"text": "الآلة الحاسبة 🧮", "callback_data": "info_calc", "style": "primary"}, {"text": "أكواد التحويل 🧾", "callback_data": "menu_transfer", "style": "primary"}],
        [{"text": f"الخط العريض ({'✅' if ud.get('bold_mode') else '❌'})", "callback_data": "toggle_bold", "style": "success" if ud.get("bold_mode") else "danger"}, {"text": f"رصد الحذف والتعديل ({'✅' if ud['anti_delete'] else '❌'})", "callback_data": "toggle_antidel", "style": "success" if ud["anti_delete"] else "danger"}]
    ]
    if str(uid) == str(ADMIN_ID):
        rows.append([{"text": "👑 لوحة تحكم المالك (إدارة البوت والمشتركين)", "callback_data": "owner_panel", "style": "primary"}])
    return t, {"inline_keyboard": rows}

def tr_ui(ud):
    act = ud["transfer_active"]
    t = f"🧾 <b>أكواد التحويل</b>\n\n<b>الحالة الحالية: {'مفعّلة' if act else 'معطّلة'}</b>\n\nتقدر تستقبل طلبات تحويل الرصيد من العملاء تلقائيًا.\n\nاكتب رقم الهاتف ثم المبلغ مثل: <code>01000000000 100</code>"
    return t, {"inline_keyboard": [
        [{"text": "تعطيل أكواد التحويل " if act else "تفعيل أكواد التحويل ", "callback_data": "toggle_transfer", "style": "danger" if act else "success"}],
        [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع 👋", "callback_data": "main_menu", "style": "primary"}]
    ]}

def owner_ui():
    gl = db["global_locks"]
    t = f"👑 <b>لوحة تحكم المالك</b>\n👥 المستخدمين: <code>{len(db['users'])}</code> | 🚫 المحظورين: <code>{len(db['banned_bot_users'])}</code>"
    kb = {"inline_keyboard": [
        [{"text": f"الدفع ({'✅' if gl['payment'] else '❌'})", "callback_data": "gl_payment", "style": "success" if gl["payment"] else "danger"}, {"text": f"التحويل ({'✅' if gl['transfer'] else '❌'})", "callback_data": "gl_transfer", "style": "success" if gl["transfer"] else "danger"}],
        [{"text": f"الأسعار ({'✅' if gl['rates'] else '❌'})", "callback_data": "gl_rates", "style": "success" if gl["rates"] else "danger"}, {"text": f"الرصد ({'✅' if gl['antidel'] else '❌'})", "callback_data": "gl_antidel", "style": "success" if gl["antidel"] else "danger"}],
        [{"text": "🚫 حظر ID", "callback_data": "ban_bot_user", "style": "danger"}, {"text": "✅ فك حظر ID", "callback_data": "unban_bot_user", "style": "success"}],
        [{"text": "📢 إذاعة لكل المشتركين", "callback_data": "owner_broadcast", "style": "primary"}],
        [{"text": "🔙 رجوع", "callback_data": "main_menu", "style": "primary"}]
    ]}
    return t, kb

def get_owner(biz):
    if biz in db["biz_map"]:
        return db["biz_map"][biz]
    o = tg_api("getBusinessConnection", {"business_connection_id": biz}).get("result", {}).get("user", {}).get("id")
    if o:
        db["biz_map"][biz] = str(o)
        save_d(db)
        return str(o)
    return None

def handle_biz(m):
    biz = m.get("business_connection_id")
    oid = get_owner(biz)
    if not oid or oid in db["banned_bot_users"]:
        return
    ud = get_u(oid)
    if m.get("sender_business_bot"):
        return
    if not ud["active"]:
        return
    cid, mid, s = m["chat"]["id"], m["message_id"], m.get("from", {})
    uid, txt = str(s.get("id")), (m.get("text") or "").strip()
    if uid != oid:
        msg_cache[f"{cid}_{mid}"] = {"owner": oid, "name": s.get("first_name", ""), "user": f"@{s['username']}" if s.get("username") else "لا يوجد", "id": uid, "text": txt or "[ميديا]"}
        if int(uid) in ud["muted_users"] or any(b in txt for b in ud["banned_words"]):
            tg_api("deleteBusinessMessages", {"business_connection_id": biz, "message_ids": [mid]})
            return
        if uid not in ud["welcomed_users"]:
            ud["welcomed_users"].append(uid)
            save_d(db)
            if ud["welcome_active"]:
                send_msg(cid, ud["welcome_msg"], biz=biz)
    if not txt:
        return
    gl = db["global_locks"]
    if send_price_or_pay(cid, oid, ud, txt, biz):
        return
    if txt in ["سوشيال", "السوشيال", "روابط السوشيال"]:
        send_msg(cid, f"💢 <b>روابط التواصل:</b>\n\n{ud.get('social_links', '')}", biz=biz)
        return
    if gl["transfer"] and ud["transfer_active"]:
        ph, am = parse_tr(txt)
        if ph and am:
            send_msg(cid, tr_msg(ph, am), kb=tr_kb(ph, am), biz=biz)
            return
    if txt in ud["auto_replies"]:
        rep = ud["auto_replies"][txt]
        if isinstance(rep, dict):
            send_msg(cid, rep["text"], biz=biz, entities=rep.get("entities"))
        else:
            send_msg(cid, rep, biz=biz)
        return
    if uid == oid:
        if any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
            try:
                edit_msg(cid, mid, f"{txt} = <b>{eval(txt)}</b>", biz=biz)
                return
            except Exception:
                pass
        if ud.get("bold_mode"):
            try:
                edit_msg(cid, mid, f"<b>{txt}</b>", biz=biz)
            except Exception:
                pass

def handle_cb(cb):
    cq, uid, c, m = cb["id"], str(cb["from"]["id"]), cb.get("data", ""), cb.get("message", {})
    # FAST_CB_ACK
    _th_mod.Thread(target=tg_api, args=("answerCallbackQuery", {"callback_query_id": cq}), daemon=True).start()
    cid, mid, biz = m.get("chat", {}).get("id"), m.get("message_id"), m.get("business_connection_id")
    if c.startswith("showpay_"):
        _, oid, k = c.split("_", 2)
        ud = get_u(oid)
        val = ud["payments"].get(k, "").strip()
        if not val:
            tg_api("answerCallbackQuery", {"callback_query_id": cq, "text": "غير متوفر.", "show_alert": True})
            return
        tg_api("answerCallbackQuery", {"callback_query_id": cq})
        phone = k.startswith("eg_") or k in ["asiacell", "zain_cash"]
        head = "رقم الهاتف: دوس علي الكاش هيتنسخ :" if phone else "ID: دوس عليه هيتنسخ :"
        ask = "أرسل الرقم المحوَّل منه + لقطة شاشة للدفع من فضلك" if phone else "أرسل لقطة شاشة للدفع من فضلك"
        edit_msg(cid, mid, f"<b>{PAY_GW.get(k, k)}</b>\n\n{head}\n✨ <code>{html.escape(val)}</code>\n━━━━━━━━━━━━━━\n📱 {ask} 👤",
                 kb={"inline_keyboard": [
                     [{"text": "Click to copy", "copy_text": {"text": val}, "style": "primary"}],
                     [{"text": "رجوع ✋", "callback_data": f"payback_{oid}", "style": "danger"}]]}, biz=biz)
        return
    if c.startswith("payback_"):
        oid = c.split("_", 1)[1]
        text, ents, btns = pay_menu(oid, get_u(oid))
        p = {"chat_id": cid, "message_id": mid, "text": text, "entities": ents or [], "reply_markup": {"inline_keyboard": btns}}
        if biz:
            p["business_connection_id"] = biz
        tg_api("answerCallbackQuery", {"callback_query_id": cq})
        tg_api("editMessageText", p)
        return
    if c.startswith("refusd_") or c in ["refrates", "refmenu"]:
        usd = None
        if c.startswith("refusd_"):
            _, oid, us = c.split("_"); usd = float(us)
        else:
            oid = get_owner(biz) if biz else uid
        tg_api("answerCallbackQuery", {"callback_query_id": cq})
        edit_msg(cid, mid, "loading...", biz=biz)
        update_binance_rates(get_u(oid))
        kb = live_kb(c)
        if c == "refmenu":
            kb["inline_keyboard"].append([{"text": "🔙 رجوع", "callback_data": "main_menu", "style": "primary"}])
        edit_msg(cid, mid, rates_text(get_u(oid), usd), kb=kb, biz=biz)
        return
    if c == "info_calc":
        tg_api("answerCallbackQuery", {"callback_query_id": cq, "text": "اكتب أي مسألة حسابية في الشات (مثل 50*4) وهتتحسب تلقائياً!", "show_alert": True})
        return
    tg_api("answerCallbackQuery", {"callback_query_id": cq})
    if uid in db["banned_bot_users"] and uid != str(ADMIN_ID):
        return
    ud = get_u(uid)
    if c == "main_menu":
        st_usr.pop(uid, None); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "toggle_bot":
        ud["active"] = not ud["active"]; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "menu_transfer":
        t, kb = tr_ui(ud); edit_msg(cid, mid, t, kb)
    elif c == "toggle_transfer":
        ud["transfer_active"] = not ud["transfer_active"]; save_d(db); t, kb = tr_ui(ud); edit_msg(cid, mid, t, kb)
    elif c == "toggle_antidel":
        ud["anti_delete"] = not ud["anti_delete"]; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "toggle_bold":
        ud["bold_mode"] = not ud.get("bold_mode", False); save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "menu_payment":
        st_usr.pop(uid, None)
        has_eg = any(ud["payments"].get(x, "").strip() for x in ["eg_orange", "eg_vodafone", "eg_etisalat", "eg_wepay", "eg_instapay"])
        kb = {"inline_keyboard": [
            [{"text": "تعطيل الدفع " if ud["payment_active"] else "تفعيل الدفع ", "callback_data": "toggle_payment_sec", "style": "danger" if ud["payment_active"] else "success"}],
            [p_btn(ud, "binance"), p_btn(ud, "bybit")],
            [p_btn(ud, "master_iq"), p_btn(ud, "sham_cash")],
            [p_btn(ud, "asiacell"), p_btn(ud, "zain_cash")],
            [p_btn(ud, "tonkeeper"), {"text": "Egyptian Network", "callback_data": "pay_eg_networks", "style": "primary" if has_eg else "danger"}],
            [p_btn(ud, "usdt"), p_btn(ud, "gram_ton")],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}],
                [{"text": "رجوع 👋", "callback_data": "main_menu", "style": "primary"}]
        ]}
        edit_msg(cid, mid, "💳 <b>طرق الدفع</b>\nالأزرق = مضاف | الأحمر = فارغ", kb)
    elif c == "toggle_payment_sec":
        ud["payment_active"] = not ud["payment_active"]; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "pay_eg_networks":
        kb = {"inline_keyboard": [
            [p_btn(ud, "eg_orange"), p_btn(ud, "eg_vodafone")],
            [p_btn(ud, "eg_etisalat"), p_btn(ud, "eg_wepay")],
            [p_btn(ud, "eg_instapay")],
            [{"text": "رجوع ↩️", "callback_data": "menu_payment", "style": "primary"}]
        ]}
        edit_msg(cid, mid, "🇪🇬 <b>الشبكات المصرية</b>\nالأزرق = مضاف | الأحمر = فارغ", kb)
    elif c == "menu_pay_kw":
        kws = ud.get("custom_pay_kw", [])
        kw_txt = "، ".join(f"<code>{html.escape(w)}</code>" for w in kws) if kws else "<i>لا توجد كلمات مضافة بعد</i>"
        edit_msg(cid, mid, f"🔑 <b>كلمات تفعيل طرق الدفع</b>\n\nعند كتابة أي كلمة من هذه الكلمات في الشات الخاص (منك أو من العميل) ستظهر طرق الدفع تلقائياً:\n\n<b>الكلمات الحالية:</b>\n{kw_txt}", {
            "inline_keyboard": [
                [{"text": "إضافة كلمة ➕", "callback_data": "add_pay_kw", "style": "success"}, {"text": "مسح الكل 🗑", "callback_data": "clear_pay_kw", "style": "danger"}],
                [{"text": "رسالة طرق الدفع ✍️", "callback_data": "set_pay_msg", "style": "primary"}],
                [{"text": "رجوع ↩️", "callback_data": "menu_payment", "style": "primary"}]
            ]
        })
    elif c == "set_pay_msg":
        st_usr[uid] = "wait_pay_msg"
        edit_msg(cid, mid, "✏️ <b>ابعت الرسالة اللي تظهر فوق طرق الدفع:</b>", {
            "inline_keyboard": [[{"text": "إلغاء ×", "callback_data": "menu_pay_kw", "style": "danger"}]]
        })
    elif c == "add_pay_kw":
        st_usr[uid] = "wait_add_pay_kw"
        edit_msg(cid, mid, "✏️ <b>أرسل الكلمة أو الجملة الجديدة الآن:</b>\n<i>(اكتب كل كلمة في سطر)</i>", {
            "inline_keyboard": [[{"text": "إلغاء ×", "callback_data": "menu_pay_kw", "style": "danger"}]]
        })
    elif c == "clear_pay_kw":
        ud["custom_pay_kw"] = []
        save_d(db)
        edit_msg(cid, mid, "✅ <b>تم مسح جميع الكلمات المخصصة.</b>", {
            "inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": "menu_pay_kw", "style": "primary"}]]
        })
    elif c.startswith("pay_") and c != "pay_eg_networks":
        k = c[4:]
        cur = ud["payments"].get(k, "").strip()
        bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        if not cur:
            st_usr[uid] = f"wait_pay_{k}"
            edit_msg(cid, mid, f"🟠 أرسل البيانات (الأيدي/الرقم/العنوان) لـ {PAY_GW[k]} الآن:", {"inline_keyboard": [[{"text": "إلغاء ×", "callback_data": bk, "style": "danger"}]]})
        else:
            edit_msg(cid, mid, f"<b>{PAY_GW[k]}</b>\n<code>{html.escape(cur)}</code>", {"inline_keyboard": [[{"text": "تعديل ✏️", "callback_data": f"setpay_{k}", "style": "primary"}, {"text": "حذف 🗑", "callback_data": f"delpay_{k}", "style": "danger"}], [{"text": "رجوع ↩️", "callback_data": bk, "style": "primary"}]]})
    elif c.startswith("setpay_"):
        k = c[7:]; st_usr[uid] = f"wait_pay_{k}"; bk = "pay_eg_networks" if k.startswith("eg_") else "menu_payment"
        edit_msg(cid, mid, f"🟠 أرسل البيانات (الأيدي/الرقم/العنوان) لـ {PAY_GW[k]} الآن:", {"inline_keyboard": [[{"text": "إلغاء ×", "callback_data": bk, "style": "danger"}]]})
    elif c.startswith("delpay_"):
        k = c[7:]; ud["payments"].pop(k, None); save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "menu_replies":
            reps = ud.get("auto_replies", {})
            is_on = ud.get("rep_active", True)
            tog_txt = "تعطيل قسم الردود التلقائية ✅" if is_on else "تفعيل قسم الردود التلقائية ✅"
            tog_sty = "danger" if is_on else "success"
            txt_m = (
                f"💬 <b>إدارة الردود التلقائية</b>\n\n"
                f"<b>عدد الردود: {len(reps)}</b>\n\n"
                f"أضف أو عدّل الردود التلقائية من الأزرار بالأسفل."
            )
            kb_m = {"inline_keyboard": [
                [{"text": tog_txt, "callback_data": "toggle_rep_sec", "style": tog_sty}],
                [
                    {"text": "إضافة رد جديد 🔸", "callback_data": "add_reply", "style": "primary"},
                    {"text": "حذف رد ⬅️", "callback_data": "del_single_rep", "style": "danger"}
                ],
                [
                    {"text": "تعديل رد ⚡", "callback_data": "edit_single_rep", "style": "primary"},
                    {"text": "عرض الردود ⚙️", "callback_data": "list_all_reps", "style": "primary"}
                ],
                [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
            ]}
            edit_msg(cid, mid, txt_m, kb_m)
    elif c == "add_reply":
        st_usr[uid] = "wait_trigger"; edit_msg(cid, mid, "✍️ ابعت الكلمة المفتاحية:")
    elif c == "toggle_rep_sec":
            ud["rep_active"] = not ud.get("rep_active", True)
            save_d(db)
            reps = ud.get("auto_replies", {})
            is_on = ud["rep_active"]
            tog_txt = "تعطيل قسم الردود التلقائية ✅" if is_on else "تفعيل قسم الردود التلقائية ✅"
            tog_sty = "danger" if is_on else "success"
            txt_m = f"💬 <b>إدارة الردود التلقائية</b>\n\n<b>عدد الردود: {len(reps)}</b>\n\nأضف أو عدّل الردود التلقائية من الأزرار بالأسفل."
            kb_m = {"inline_keyboard": [
                [{"text": tog_txt, "callback_data": "toggle_rep_sec", "style": tog_sty}],
                [{"text": "إضافة رد جديد 🔸", "callback_data": "add_reply", "style": "primary"}, {"text": "حذف رد ⬅️", "callback_data": "del_single_rep", "style": "danger"}],
                [{"text": "تعديل رد ⚡", "callback_data": "edit_single_rep", "style": "primary"}, {"text": "عرض الردود ⚙️", "callback_data": "list_all_reps", "style": "primary"}],
                [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
            ]}
            edit_msg(cid, mid, txt_m, kb_m)
    elif c == "list_all_reps":
            reps = ud.get("auto_replies", {})
            rt = "\n".join([f"• <b>{html.escape(str(k))}:</b> {html.escape(str(v['text'] if isinstance(v, dict) else v))}" for k, v in reps.items()]) if reps else "لا توجد ردود مضافة حالياً."
            edit_msg(cid, mid, f"⚙️ <b>قائمة الردود التلقائية ({len(reps)}):</b>\n\n{rt}", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_replies", "style": "danger"}]]})
    elif c == "del_single_rep":
            reps = ud.get("auto_replies", {})
            rows_d = [[{"text": f"🗑 {k}", "callback_data": f"rmrep_{k}", "style": "danger"}] for k in list(reps.keys())[:15]]
            rows_d.append([{"text": "مسح الكل 🗑", "callback_data": "clear_replies", "style": "danger"}, {"text": "رجوع ✋🏻", "callback_data": "menu_replies", "style": "primary"}])
            edit_msg(cid, mid, "⬅️ <b>اختر الرد الذي تريد حذفه:</b>", {"inline_keyboard": rows_d})
    elif c.startswith("rmrep_"):
            rk = c[6:]
            ud.get("auto_replies", {}).pop(rk, None); save_d(db)
            edit_msg(cid, mid, f"✅ تم حذف الرد: <b>{html.escape(rk)}</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_replies", "style": "danger"}]]})
    elif c == "edit_single_rep":
            st_usr[uid] = "wait_trigger"
            edit_msg(cid, mid, "⚡ <b>لتعديل رد موجود أو إضافة رد جديد:</b>\nابعت الكلمة المفتاحية الآن:", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_replies", "style": "danger"}]]})
    elif c == "clear_replies":
        ud["auto_replies"] = {}; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "menu_welcome":
        txt_w = (
            "<b>إعدادات رسالة الترحيب</b>\n\n"
            "من هنا تقدر تغيّر النص أو تحذف الصورة والملصق أو تشاهد معاينة الترحيب كما سيصل للعميل."
        )
        kb_w = {"inline_keyboard": [
            [{"text": "تغيير الترحيب", "callback_data": "edit_welcome", "style": "primary"}],
            [
                {"text": "إضافة/تغيير الملصق ⚙️", "callback_data": "set_wel_sticker", "style": "primary"},
                {"text": "حذف الملصق ✅", "callback_data": "del_wel_sticker", "style": "danger"}
            ],
            [{"text": "حذف صورة الترحيب ❌", "callback_data": "del_wel_photo", "style": "danger"}],
            [{"text": "معاينة الترحيب ⬅️", "callback_data": "preview_welcome", "style": "primary"}],
            [{"text": "رجوع ⚠️", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_w, kb_w)
    elif c == "toggle_welcome":
        ud["welcome_active"] = not ud["welcome_active"]; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "set_wel_sticker":
        st_usr[uid] = "wait_wel_sticker"
        edit_msg(cid, mid, "⚙️ <b>ابعت الملصق (Sticker) الذي تريد إرساله مع الترحيب الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ⚠️", "callback_data": "menu_welcome", "style": "danger"}]]})
    elif c == "del_wel_sticker":
        ud.pop("welcome_sticker", None); save_d(db)
        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "تم حذف الملصق ✅"})
    elif c == "del_wel_photo":
        ud.pop("welcome_photo", None); save_d(db)
        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "تم حذف صورة الترحيب ❌"})
    elif c == "preview_welcome":
        w_msg = ud.get("welcome_msg") or "أهلاً بك!"
        if ud.get("welcome_photo"):
            tg_api("sendPhoto", {"chat_id": cid, "photo": ud["welcome_photo"], "caption": w_msg, "parse_mode": "HTML"})
        else:
            send_msg(cid, w_msg)
        if ud.get("welcome_sticker"):
            tg_api("sendSticker", {"chat_id": cid, "sticker": ud["welcome_sticker"]})
        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "تم إرسال المعاينة"})
    elif c == "edit_welcome":
        st_usr[uid] = "wait_welcome"; edit_msg(cid, mid, "✍️ ابعت نص الترحيب:")
    elif c == "menu_muted":
        m_list = ud.get("muted_users", [])
        is_m_on = ud.get("mute_active", True)
        tog_m_txt = "تعطيل قسم المكتومين ⚪" if is_m_on else "تفعيل قسم المكتومين ✅"
        tog_m_sty = "danger" if is_m_on else "success"
        txt_m = (
            f"❌ <b>إدارة المكتومين</b>\n\n"
            f"<b>عدد المكتومين: {len(m_list)}</b>\n\n"
            f"للكتم: اكتب كلمة (كتم) في الشات.\n\n"
            f"لإلغاء الكتم: اكتب كلمة (الغاء الكتم) في الشات."
        )
        kb_m = {"inline_keyboard": [
            [{"text": tog_m_txt, "callback_data": "toggle_mute_sec", "style": tog_m_sty}],
            [
                {"text": "رفع كتم 💠", "callback_data": "unmute_prompt", "style": "success"},
                {"text": "كتم عميل 🎅🏻", "callback_data": "mute_prompt", "style": "danger"}
            ],
            [{"text": "عرض المكتومين 🔥", "callback_data": "list_muted", "style": "primary"}],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_m, kb_m)
    elif c == "toggle_mute_sec":
        ud["mute_active"] = not ud.get("mute_active", True)
        save_d(db)
        m_list = ud.get("muted_users", [])
        is_m_on = ud["mute_active"]
        tog_m_txt = "تعطيل قسم المكتومين ⚪" if is_m_on else "تفعيل قسم المكتومين ✅"
        tog_m_sty = "danger" if is_m_on else "success"
        txt_m = f"❌ <b>إدارة المكتومين</b>\n\n<b>عدد المكتومين: {len(m_list)}</b>\n\nللكتم: اكتب كلمة (كتم) في الشات.\n\nلإلغاء الكتم: اكتب كلمة (الغاء الكتم) في الشات."
        kb_m = {"inline_keyboard": [
            [{"text": tog_m_txt, "callback_data": "toggle_mute_sec", "style": tog_m_sty}],
            [{"text": "رفع كتم 💠", "callback_data": "unmute_prompt", "style": "success"}, {"text": "كتم عميل 🎅🏻", "callback_data": "mute_prompt", "style": "danger"}],
            [{"text": "عرض المكتومين 🔥", "callback_data": "list_muted", "style": "primary"}],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_m, kb_m)
    elif c == "mute_prompt":
        st_usr[uid] = "wait_mute_target"
        edit_msg(cid, mid, "🎅🏻 <b>ابعت آيدي العميل (ID) أو اليوزر (@username) لكتمه الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_muted", "style": "danger"}]]})
    elif c == "unmute_prompt":
        st_usr[uid] = "wait_unmute_target"
        edit_msg(cid, mid, "💠 <b>ابعت آيدي العميل (ID) أو اليوزر (@username) لرفع الكتم عنه الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_muted", "style": "danger"}]]})
    elif c == "list_muted":
        m_list = ud.get("muted_users", [])
        rec = ud.get("recent_biz_chats", {})
        if m_list:
            lines_m = []
            for x in m_list:
                inf = rec.get(str(x), {})
                nm = inf.get("name", "")
                un = f" (@{inf['username']})" if inf.get("username") else ""
                lines_m.append(f"• <code>{html.escape(str(x))}</code> {html.escape(nm)}{html.escape(un)}")
            mt = "\n".join(lines_m)
        else:
            mt = "لا يوجد عملاء مكتومون حالياً."
        edit_msg(cid, mid, f"🔥 <b>قائمة المكتومين ({len(m_list)}):</b>\n\n{mt}", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_muted", "style": "danger"}]]})
    elif c == "add_mute":
        st_usr[uid] = "wait_mute"; edit_msg(cid, mid, "✍️ ابعت ID الشخص:")
    elif c == "clear_mute":
        ud["muted_users"] = []; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)
    elif c == "menu_away":
        is_a_on = ud.get("away_active", False)
        tog_a_txt = "تعطيل رسالة الغياب 🔴" if is_a_on else "تفعيل رسالة الغياب ✅"
        tog_a_sty = "danger" if is_a_on else "success"
        cur_away = ud.get("away_msg") or "عذراً، أنا غير متاح حالياً وسأرد عليك في أقرب وقت."
        txt_a = (
            f"🌙 <b>إعدادات رسالة الغياب</b>\n\n"
            f"<b>الحالة:</b> {'مفعّلة ✅' if is_a_on else 'معطّلة ❌'}\n"
            f"<b>الرسالة الحالية:</b>\n<code>{html.escape(cur_away)}</code>\n\n"
            f"من هنا تقدر تفعّل وضع الغياب أو تغيّر النص والملصق والصورة أو تشاهد المعاينة."
        )
        kb_a = {"inline_keyboard": [
            [{"text": tog_a_txt, "callback_data": "toggle_away_sec", "style": tog_a_sty}],
            [],
            [
                {"text": "إضافة/تغيير الملصق ⚙️", "callback_data": "set_away_sticker", "style": "primary"},
                {"text": "حذف الملصق ✅", "callback_data": "del_away_sticker", "style": "danger"}
            ],
            [{"text": "حذف صورة الغياب ❌", "callback_data": "del_away_photo", "style": "danger"}],
            [],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_a, kb_a)
    elif c == "menu_banned":
        b_list = ud.get("banned_words", [])
        is_b_on = ud.get("ban_active", True)
        tog_b_txt = "تعطيل قسم الكلمات الممنوعة 🌐" if is_b_on else "تفعيل قسم الكلمات الممنوعة ✅"
        tog_b_sty = "danger" if is_b_on else "success"
        txt_b = (
            f"🗑 <b>الكلمات الممنوعة</b>\n\n"
            f"<b>عدد الكلمات: {len(b_list)}</b>\n\n"
            f"أضف الكلمات التي تريد منعها أو عدّل القائمة من الأسفل."
        )
        kb_b = {"inline_keyboard": [
            [{"text": tog_b_txt, "callback_data": "toggle_ban_sec", "style": tog_b_sty}],
            [
                {"text": "إضافة كلمة ❌", "callback_data": "add_ban_word", "style": "primary"},
                {"text": "حذف كلمة 🔥", "callback_data": "del_ban_word", "style": "danger"}
            ],
            [
                {"text": "تعديل كلمة ✉️", "callback_data": "edit_ban_word", "style": "primary"},
                {"text": "عرض الكلمات ⚙️", "callback_data": "list_ban_words", "style": "primary"}
            ],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_b, kb_b)
    elif c == "toggle_ban_sec":
        ud["ban_active"] = not ud.get("ban_active", True)
        save_d(db)
        b_list = ud.get("banned_words", [])
        is_b_on = ud["ban_active"]
        tog_b_txt = "تعطيل قسم الكلمات الممنوعة 🌐" if is_b_on else "تفعيل قسم الكلمات الممنوعة ✅"
        tog_b_sty = "danger" if is_b_on else "success"
        txt_b = f"🗑 <b>الكلمات الممنوعة</b>\n\n<b>عدد الكلمات: {len(b_list)}</b>\n\nأضف الكلمات التي تريد منعها أو عدّل القائمة من الأسفل."
        kb_b = {"inline_keyboard": [
            [{"text": tog_b_txt, "callback_data": "toggle_ban_sec", "style": tog_b_sty}],
            [{"text": "إضافة كلمة ❌", "callback_data": "add_ban_word", "style": "primary"}, {"text": "حذف كلمة 🔥", "callback_data": "del_ban_word", "style": "danger"}],
            [{"text": "تعديل كلمة ✉️", "callback_data": "edit_ban_word", "style": "primary"}, {"text": "عرض الكلمات ⚙️", "callback_data": "list_ban_words", "style": "primary"}],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_b, kb_b)
    elif c == "add_ban_word":
        st_usr[uid] = "wait_add_ban"
        edit_msg(cid, mid, "❌ <b>ابعت الكلمة الممنوعة التي تريد إضافتها الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_banned", "style": "danger"}]]})
    elif c == "del_ban_word":
        b_list = ud.get("banned_words", [])
        if not b_list:
            tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "لا توجد كلمات ممنوعة لحذفها"})
        else:
            rows_b = [[{"text": f"🔥 {w}", "callback_data": f"rmban_{i}", "style": "danger"}] for i, w in enumerate(b_list[:20])]
            rows_b.append([{"text": "رجوع ✋🏻", "callback_data": "menu_banned", "style": "primary"}])
            edit_msg(cid, mid, "🔥 <b>اختر الكلمة التي تريد حذفها:</b>", {"inline_keyboard": rows_b})
    elif c.startswith("rmban_"):
        idx_b = int(c.split("_")[1])
        b_list = ud.get("banned_words", [])
        if 0 <= idx_b < len(b_list):
            rem_w = b_list.pop(idx_b)
            save_d(db)
            edit_msg(cid, mid, f"✅ <b>تم حذف الكلمة:</b> <code>{html.escape(rem_w)}</code>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_banned", "style": "danger"}]]})
    elif c == "edit_ban_word":
        b_list = ud.get("banned_words", [])
        if not b_list:
            tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "لا توجد كلمات ممنوعة لتعديلها"})
        else:
            rows_e = [[{"text": f"✉️ {w}", "callback_data": f"edban_{i}", "style": "primary"}] for i, w in enumerate(b_list[:20])]
            rows_e.append([{"text": "رجوع ✋🏻", "callback_data": "menu_banned", "style": "danger"}])
            edit_msg(cid, mid, "✉️ <b>اختر الكلمة التي تريد تعديلها:</b>", {"inline_keyboard": rows_e})
    elif c.startswith("edban_"):
        st_usr[uid] = f"wait_edit_ban_{c.split('_')[1]}"
        edit_msg(cid, mid, "✉️ <b>ابعت الكلمة الجديدة البديلة الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_banned", "style": "danger"}]]})
    elif c == "list_ban_words":
        b_list = ud.get("banned_words", [])
        bt = "\n".join([f"• <code>{html.escape(str(w))}</code>" for w in b_list]) if b_list else "لا توجد كلمات ممنوعة مضافة حالياً."
        edit_msg(cid, mid, f"⚙️ <b>قائمة الكلمات الممنوعة ({len(b_list)}):</b>\n\n{bt}", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_banned", "style": "danger"}]]})
    elif c == "add_ban":
        st_usr[uid] = "wait_ban"; edit_msg(cid, mid, "✍️ ابعت الكلمة:")
    elif c == "clear_ban":
        ud["banned_words"] = []; save_d(db); t, kb = user_panel(uid, ud); edit_msg(cid, mid, t, kb)

    elif c == "toggle_away_sec":
        ud["away_active"] = not ud.get("away_active", False)
        if ud["away_active"]:
            ud["away_replied_users"] = []
        save_d(db)
        is_a_on = ud["away_active"]
        tog_a_txt = "تعطيل رسالة الغياب 🔴" if is_a_on else "تفعيل رسالة الغياب ✅"
        tog_a_sty = "danger" if is_a_on else "success"
        cur_away = ud.get("away_msg") or "عذراً، أنا غير متاح حالياً وسأرد عليك في أقرب وقت."
        txt_a = (
            f"🌙 <b>إعدادات رسالة الغياب</b>\n\n"
            f"<b>الحالة:</b> {'مفعّلة ✅' if is_a_on else 'معطّلة ❌'}\n"
            f"<b>الرسالة الحالية:</b>\n<code>{html.escape(cur_away)}</code>\n\n"
            f"من هنا تقدر تفعّل وضع الغياب أو تغيّر النص والملصق والصورة أو تشاهد المعاينة."
        )
        kb_a = {"inline_keyboard": [
            [{"text": tog_a_txt, "callback_data": "toggle_away_sec", "style": tog_a_sty}],
            [],
            [
                {"text": "إضافة/تغيير الملصق ⚙️", "callback_data": "set_away_sticker", "style": "primary"},
                {"text": "حذف الملصق ✅", "callback_data": "del_away_sticker", "style": "danger"}
            ],
            [{"text": "حذف صورة الغياب ❌", "callback_data": "del_away_photo", "style": "danger"}],
            [],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_a, kb_a)
    elif c == "edit_away_msg":
        st_usr[uid] = "wait_away_msg"
        edit_msg(cid, mid, "✏️ <b>ابعت نص رسالة الغياب الجديدة (أو ابعت صورة مع الوصف) الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_away", "style": "primary"}]]})
    elif c == "set_away_sticker":
        st_usr[uid] = "wait_away_sticker"
        edit_msg(cid, mid, "⚙️ <b>ابعت الملصق (Sticker) الذي تريد إرساله مع رسالة الغياب الآن:</b>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_away", "style": "primary"}]]})
    elif c == "del_away_sticker":
        ud.pop("away_sticker", None); save_d(db)
        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "تم حذف ملصق الغياب ✅"})
    elif c == "del_away_photo":
        ud.pop("away_photo", None); save_d(db)
        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "تم حذف صورة الغياب ❌"})
    elif c == "preview_away":
        a_msg = ud.get("away_msg") or "عذراً، أنا غير متاح حالياً وسأرد عليك في أقرب وقت."
        if ud.get("away_photo"):
            tg_api("sendPhoto", {"chat_id": cid, "photo": ud["away_photo"], "caption": a_msg, "parse_mode": "HTML"})
        else:
            send_msg(cid, a_msg)
        if ud.get("away_sticker"):
            tg_api("sendSticker", {"chat_id": cid, "sticker": ud["away_sticker"]})
        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "تم إرسال معاينة رسالة الغياب"})
    elif c == "toggle_social_sec":
        ud["social_active"] = not ud.get("social_active", True)
        save_d(db)
        soc = ud.get("social_links", {})
        is_s_on = ud["social_active"]
        st_txt = "مفعّل" if is_s_on else "معطّل"
        tog_s_txt = "إلغاء تفعيل قسم السوشيال ميديا" if is_s_on else "تفعيل قسم السوشيال ميديا"
        tog_s_sty = "danger" if is_s_on else "success"
        txt_s = (
            f"🌐 <b>إدارة السوشيال ميديا</b>\n\n"
            f"<b>الحالة: {st_txt}</b>\n"
            f"تقدر تضيف روابط حساباتك على منصات التواصل، وهيظهر رابط المنصة للعميل عند الطلب.\n\n"
            f"<b>تيك توك:</b> {html.escape(soc.get('tiktok') or 'غير مضاف')}\n"
            f"<b>انستقرام:</b> {html.escape(soc.get('instagram') or 'غير مضاف')}\n"
            f"<b>تليجرام:</b> {html.escape(soc.get('telegram') or 'غير مضاف')}\n"
            f"<b>فيسبوك:</b> {html.escape(soc.get('facebook') or 'غير مضاف')}\n"
            f"<b>يوتيوب:</b> {html.escape(soc.get('youtube') or 'غير مضاف')}"
        )
        kb_s = {"inline_keyboard": [
            [{"text": tog_s_txt, "callback_data": "toggle_social_sec", "style": tog_s_sty}],
            [{"text": "انستقرام 👑", "callback_data": "set_soc_instagram", "style": "primary"}, {"text": "تيك توك 🎅🏻", "callback_data": "set_soc_tiktok", "style": "primary"}],
            [{"text": "فيسبوك ⚠️", "callback_data": "set_soc_facebook", "style": "primary"}, {"text": "تليجرام ❌", "callback_data": "set_soc_telegram", "style": "primary"}],
            [{"text": "يوتيوب ⬅️", "callback_data": "set_soc_youtube", "style": "primary"}],
            [{"text": "تخصيص كلمات 🔑", "callback_data": "menu_pay_kw", "style": "primary"}], [{"text": "رجوع ✋🏻", "callback_data": "main_menu", "style": "danger"}]
        ]}
        edit_msg(cid, mid, txt_s, kb_s)
    elif c.startswith("set_soc_"):
        plat = c.replace("set_soc_", "")
        p_names = {"tiktok": "تيك توك", "instagram": "انستقرام", "telegram": "تليجرام", "facebook": "فيسبوك", "youtube": "يوتيوب"}
        st_usr[uid] = f"wait_soc_{plat}"
        edit_msg(cid, mid, f"🌐 <b>ابعت رابط أو يوزر {p_names.get(plat, plat)} الآن:</b>\n<i>(أو ابعت 0 لحذفه)</i>", {"inline_keyboard": [[{"text": "رجوع ✋🏻", "callback_data": "menu_social", "style": "danger"}]]})
    elif c == "edit_social":
        st_usr[uid] = "wait_social"; edit_msg(cid, mid, "✍️ ابعت الروابط:")
    elif c == "broadcast_clients":
        st_usr[uid] = "wait_bc_clients"; edit_msg(cid, mid, "📢 ابعت نص الإذاعة:")
    elif c == "currency_rates":
        kb = live_kb("refmenu")
        kb["inline_keyboard"].append([{"text": "🔙 رجوع", "callback_data": "main_menu", "style": "primary"}])
        edit_msg(cid, mid, rates_text(ud), kb)

    elif c == "owner_panel" and uid == str(ADMIN_ID):
        t, kb = owner_ui(); edit_msg(cid, mid, t, kb)
    elif c.startswith("gl_") and uid == str(ADMIN_ID):
        k = c[3:]; db["global_locks"][k] = not db["global_locks"][k]; save_d(db); t, kb = owner_ui(); edit_msg(cid, mid, t, kb)
    elif c == "ban_bot_user" and uid == str(ADMIN_ID):
        st_usr[uid] = "wait_ban_bot"; edit_msg(cid, mid, "✍️ ابعت ID للحظر:")
    elif c == "unban_bot_user" and uid == str(ADMIN_ID):
        st_usr[uid] = "wait_unban_bot"; edit_msg(cid, mid, "✍️ ابعت ID لفك الحظر:")
    elif c == "owner_broadcast" and uid == str(ADMIN_ID):
        st_usr[uid] = "wait_owner_bc"; edit_msg(cid, mid, "📢 ابعت الإذاعة للجميع:")

def handle_msg(m):
    cid, uid, txt = m["chat"]["id"], str(m.get("from", {}).get("id")), (m.get("text") or "").strip()
    if not txt:
        return
    if uid in db["banned_bot_users"] and uid != str(ADMIN_ID):
        send_msg(cid, "🚫 تم إيقاف صلاحيتك.")
        return
    ud = get_u(uid)
    ph, am = parse_tr(txt)
    if ph and am and not st_usr.get(uid):
        send_msg(cid, tr_msg(ph, am), kb=tr_kb(ph, am))
        return
    if txt == "/start":
        st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, t, kb)
        return
    st = st_usr.get(uid)

    if st == "wait_wel_sticker" and m.get("sticker"):
        ud["welcome_sticker"] = m["sticker"]["file_id"]
        st_usr.pop(uid, None); save_d(db)
        send_msg(cid, "✅ <b>تم حفظ رسالة الترحيب بنجاح!</b>", kb={"inline_keyboard": [[{"text": "رجوع ⚠️", "callback_data": "menu_welcome", "style": "danger"}]]})
        return

    if not st:
        send_price_or_pay(cid, uid, ud, txt)
        return
    back = {"inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": "menu_pay_kw", "style": "primary"}]]}
    if st == "wait_add_pay_kw" and txt:
        kws = ud.setdefault("custom_pay_kw", [])
        for w in re.split(r"[,،\n]+", txt):
            if w.strip() and w.strip() not in kws:
                kws.append(w.strip())
        save_d(db); st_usr.pop(uid, None)
        send_msg(cid, "تم الإضافة ✅", kb=back)
        return
    if st == "wait_pay_msg" and m.get("text"):
        ud["pay_kw_msg"] = {"text": m["text"], "entities": m.get("entities", [])}
        save_d(db); st_usr.pop(uid, None)
        send_msg(cid, "تم حفظ الرسالة ✅", kb=back)
        return
    if st.startswith("wait_pay_"):
        k = st[9:]; ud["payments"][k] = txt; save_d(db); st_usr.pop(uid, None)
        send_msg(cid, "تم حفظ بيانات المحفظة.", kb={"inline_keyboard": [[{"text": "رجوع ↩️", "callback_data": "pay_eg_networks" if k.startswith("eg_") else "menu_payment", "style": "danger"}]]})
    elif st == "wait_trigger":
        st_usr[f"{uid}_tmp"] = txt; st_usr[uid] = "wait_resp"; send_msg(cid, "✍️ ابعت الرد (تقدر تنسق الخط Mono أو Bold وهيتحفظ بنفس الشكل):")
    elif st == "wait_resp":
        ud["auto_replies"][st_usr.pop(f"{uid}_tmp")] = {"text": m.get("text", ""), "entities": m.get("entities", [])}
        save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم الحفظ!", kb)
    elif st == "wait_welcome":
        ud["welcome_msg"] = txt; save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_mute":
        ud["muted_users"].append(int(txt)); save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_ban":
        ud["banned_words"].append(txt); save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_social":
        ud["social_links"] = txt; save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_usdt":
        ud["manual_usdt_rate"] = float(txt); save_d(db); st_usr.pop(uid, None); t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم!", kb)
    elif st == "wait_bc_clients":
        st_usr.pop(uid, None); biz = next((k for k, v in db["biz_map"].items() if v == uid), None)
        if biz:
            for c_id in ud["welcomed_users"]:
                send_msg(int(c_id), txt, biz=biz); time.sleep(0.5)
        t, kb = user_panel(uid, ud); send_msg(cid, "✅ تم الإرسال!", kb)
    elif st == "wait_ban_bot" and uid == str(ADMIN_ID):
        if txt not in db["banned_bot_users"]:
            db["banned_bot_users"].append(txt); save_d(db)
        st_usr.pop(uid, None); t, kb = owner_ui(); send_msg(cid, "✅ تم الحظر.", kb)
    elif st == "wait_unban_bot" and uid == str(ADMIN_ID):
        if txt in db["banned_bot_users"]:
            db["banned_bot_users"].remove(txt); save_d(db)
        st_usr.pop(uid, None); t, kb = owner_ui(); send_msg(cid, "✅ تم فك الحظر.", kb)
    elif st == "wait_owner_bc" and uid == str(ADMIN_ID):
        st_usr.pop(uid, None)
        for u_id in db["users"]:
            send_msg(int(u_id), f"📢 <b>رسالة من إدارة البوت:</b>\n\n{txt}"); time.sleep(0.3)
        t, kb = owner_ui(); send_msg(cid, "✅ تم الإرسال!", kb)

def process_update(u):
    m = u.get("message") or u.get("business_message")
    _reply.to = (m["chat"]["id"], m["message_id"]) if m else None
    try:
        if "business_connection" in u:
            bc = u["business_connection"]; db["biz_map"][bc["id"]] = str(bc["user"]["id"]); save_d(db)
        elif "message" in u:
            handle_msg(u["message"])
        elif "callback_query" in u:
            handle_cb(u["callback_query"])
        elif "business_message" in u:
            handle_biz(u["business_message"])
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
    except Exception as e:
        print("Err:", e)
