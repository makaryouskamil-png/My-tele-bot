import asyncio, re, html
from config import *

seen_msgs = set()

async def send_usd_inline(u_cli, bot_un, chat_id, reply_id, usd, data):
    try:
        res = await u_cli.inline_query(bot_un, f"usd_{usd}")
        if res:
            await res[0].click(chat_id, reply_to=reply_id)
            return True
    except Exception:
        pass
    return False

async def handle_private(e, u_cli, b_cli, data, cache, bot_un):
    if e.id in seen_msgs: return
    seen_msgs.add(e.id)
    if len(seen_msgs) > 1000: seen_msgs.clear()

    if not data["active"] or not e.is_private: return
    s = await e.get_sender()
    if not s or getattr(s, "bot", False): return
    cache[e.id] = {"name": getattr(s, "first_name", "") or "", "id": s.id, "text": e.raw_text or "[ميديا]"}
    if len(cache) > 2000: cache.pop(next(iter(cache)))
    if s.id in data["muted_users"] or any(b in (e.raw_text or "") for b in data["banned_words"]):
        await e.delete(); return
    if s.id not in data["welcomed_users"]:
        data["welcomed_users"].append(s.id); save_d(data)
        if data["welcome_active"]: await e.reply(data["welcome_msg"])
    txt = (e.raw_text or "").strip()
    if not txt: return

    if data["payment_active"] and data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة", "كاشك"]):
        items = []
        for k, v in data["payments"].items():
            if v.strip():
                items.append(f"🔹 <b>{html.escape(PAY_GW.get(k, k))}</b>\n<code>{html.escape(v.strip())}</code>")
        if items:
            await e.reply("💳 <b>طرق الدفع المتاحة (اضغط على الكود للنسخ):</b>\n\n" + "\n\n".join(items), parse_mode="html")
            return

    dm = re.match(r"^(?:\$|usdt)?\s*(\d+(?:\.\d+)?)\s*(?:\$|دولار|usdt)?$", txt, re.I)
    if dm and any(x in txt.lower() for x in ["$", "دولار", "usdt"]):
        usd = float(dm.group(1))
        if await send_usd_inline(u_cli, bot_un, e.chat_id, e.id, usd, data):
            return
        await asyncio.to_thread(update_binance_rates, data)
        vf_r = LIVE_RATES.get("vf", get_usdt(data))
        ip_r = LIVE_RATES.get("ip", get_usdt(data))
        await e.reply(f"💵 **حساب {usd:g}$ بسعر المنصة:**\n\n🔴 **فودافون كاش:** `{round(usd * vf_r, 2):g}` ج\n🟣 **إنستا باي:** `{round(usd * ip_r, 2):g}` ج")
        return

    if data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and re.match(r"^01\d{9}$", ls[0]) and ls[1].replace(".", "", 1).isdigit():
            ph, am = ls[0], ls[1]
            try:
                res = await u_cli.inline_query(bot_un, f"{ph} {am}")
                if res:
                    await res[0].click(e.chat_id, reply_to=e.id)
                    return
            except Exception:
                msg = f"📲 <b>أكواد تحويل {am} ج للرقم {ph}:</b>\n\n🔴 <b>فودافون:</b>\n<code>*9*7*{ph}*{am}#</code>\n\n🟠 <b>اورنج:</b>\n<code>#7115*1*1*1*{ph}*{am}#</code>\n\n🟢 <b>اتصالات:</b>\n<code>*777*1*{ph}*{am}#</code>"
                await e.reply(msg, parse_mode="html")
                return

    if txt in data["auto_replies"]:
        await e.reply(data["auto_replies"][txt])

async def handle_outgoing(e, u_cli, data, bot_un=""):
    if not data["active"]: return
    txt = (e.raw_text or "").strip()
    if not txt: return

    if txt == ".تاك" and e.is_group and data["mention_all"]:
        await e.delete()
        m = ""
        async for u in u_cli.iter_participants(e.chat_id, limit=50):
            if not u.bot: m += f"[{u.first_name}](tg://user?id={u.id}) • "
        if m: await u_cli.send_message(e.chat_id, m)
        return

    dm = re.match(r"^(?:\$|usdt)?\s*(\d+(?:\.\d+)?)\s*(?:\$|دولار|usdt)?$", txt, re.I)
    if dm and any(x in txt.lower() for x in ["$", "دولار", "usdt"]):
        usd = float(dm.group(1))
        if bot_un and await send_usd_inline(u_cli, bot_un, e.chat_id, e.id, usd, data):
            return
        await asyncio.to_thread(update_binance_rates, data)
        vf_r = LIVE_RATES.get("vf", get_usdt(data))
        ip_r = LIVE_RATES.get("ip", get_usdt(data))
        await e.reply(f"💵 **حساب {usd:g}$ بسعر المنصة:**\n\n🔴 **فودافون كاش:** `{round(usd * vf_r, 2):g}` ج\n🟣 **إنستا باي:** `{round(usd * ip_r, 2):g}` ج")
        return

    if data["payment_active"] and data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة", "كاشك"]):
        items = []
        for k, v in data["payments"].items():
            if v.strip():
                items.append(f"🔹 <b>{html.escape(PAY_GW.get(k, k))}</b>\n<code>{html.escape(v.strip())}</code>")
        if items:
            await e.reply("💳 <b>طرق الدفع المتاحة (اضغط على الكود للنسخ):</b>\n\n" + "\n\n".join(items), parse_mode="html")
            return

    if data["transfer_active"]:
        ls = [l.strip() for l in txt.splitlines() if l.strip()]
        if len(ls) == 2 and re.match(r"^01\d{9}$", ls[0]) and ls[1].replace(".", "", 1).isdigit():
            ph, am = ls[0], ls[1]
            if bot_un:
                try:
                    res = await u_cli.inline_query(bot_un, f"{ph} {am}")
                    if res:
                        await res[0].click(e.chat_id, reply_to=e.id)
                        return
                except Exception:
                    pass

    if txt in data["auto_replies"]:
        await e.reply(data["auto_replies"][txt])
        return

    if any(o in txt for o in ["+", "-", "*", "/"]) and all(c in "0123456789+-*/(). " for c in txt):
        try: await e.edit(f"{txt} = **{eval(txt)}**")
        except Exception: pass
    elif data["bold_mode"] and not txt.startswith("**"):
        try: await e.edit(f"**{txt}**")
        except Exception: pass
