import asyncio, re, threading
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateProfileRequest
from config import *

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"OK")

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 7860), H).serve_forever(), daemon=True).start()

u_cli = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
b_cli = TelegramClient("bot_session", API_ID, API_HASH)
data = load_d()
st_adm, cache, BOT_UN = {}, {}, ""

async def upd_clk():
    if data["live_clock"]:
        try: await u_cli(UpdateProfileRequest(last_name=get_clk(data.get("clock_style", "bold"))))
        except Exception: pass

async def show_ui(e, ui_fn, edit=True):
    t, b = ui_fn(data)
    await (e.edit(t, buttons=b) if edit else e.respond(t, buttons=b))

@b_cli.on(events.NewMessage(pattern="/start", from_users=ADMIN_ID))
async def start_h(e):
    st_adm.pop(ADMIN_ID, None)
    await show_ui(e, main_ui, edit=False)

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
        await e.edit(f"✅ **كود التحويل (اضغط للنسخ):**\n\n`{codes[net]}`"); return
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
    elif c.startswith("pay_"):
        k = c[4:]; cur = data["payments"].get(k, "فارغ")
        await e.edit(f"💳 **{PAY_GW[k]}**\n`{cur}`", buttons=[[Button.inline("✏️ تعديل", b"setpay_" + k.encode()), Button.inline("🗑️ حذف", b"delpay_" + k.encode())], [Button.inline("🔙 رجوع", b"menu_payment")]])
    elif c.startswith("setpay_"): st_adm[ADMIN_ID] = f"wait_pay_{c[7:]}"; await e.edit(f"✍️ ابعت بيانات **{PAY_GW[c[7:]]}**:")
    elif c.startswith("delpay_"): data["payments"].pop(c[7:], None); save_d(data); await show_ui(e, pay_ui)
    elif c == "toggle_transfer": data["transfer_active"] = not data["transfer_active"]; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_replies": await e.edit(f"⚙️ الردود: {len(data['auto_replies'])}", buttons=[[Button.inline("➕ إضافة", b"add_reply"), Button.inline("🗑️ مسح", b"clear_replies")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "add_reply": st_adm[ADMIN_ID] = "wait_trigger"; await e.edit("✍️ ابعت الكلمة:")
    elif c == "clear_replies": data["auto_replies"] = {}; save_d(data); await show_ui(e, main_ui)
    elif c == "menu_welcome": await e.edit(f"⚠️ الترحيب ({'✅' if data['welcome_active'] else '❌'}):\n`{data['welcome_msg']}`", buttons=[[Button.inline("تفعيل/تعطيل", b"toggle_welcome"), Button.inline("✏️ تعديل", b"edit_welcome")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "toggle_welcome": data["welcome_active"] = not data["welcome_active"]; save_d(data); await show_ui(e, main_ui)
    elif c == "edit_welcome": st_adm[ADMIN_ID] = "wait_welcome"; await e.edit("✍️ ابعت نص الترحيب:")
    elif c == "currency_rates": await e.edit(f"💲 1$ = **{get_usdt(data)} جنيه مصري**", buttons=[[Button.inline("🔄 تحديث", b"currency_rates"), Button.inline("✏️ سعر يدوي", b"edit_usdt")], [Button.inline("🔙 رجوع", b"main_menu")]])
    elif c == "edit_usdt": st_adm[ADMIN_ID] = "wait_usdt"; await e.edit("✍️ ابعت السعر:")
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

@b_cli.on(events.NewMessage(from_users=ADMIN_ID))
async def adm_h(e):
    if e.text and e.text.startswith("/"): return
    st = st_adm.get(ADMIN_ID)
    if not st: return
    if st.startswith("wait_pay_"): data["payments"][st[9:]] = e.text; save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم الحفظ!", buttons=pay_ui(data)[1])
    elif st == "wait_trigger": st_adm["tmp"] = e.text.strip(); st_adm[ADMIN_ID] = "wait_resp"; await e.respond("✍️ ابعت الرد:")
    elif st == "wait_resp": data["auto_replies"][st_adm.pop("tmp")] = e.text; save_d(data); st_adm.pop(ADMIN_ID, None); await e.respond("✅ تم!", buttons=main_ui(data)[1])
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
async def u_in(e):
    if not data["active"] or not e.is_private: return
    s = await e.get_sender()
    if not s or getattr(s, "bot", False): return
    cache[e.id] = {"name": getattr(s, "first_name", "") or "", "id": s.id, "text": e.raw_text or "[ميديا]"}
    if len(cache) > 2000: cache.pop(next(iter(cache)))
    if s.id in data["muted_users"] or any(b in (e.raw_text or "") for b in data["banned_words"]): await e.delete(); return
    if s.id not in data["welcomed_users"]:
        data["welcomed_users"].append(s.id); save_d(data)
        if data["welcome_active"]: await e.reply(data["welcome_msg"])
    txt = (e.raw_text or "").strip()
    if not txt: return
            if data["payment_active"] and data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة"]):
        await e.reply("💳 **طرق الدفع المتاحة:**\n\n" + "\n".join([f"🔹 **{PAY_GW[k]}:** `{v}`" for k, v in data["payments"].items() if v.strip()]))
        return
    dm = re.match(r"^(?:\$|usdt)?\s*(\d+(?:\.\d+)?)\s*(?:\$|دولار|usdt)?$", txt, re.I)
    if dm and any(x in txt.lower() for x in ["$", "دولار", "usdt"]):
        usd = float(dm.group(1))
        await e.reply(f"💵 **{usd:g}$ = {round(usd * get_usdt(data), 2):g} جنيه مصري**")
        return
    if data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and re.match(r"^01\d{8}$", ls[0]) and ls[1].replace(".", "", 1).isdigit():
            try:
                res = await u_cli.inline_query(BOT_UN, f"{ls[0]} {ls[1]}")
                if res:
                    await res[0].click(e.chat_id, reply_to=e.id)
                    return
            except Exception:
                await e.reply(f"🔴 `*9*7*{ls[0]}*{ls[1]}#`\n🟠 `#7115*1*1*1*{ls[0]}*{ls[1]}#`\n🟢 `*777*1*{ls[0]}*{ls[1]}#`")
                return
    if txt in data["auto_replies"]:
        await e.reply(data["auto_replies"][txt])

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

@u_cli.on(events.NewMessage(outgoing=True))
async def u_out(e):
    if not data["active"]:
        return
    txt = (e.raw_text or "").strip()
    if txt == ".تاك" and e.is_group and data["mention_all"]:
        await e.delete()
        m = ""
        async for u in u_cli.iter_participants(e.chat_id, limit=50):
            if not u.bot:
                m += f"[{u.first_name}](tg://user?id={u.id}) • "
        if m:
            await u_cli.send_message(e.chat_id, m)
    elif any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
        try:
            await e.edit(f"{txt} = **{eval(txt)}**")
        except Exception:
            pass
    elif data["bold_mode"] and txt and not txt.startswith("**"):
        try:
            await e.edit(f"**{txt}**")
        except Exception:
            pass

async def bg():
    lp = 0
    while True:
        await asyncio.sleep(60 - datetime.now(EG_TZ).second)
        if not data["active"]:
            continue
        if data["live_clock"]:
            await upd_clk()
        if data["auto_post_active"] and data["auto_post_msg"]:
            lp += 1
            if lp >= data["auto_post_delay"]:
                lp = 0
                async for d in u_cli.iter_dialogs():
                    if d.is_group:
                        try:
                            await u_cli.send_message(d.id, data["auto_post_msg"])
                            await asyncio.sleep(3)
                        except Exception:
                            pass

async def main():
    global BOT_UN
    await b_cli.start(bot_token=BOT_TOKEN)
    await u_cli.start()
    BOT_UN = (await b_cli.get_me()).username
    print("OK:", BOT_UN)
    await asyncio.gather(b_cli.run_until_disconnected(), u_cli.run_until_disconnected(), bg())

asyncio.run(main())
