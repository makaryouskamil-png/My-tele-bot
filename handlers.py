import asyncio, re, html
from config import *

seen_msgs = set()

async def handle_private(e, u_cli, b_cli, data, cache, bot_un):
    if e.id in seen_msgs:
        return
    seen_msgs.add(e.id)
    if len(seen_msgs) > 1000:
        seen_msgs.clear()

    if not data["active"] or not e.is_private:
        return
    s = await e.get_sender()
    if not s or getattr(s, "bot", False):
        return
    cache[e.id] = {"name": getattr(s, "first_name", "") or "", "id": s.id, "text": e.raw_text or "[ميديا]"}
    if len(cache) > 2000:
        cache.pop(next(iter(cache)))
    if s.id in data["muted_users"] or any(b in (e.raw_text or "") for b in data["banned_words"]):
        await e.delete()
        return
    if s.id not in data["welcomed_users"]:
        data["welcomed_users"].append(s.id)
        save_d(data)
        if data["welcome_active"]:
            await e.reply(data["welcome_msg"])
    txt = (e.raw_text or "").strip()
    if not txt:
        return
    if data["payment_active"] and data["payments"] and any(w in txt for w in ["دفع", "طرق الدفع", "احول فين", "حسابك", "محفظة", "كاشك"]):
        items = []
        for k, v in data["payments"].items():
            if v.strip():
                gw_name = html.escape(PAY_GW.get(k, k))
                clean_code = html.escape(v.strip())
                items.append(f"🔹 <b>{gw_name}</b>\n<code>{clean_code}</code>")
        if items:
            pay_list = "\n\n".join(items)
            await e.reply(f"💳 <b>طرق الدفع المتاحة (اضغط على الكود للنسخ):</b>\n\n{pay_list}", parse_mode="html")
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
                res = await u_cli.inline_query(bot_un, f"{ls[0]} {ls[1]}")
                if res:
                    await res[0].click(e.chat_id, reply_to=e.id)
                    return
            except Exception:
                await e.reply(f"🔴 `*9*7*{ls[0]}*{ls[1]}#`\n🟠 `#7115*1*1*1*{ls[0]}*{ls[1]}#`\n🟢 `*777*1*{ls[0]}*{ls[1]}#`")
                return
    if txt in data["auto_replies"]:
        await e.reply(data["auto_replies"][txt])

async def handle_outgoing(e, u_cli, data):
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
