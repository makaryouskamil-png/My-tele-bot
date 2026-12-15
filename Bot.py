import asyncio, threading, json, urllib.request
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateProfileRequest
from config import *
from handlers import handle_private, handle_outgoing

class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
    def do_OPTIONS(self): self.send_response(200); self.end_headers()

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 7860), H).serve_forever(), daemon=True).start()

u_cli = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
b_cli = TelegramClient("bot_session", API_ID, API_HASH)
data = load_d()
st_adm, cache, BOT_UN = {}, {}, ""

def send_copy_btns(chat_id, ph, am):
    u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/sendMessage"
    p = {"chat_id": chat_id, "text": f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> جنيه\n👇 اضغط لنسخ الكود مباشرة:", "parse_mode": "HTML", "reply_markup": {"inline_keyboard": [[{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}], [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}], [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]]}}
    try: urllib.request.urlopen(urllib.request.Request(u, data=json.dumps(p).encode(), headers={"Content-Type": "application/json"}), timeout=5)
    except Exception: pass

async def upd_clk():
    if data["live_clock"]:
        try: await u_cli(UpdateProfileRequest(last_name=get_clk(data.get("clock_style", "bold"))))
        except Exception: pass

async def show_ui(e, ui_fn, edit=True):
    t, b = ui_fn(data)
    try: await (e.edit(t, buttons=b) if edit else e.respond(t, buttons=b))
    except Exception: pass

@b_cli.on(events.NewMessage(pattern="/start", from_users=ADMIN_ID))
async def start_h(e): st_adm.pop(ADMIN_ID, None); await show_ui(e, main_ui, edit=False)

@b_cli.on(events.InlineQuery)
async def inl_h(e):
    q = e.text.strip()
    if q.startswith("usd_"):
        usd = float(q[4:])
        await asyncio.to_thread(update_binance_rates, data)
        vf_r, ip_r = LIVE_RATES.get("vf", get_usdt(data)), LIVE_RATES.get("ip", get_usdt(data))
        msg = f"💵 **حساب {usd:g}$ بسعر المنصة اللحظي:**\n\n🔴 **فودافون كاش:** `{round(usd * vf_r, 2):g}` ج *(الدولار: {vf_r})*\n🟣 **إنستا باي:** `{round(usd * ip_r, 2):g}` ج *(الدولار: {ip_r})*\n🕒 **التحديث:** `{LIVE_RATES.get('updated', 'الآن')}`"
        await e.answer([e.builder.article(title=f"حساب {usd:g}$", text=msg, buttons=[[Button.inline("🔄 تحديث السعر", f"refusd_{usd}".encode())]])], cache_time=0)
        return
    p = q.split()
    if len(p) == 2 and p[0].isdigit() and p[1].replace(".", "", 1).isdigit():
        ph, am = p[0], p[1]
        u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/answerInlineQuery"
        payload = {
            "inline_query_id": str(e.id),
            "cache_time": 0,
            "results": [{
                "type": "article",
                "id": f"tr_{ph}_{am}",
                "title": f"تحويل {am} ج إلى {ph}",
                "input_message_content": {
                    "message_text": f"📲 <b>أكواد التحويل للرقم:</b> <code>{ph}</code>\n💰 <b>المبلغ:</b> <code>{am}</code> جنيه\n👇 اضغط على الزرار بالأسفل لنسخ الكود تلقائياً:",
                    "parse_mode": "HTML"
                },
                "reply_markup": {
                    "inline_keyboard": [
                        [{"text": "فودافون 🔴", "copy_text": {"text": f"*9*7*{ph}*{am}#"}}],
                        [{"text": "اورنج 🟠", "copy_text": {"text": f"#7115*1*1*1*{ph}*{am}#"}}],
                        [{"text": "اتصالات 🟢", "copy_text": {"text": f"*777*1*{ph}*{am}#"}}]
                    ]
                }
            }]
        }
        req = urllib.request.Request(u, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        await asyncio.to_thread(urllib.request.urlopen, req, timeout=5)

@b_cli.on(events.CallbackQuery)
async def cb_h(e):
    c = e.data.decode()
    if c.startswith("tr_"):
        _, net, ph, am = c.split("_")
        codes = {"vf": ("فودافون 🔴", f"*9*7*{ph}*{am}#"), "or": ("اورنج 🟠", f"#7115*1*1*1*{ph}*{am}#"), "et": ("اتصالات 🟢", f"*777*1*{ph}*{am}#")}
        await e.edit(f"✅ <b>كود تحويل {codes[net][0]} (اضغط للنسخ):</b>\n\n<code>{codes[net][1]}</code>", parse_mode="html"); return
    if c.startswith("refusd_"):
        usd = float(c[7:])
        await e.answer("⏳ جاري التحديث...")
        await asyncio.to_thread(update_binance_rates, data)
        vf_r, ip_r = LIVE_RATES.get("vf", get_usdt(data)), LIVE_RATES.get("ip", get_usdt(data))
        msg = f"💵 **حساب {usd:g}$ بسعر المنصة اللحظي:**\n\n🔴 **فودافون كاش:** `{round(usd * vf_r, 2):g}` ج *(الدولار: {vf_r})*\n🟣 **إنستا باي:** `{round(usd * ip_r, 2):g}` ج *(الدولار: {ip_r})*\n🕒 **التحديث:** `{LIVE_RATES.get('updated', 'الآن')}`"
        try: await e.edit(msg, buttons=[[Button.inline("🔄 تحديث السعر", f"refusd_{usd}".encode())]])
        except Exception: pass
        return
    if e.sender_id != ADMIN_ID: return
    if c == "main_menu": st_adm.pop(ADMIN_ID, None); await show_ui(e, main_ui)
    elif c == "toggle_bot": data["active"] = not data["active"]; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_clock": await show_ui(e, clk_ui)
    elif c == "toggle_clock_sec":
        if not data["live_clock"]:
            me = await u_cli.get_me()
            if not any(s[0] in (me.last_name or "") for s in CLK_ST.values()): data["orig_last_name"] = me.last_name or ""
            data["live_clock"] = True; save_d(data); await upd_clk()
        else:
            data["live_clock"] = False; save_d(data)
            try: await u_cli(UpdateProfileRequest(last_name=data.get("orig_last_name", "")))
            except Exception: pass
        await show_ui(e, clk_ui)
    elif c.startswith("clk_"): data["clock_style"] = c[4:]; save_d(data); await upd_clk(); await show_ui(e, clk_ui)
    elif c == "menu_payment": st_adm.pop(ADMIN_ID, None); await show_ui(e, pay_ui)
    elif c == "toggle_payment_sec": data["payment_active"] = not data["payment_active"]; save_d(data); await show_ui(e, pay_ui)
    elif c == "pay_eg_networks": st_adm.pop(ADMIN_ID, None); await show_ui(e, eg_ui)
    elif c.startswith("pay_"):
        k = c[4:]; cur = data["payments"].get(k, "فارغ"); bk = b"pay_eg_networks" if k.startswith("eg_") else b"menu_payment"
        await e.edit(f"💳 **{PAY_GW[k]}**\n`{cur}`", buttons=[[Button.inline("✏️ تعديل", b"setpay_" + k.encode()), Button.inline("🗑️ حذف", b"delpay_" + k.encode())], [Button.inline("رجوع ↩️", bk)]])
    elif c.startswith("setpay_"):
        k = c[7:]; st_adm[ADMIN_ID] = f"wait_pay_{k}"; bk = b"pay_eg_networks" if k.startswith("eg_") else b"menu_payment"
        await e.edit(f"💭 أرسل البيانات لـ **{PAY_GW[k]}** الآن:", buttons=[[Button.inline("إلغاء ❌", bk)]])
    elif c.startswith("delpay_"): k = c[7:]; data["payments"].pop(k, None); save_d(data); await show_ui(e, eg_ui if k.startswith("eg_") else pay_ui)
    elif c == "toggle_transfer": data["transfer_active"] = not data["transfer_active"]; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_replies":
        reps = data.get("auto_replies", {})
        rep_txt = "\n\n".join([f"🔹 **الكلمة:** `{k}`\n💬 **الرد:** {v}" for k, v in reps.items()]) if reps else "لا توجد ردود مضافة حالياً."
        await e.edit(f"⚙️ **الردود التلقائية ({len(reps)}):**\n\n{rep_txt}", buttons=[[Button.inline("➕ إضافة رد", b"add_reply"), Button.inline("🗑️ مسح الكل", b"clear_replies")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_reply": st_adm[ADMIN_ID] = "wait_trigger"; await e.edit("✍️ ابعت الكلمة المفتاحية:")
    elif c == "clear_replies": data["auto_replies"] = {}; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_welcome": await e.edit(f"⚠️ الترحيب ({'✅' if data['welcome_active'] else '❌'}):\n`{data['welcome_msg']}`", buttons=[[Button.inline("تفعيل/تعطيل", b"toggle_welcome"), Button.inline("✏️ تعديل", b"edit_welcome")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "toggle_welcome": data["welcome_active"] = not data["welcome_active"]; save_d(data); await show_ui(e, main_ui)
    elif c == "edit_welcome": st_adm[ADMIN_ID] = "wait_welcome"; await e.edit("✍️ ابعت نص الترحيب:")
    elif c == "currency_rates":
        await asyncio.to_thread(update_binance_rates, data)
        msg = f"💲 **أسعار USDT اللحظية (Binance P2P):**\n\n🔴 **فودافون كاش:** `{LIVE_RATES['vf']}` جنيه\n🟣 **إنستا باي:** `{LIVE_RATES['ip']}` جنيه\n🕒 **التحديث:** `{LIVE_RATES.get('updated', 'الآن')}`\n⚙️ **الاحتياطي:** `{data.get('manual_usdt_rate', 50.0)}` جنيه"
        await e.edit(msg, buttons=[[Button.inline("🔄 تحديث الآن", b"currency_rates"), Button.inline("✏️ سعر يدوي", b"edit_usdt")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "edit_usdt": st_adm[ADMIN_ID] = "wait_usdt"; await e.edit("✍️ ابعت السعر الاحتياطي:")
    elif c == "menu_muted": await e.edit(f"🔇 المكتومين: {len(data['muted_users'])}", buttons=[[Button.inline("➕ كتم ID", b"add_mute"), Button.inline("🗑️ مسح", b"clear_mute")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_mute": st_adm[ADMIN_ID] = "wait_mute"; await e.edit("✍️ ابعت الـ ID:")
    elif c == "clear_mute": data["muted_users"] = []; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_banned": await e.edit(f"🤬 الممنوعات: {', '.join(data['banned_words'])}", buttons=[[Button.inline("➕ إضافة", b"add_ban"), Button.inline("🗑️ مسح", b"clear_ban")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_ban": st_adm[ADMIN_ID] = "wait_ban"; await e.edit("✍️ ابعت الكلمة:")
    elif c == "clear_ban": data["banned_words"] = []; save_d(data); await show_ui(e, main_ui)
    elif c == "broadcast": st_adm[ADMIN_ID] = "wait_bc"; await e.edit("📢 ابعت نص الإذاعة:")
    elif c == "menu_social": await e.edit(f"💢 السوشيال:\n{data['social_links']}", buttons=[[Button.inline("✏️ تعديل", b"edit_social")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "edit_social": st_adm[ADMIN_ID] = "wait_social"; await e.edit("✍️ ابعت الروابط:")
    elif c == "toggle_bold": data["bold_mode"] = not data["bold_mode"]; save_d(data); await show_ui(e, main_ui)
    elif c == "toggle_antidel": data["anti_delete"] = not data["anti_delete"]; save_d(data); await show_ui(e, main_ui)
    elif c == "toggle_mention": data["mention_all"] = not data["mention_all"]; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_autopost": await e.edit(f"📣 النشر ({'✅' if data['auto_post_active'] else '❌'}) كل {data['auto_post_delay']} د", buttons=[[Button.inline("تفعيل/تعطيل", b"toggle_ap"), Button.inline("✏️ ضبط", b"set_ap")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "toggle_ap": data["auto_post_active"] = not data["auto_post_active"]; save_d(data); await show_ui(e, main_ui)
    elif c == "set_ap": st_adm[ADMIN_ID] = "wait_ap_msg"; await e.edit("✍️ ابعت نص الإعلان:")
    else: await e.answer("اكتب مسألة حسابية في أي شات للحساب التلقائي!", alert=True)

@b_cli.on(events.NewMessage())
async def bot_msg_h(e):
    txt = (e.raw_text or "").strip()
    if not txt or txt.startswith("/"): return
    ls = [l.strip() for l in txt.splitlines() if l.strip()]
    if len(ls) == 2 and ls[0].startswith("01") and len(ls[0]) == 11 and ls[0].isdigit() and ls[1].replace(".", "", 1).isdigit():
        await asyncio.to_thread(send_copy_btns, e.chat_id, ls[0], ls[1]); return
    if e.sender_id != ADMIN_ID: return
    st = st_adm.get(ADMIN_ID)
    if not st: return
    if st.startswith("wait_pay_"):
        k = st[9:]; data["payments"][k] = e.text.strip(); save_d(data); st_adm.pop(ADMIN_ID, None)
        await e.respond("✅ تم حفظ بيانات المحفظة.", buttons=[[Button.inline("رجوع ↩️", b"pay_eg_networks" if k.startswith("eg_") else b"menu_payment")]])
    elif st == "wait_trigger": st_adm["tmp"] = e.text.strip(); st_adm[ADMIN_ID] = "wait_resp"; await e.respond("✍️ ابعت الرد:")
    elif st == "wait_resp": data["auto_replies"][st_adm.pop("tmp")] = e.text; save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم حفظ الرد!", buttons=main_ui(data)[1])
    elif st == "wait_welcome": data["welcome_msg"] = e.text; save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])
    elif st == "wait_usdt": data["manual_usdt_rate"] = float(e.text.strip()); save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])
    elif st == "wait_mute": data["muted_users"].append(int(e.text.strip())); save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])
    elif st == "wait_ban": data["banned_words"].append(e.text.strip()); save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])
    elif st == "wait_bc":
        st_adm.pop(ADMIN_ID, None)
        for u in data["welcomed_users"]:
            try: await u_cli.send_message(u, e.text); await asyncio.sleep(1)
            except Exception: pass
        await e.respond("✅ تم الإرسال!", buttons=main_ui(data)[1])
    elif st == "wait_social": data["social_links"] = e.text; save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])
    elif st == "wait_ap_msg": data["auto_post_msg"] = e.text; st_adm[ADMIN_ID] = "wait_ap_del"; await e.respond("⏱️ كل كام دقيقة؟")
    elif st == "wait_ap_del": data["auto_post_delay"] = int(e.text.strip()); data["auto_post_active"] = True; save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])

@u_cli.on(events.NewMessage(incoming=True))
async def u_in(e): await handle_private(e, u_cli, b_cli, data, cache, BOT_UN)

@u_cli.on(events.NewMessage(outgoing=True))
async def u_out(e): await handle_outgoing(e, u_cli, data, BOT_UN)

@u_cli.on(events.MessageDeleted())
async def del_h(e):
    if data["active"] and data["anti_delete"]:
        for i in e.deleted_ids:
            if i in cache:
                inf = cache.pop(i)
                await b_cli.send_message(ADMIN_ID, f"🗑️ **رسالة محذوفة!**\n👤 {inf['name']} (`{inf['id']}`)\n💬 `{inf['text']}`")

@u_cli.on(events.MessageEdited(incoming=True))
async def edit_h(e):
    if data["active"] and data["anti_delete"] and e.is_private and e.id in cache:
        inf = cache[e.id]
        old, new = inf["text"], e.raw_text or "[ميديا]"
        if old != new:
            cache[e.id]["text"] = new
            await b_cli.send_message(ADMIN_ID, f"✏️ **تعديل رسالة!**\n👤 {inf['name']}\n📜 قبل: `{old}`\n🆕 بعد: `{new}`")

async def rates_loop():
    while True: await asyncio.to_thread(update_binance_rates, data); await asyncio.sleep(5)

async def bg():
    lp = 0
    while True:
        await asyncio.sleep(60 - datetime.now(EG_TZ).second)
        if not data["active"]: continue
        if data["live_clock"]: await upd_clk()
        if data["auto_post_active"] and data["auto_post_msg"]:
            lp += 1
            if lp >= data["auto_post_delay"]:
                lp = 0
                async for d in u_cli.iter_dialogs():
                    if d.is_group:
                        try: await u_cli.send_message(d.id, data["auto_post_msg"]); await asyncio.sleep(3)
                        except Exception: pass

async def main():
    global BOT_UN
    await b_cli.start(bot_token=BOT_TOKEN); await u_cli.start()
    BOT_UN = (await b_cli.get_me()).username; print("OK:", BOT_UN)
    await asyncio.gather(b_cli.run_until_disconnected(), u_cli.run_until_disconnected(), bg(), rates_loop())

asyncio.run(main())
