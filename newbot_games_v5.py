# بوت تليجرام - النسخة 5: نقاط + ترتيب + ألعاب + ذكاء اصطناعي (Gemini) + حماية جروب
import re, datetime, os, sqlite3, logging, random, time, json, asyncio, urllib.request, urllib.error
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationHandlerStop, ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise SystemExit("حط التوكن في BOT_TOKEN الأول: export BOT_TOKEN='...'")

GEMINI_KEY = os.environ.get("GEMINI_API_KEY")
# لو موديل مش شغال البوت بيجرب اللي بعده. تقدر تحط موديلك: export GEMINI_MODEL=اسم
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"] if m]
SYSTEM = "إنت مساعد ودود في جروب تليجرام. جاوب بالعربي المصري باختصار (أقل من 150 كلمة) إلا لو السائل كتب بلغة تانية."
last_ai = {}

def gemini(prompt):
    err = "unknown"
    for m in MODELS:
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % m
        body = json.dumps({"systemInstruction": {"parts": [{"text": SYSTEM}]},
                           "contents": [{"parts": [{"text": prompt[:2000]}]}]}).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.load(r)
            return d["candidates"][0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            err = "%s %d" % (m, e.code)
            if e.code in (400, 401, 403):
                if e.code != 400:
                    break
        except Exception as e:
            err = "%s %s" % (m, type(e).__name__)
    return "ERR:" + err

logging.basicConfig(level=logging.INFO)
db = sqlite3.connect("bot.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS pts (chat INTEGER, uid INTEGER, name TEXT, p INTEGER DEFAULT 0, PRIMARY KEY(chat, uid))")
db.execute("CREATE TABLE IF NOT EXISTS daily (chat INTEGER, uid INTEGER, t INTEGER, PRIMARY KEY(chat, uid))")
db.execute("CREATE TABLE IF NOT EXISTS settings (chat INTEGER PRIMARY KEY, prot INTEGER DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS warns (chat INTEGER, uid INTEGER, n INTEGER DEFAULT 0, PRIMARY KEY(chat, uid))")
db.commit()

def add_points(chat, uid, name, n):
    db.execute("INSERT OR IGNORE INTO pts(chat,uid,name,p) VALUES(?,?,?,0)", (chat, uid, name))
    db.execute("UPDATE pts SET p=p+?, name=? WHERE chat=? AND uid=?", (n, name, chat, uid))
    db.commit()

def get_points(chat, uid):
    r = db.execute("SELECT p FROM pts WHERE chat=? AND uid=?", (chat, uid)).fetchone()
    return r[0] if r else 0

def who(u):
    return u.effective_user.first_name or "مجهول"

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("أهلاً " + who(u) + " 👋\nأنا بوت نقاط وألعاب.\nاكتب /help عشان تشوف الأوامر.")

async def help_cmd(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text(
        "الأوامر:\n"
        "نقاطي (/points) - نقاطك\n"
        "توب (/top) - أعلى 10 في الجروب\n"
        "ايدي (/id) - رقمك\n\n"
        "🎮 الألعاب:\n"
        "يومي (/daily) - هدية كل 24 ساعة\n"
        "عملة 10 (/flip) - صورة ولا كتابة (رهان)\n"
        "زهر 10 (/dice) - زهر ضد البوت (رهان)\n"
        "تخمين (/guess) - خمّن رقم من 1 لـ 20\n"
        "سؤال (/quiz) - سؤال حساب سريع\n"
        "تحويل 10 (/give) - ردّ على حد بالأمر ده عشان تديله نقاط\n\n"
        "🛡️ الحماية (للأدمن، بالرد على الرسالة):\n"
        "تحذير (/warn) - 3 تحذيرات = كتم ساعة\n"
        "كتم 10 (/mute) - كتم بالدقايق | فك كتم (/unmute)\n"
        "طرد (/kick) | حظر (/ban) | فك حظر (/unban)\n"
        "حماية تشغيل / حماية ايقاف (/protect) - مسح الروابط والسبام\n\n"
        "🤖 الذكاء الاصطناعي:\n"
        "اسأل سؤالك (/ai) - اسأل (أو ردّ على رسالة واكتب /ai)\n\n"
        "كل رسالة في الجروب = نقطة")

async def id_cmd(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("رقمك: %d\nرقم الشات: %d" % (u.effective_user.id, u.effective_chat.id))

async def points(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("نقاطك: %d ⭐" % get_points(u.effective_chat.id, u.effective_user.id))

async def top(u: Update, c: ContextTypes.DEFAULT_TYPE):
    rows = db.execute("SELECT name,p FROM pts WHERE chat=? ORDER BY p DESC LIMIT 10", (u.effective_chat.id,)).fetchall()
    if not rows:
        return await u.message.reply_text("لسه مفيش نقاط.")
    medals = ["🥇", "🥈", "🥉"]
    lines = ["%s %s - %d" % (medals[i] if i < 3 else str(i + 1) + ".", n, p) for i, (n, p) in enumerate(rows)]
    await u.message.reply_text("🏆 الترتيب:\n" + "\n".join(lines))

def parse_bet(u, c):
    chat, uid = u.effective_chat.id, u.effective_user.id
    try:
        bet = int(c.args[0])
    except Exception:
        return None, "اكتب الرهان، مثال: /flip 10"
    if bet <= 0:
        return None, "الرهان لازم يكون أكبر من صفر."
    if bet > get_points(chat, uid):
        return None, "نقاطك مش كفاية. معاك %d." % get_points(chat, uid)
    return bet, None

async def daily(u: Update, c: ContextTypes.DEFAULT_TYPE):
    chat, uid = u.effective_chat.id, u.effective_user.id
    r = db.execute("SELECT t FROM daily WHERE chat=? AND uid=?", (chat, uid)).fetchone()
    now = int(time.time())
    if r and now - r[0] < 86400:
        left = 86400 - (now - r[0])
        return await u.message.reply_text("استنى %d ساعة و %d دقيقة." % (left // 3600, left % 3600 // 60))
    db.execute("INSERT OR REPLACE INTO daily VALUES(?,?,?)", (chat, uid, now))
    add_points(chat, uid, who(u), 50)
    await u.message.reply_text("🎁 خدت 50 نقطة! معاك دلوقتي %d." % get_points(chat, uid))

async def flip(u: Update, c: ContextTypes.DEFAULT_TYPE):
    bet, err = parse_bet(u, c)
    if err:
        return await u.message.reply_text(err)
    chat, uid = u.effective_chat.id, u.effective_user.id
    if random.random() < 0.5:
        add_points(chat, uid, who(u), bet)
        await u.message.reply_text("🪙 كسبت! +%d. معاك %d." % (bet, get_points(chat, uid)))
    else:
        add_points(chat, uid, who(u), -bet)
        await u.message.reply_text("🪙 خسرت! -%d. معاك %d." % (bet, get_points(chat, uid)))

async def dice(u: Update, c: ContextTypes.DEFAULT_TYPE):
    bet, err = parse_bet(u, c)
    if err:
        return await u.message.reply_text(err)
    chat, uid = u.effective_chat.id, u.effective_user.id
    a, b = random.randint(1, 6), random.randint(1, 6)
    if a > b:
        add_points(chat, uid, who(u), bet); res = "كسبت +%d" % bet
    elif a < b:
        add_points(chat, uid, who(u), -bet); res = "خسرت -%d" % bet
    else:
        res = "تعادل"
    await u.message.reply_text("🎲 انت: %d | البوت: %d\n%s. معاك %d." % (a, b, res, get_points(chat, uid)))

async def guess(u: Update, c: ContextTypes.DEFAULT_TYPE):
    c.chat_data["guess"] = {"n": random.randint(1, 20), "tries": 4}
    await u.message.reply_text("🔢 فكرت في رقم من 1 لـ 20. عندك 4 محاولات. اكتب رقم.")

async def quiz(u: Update, c: ContextTypes.DEFAULT_TYPE):
    a, b = random.randint(2, 12), random.randint(2, 12)
    op = random.choice(["+", "-", "x"])
    ans = a + b if op == "+" else a - b if op == "-" else a * b
    c.chat_data["quiz"] = {"ans": ans, "t": time.time()}
    await u.message.reply_text("🧠 %d %s %d = ؟\nأول واحد يجاوب صح ياخد 10 نقاط (خلال 30 ثانية)." % (a, op, b))

async def give(u: Update, c: ContextTypes.DEFAULT_TYPE):
    chat, uid = u.effective_chat.id, u.effective_user.id
    rep = u.message.reply_to_message
    if not rep or not rep.from_user or rep.from_user.is_bot or rep.from_user.id == uid:
        return await u.message.reply_text("ردّ على رسالة شخص تاني واكتب /give 10")
    bet, err = parse_bet(u, c)
    if err:
        return await u.message.reply_text(err.replace("/flip", "/give"))
    add_points(chat, uid, who(u), -bet)
    add_points(chat, rep.from_user.id, rep.from_user.first_name or "مجهول", bet)
    await u.message.reply_text("تم تحويل %d نقطة إلى %s ✅" % (bet, rep.from_user.first_name))

async def ai(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not GEMINI_KEY:
        return await u.message.reply_text("الذكاء الاصطناعي مش متفعّل (مفيش GEMINI_API_KEY).")
    q = " ".join(c.args)
    rep = u.message.reply_to_message
    if rep and rep.text:
        q = (q + "\n\n" if q else "") + rep.text
    if not q.strip():
        return await u.message.reply_text("اكتب سؤالك بعد الأمر. مثال: /ai يعني إيه بلوكتشين؟")
    uid = u.effective_user.id
    wait = 8 - (time.time() - last_ai.get(uid, 0))
    if wait > 0:
        return await u.message.reply_text("استنى %d ثواني." % (wait + 1))
    last_ai[uid] = time.time()
    await u.effective_chat.send_action("typing")
    ans = await asyncio.get_running_loop().run_in_executor(None, gemini, q)
    if ans.startswith("ERR:"):
        logging.warning(ans)
        return await u.message.reply_text("الذكاء الاصطناعي مش بيرد دلوقتي (%s). جرب بعد شوية." % ans[4:])
    await u.message.reply_text(ans[:4000])


# ---------------- حماية الجروب ----------------
MAX_WARNS = 3
LINK_RE = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|\b[a-z0-9-]+\.(com|net|org|io|me|xyz|info|ru|co)\b)", re.I)
flood = {}

def prot_on(chat):
    r = db.execute("SELECT prot FROM settings WHERE chat=?", (chat,)).fetchone()
    return bool(r and r[0])

async def is_admin(u, c, uid):
    try:
        m = await c.bot.get_chat_member(u.effective_chat.id, uid)
        return m.status in ("administrator", "creator")
    except Exception:
        return False

def has_link(m):
    for e in (m.entities or []) + (m.caption_entities or []):
        if e.type in ("url", "text_link"):
            return True
    return bool(LINK_RE.search(m.text or m.caption or ""))

def mention(user):
    return user.first_name or "العضو"

def locked():
    return ChatPermissions(can_send_messages=False)

def open_perms():
    return ChatPermissions(can_send_messages=True, can_send_polls=True,
                           can_send_other_messages=True, can_add_web_page_previews=True)

def get_warns(chat, uid):
    r = db.execute("SELECT n FROM warns WHERE chat=? AND uid=?", (chat, uid)).fetchone()
    return r[0] if r else 0

def set_warns(chat, uid, n):
    db.execute("INSERT OR REPLACE INTO warns VALUES(?,?,?)", (chat, uid, n))
    db.commit()

async def mute_user(c, chat, uid, minutes):
    until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
    await c.bot.restrict_chat_member(chat, uid, locked(), until_date=until)

async def give_warn(u, c, user, reason):
    chat = u.effective_chat.id
    n = get_warns(chat, user.id) + 1
    if n >= MAX_WARNS:
        set_warns(chat, user.id, 0)
        try:
            await mute_user(c, chat, user.id, 60)
        except Exception:
            pass
        await c.bot.send_message(chat, "⚠️ %s وصل %d تحذيرات (%s). تم كتمه ساعة." % (mention(user), MAX_WARNS, reason))
    else:
        set_warns(chat, user.id, n)
        await c.bot.send_message(chat, "⚠️ تحذير %d/%d لـ %s (%s)." % (n, MAX_WARNS, mention(user), reason))

async def guard(u: Update, c: ContextTypes.DEFAULT_TYPE):
    m, us = u.message, u.effective_user
    if not m or not us or us.is_bot or not prot_on(u.effective_chat.id):
        return
    chat = u.effective_chat.id
    bad = None
    if has_link(m):
        bad = "ممنوع الروابط"
    else:
        now = time.time()
        L = [t for t in flood.get((chat, us.id), []) if now - t < 8] + [now]
        flood[(chat, us.id)] = L
        if len(L) > 5:
            bad = "سبام"
            flood[(chat, us.id)] = []
    if not bad or await is_admin(u, c, us.id):
        return
    try:
        await m.delete()
    except Exception:
        pass
    if bad == "سبام":
        try:
            await mute_user(c, chat, us.id, 5)
            await c.bot.send_message(chat, "🔇 %s اتكتم 5 دقايق بسبب السبام." % mention(us))
        except Exception:
            pass
    else:
        await give_warn(u, c, us, bad)
    raise ApplicationHandlerStop

async def admin_target(u, c):
    """يرجع (target_user) لو الأمر من أدمن وبالرد على شخص عادي، غير كده يرد برسالة ويرجع None."""
    if u.effective_chat.type == "private":
        await u.message.reply_text("الأمر ده للجروبات بس.")
        return None
    if not await is_admin(u, c, u.effective_user.id):
        await u.message.reply_text("الأمر ده للأدمن بس.")
        return None
    rep = u.message.reply_to_message
    if not rep or not rep.from_user:
        await u.message.reply_text("ردّ على رسالة الشخص واكتب الأمر.")
        return None
    t = rep.from_user
    if t.id == c.bot.id or await is_admin(u, c, t.id):
        await u.message.reply_text("مينفعش مع الأدمن أو البوت.")
        return None
    return t

async def warn_cmd(u, c):
    t = await admin_target(u, c)
    if t:
        await give_warn(u, c, t, "من الأدمن")

async def mute_cmd(u, c):
    t = await admin_target(u, c)
    if not t:
        return
    try:
        mins = int(c.args[0]) if c.args else 60
    except ValueError:
        mins = 60
    try:
        await mute_user(c, u.effective_chat.id, t.id, max(1, mins))
        await u.message.reply_text("🔇 تم كتم %s لمدة %d دقيقة." % (mention(t), max(1, mins)))
    except Exception:
        await u.message.reply_text("معرفتش أكتمه. اتأكد إن البوت أدمن وعنده صلاحية تقييد الأعضاء.")

async def unmute_cmd(u, c):
    t = await admin_target(u, c)
    if not t:
        return
    try:
        await c.bot.restrict_chat_member(u.effective_chat.id, t.id, open_perms())
        set_warns(u.effective_chat.id, t.id, 0)
        await u.message.reply_text("🔊 تم فك الكتم عن %s." % mention(t))
    except Exception:
        await u.message.reply_text("معرفتش أفك الكتم. اتأكد إن البوت أدمن.")

async def kick_cmd(u, c):
    t = await admin_target(u, c)
    if not t:
        return
    try:
        await c.bot.ban_chat_member(u.effective_chat.id, t.id)
        await c.bot.unban_chat_member(u.effective_chat.id, t.id)
        await u.message.reply_text("👢 تم طرد %s (يقدر يرجع بلينك)." % mention(t))
    except Exception:
        await u.message.reply_text("معرفتش أطرده. اتأكد إن البوت أدمن وعنده صلاحية الحظر.")

async def ban_cmd(u, c):
    t = await admin_target(u, c)
    if not t:
        return
    try:
        await c.bot.ban_chat_member(u.effective_chat.id, t.id)
        await u.message.reply_text("⛔ تم حظر %s." % mention(t))
    except Exception:
        await u.message.reply_text("معرفتش أحظره. اتأكد إن البوت أدمن وعنده صلاحية الحظر.")

async def unban_cmd(u, c):
    if u.effective_chat.type == "private" or not await is_admin(u, c, u.effective_user.id):
        return await u.message.reply_text("الأمر ده للأدمن بس في الجروب.")
    rep = u.message.reply_to_message
    if not rep or not rep.from_user:
        return await u.message.reply_text("ردّ على رسالة قديمة للشخص واكتب الأمر.")
    try:
        await c.bot.unban_chat_member(u.effective_chat.id, rep.from_user.id, only_if_banned=True)
        await u.message.reply_text("✅ تم فك الحظر عن %s." % mention(rep.from_user))
    except Exception:
        await u.message.reply_text("معرفتش أفك الحظر.")

async def protect_cmd(u, c):
    chat = u.effective_chat.id
    if u.effective_chat.type == "private":
        return await u.message.reply_text("الحماية للجروبات بس.")
    arg = (c.args[0] if c.args else "").lower()
    if arg not in ("تشغيل", "on", "ايقاف", "إيقاف", "off"):
        st = "شغالة ✅" if prot_on(chat) else "مقفولة ❌"
        return await u.message.reply_text("الحماية دلوقتي: %s\nلتغييرها (للأدمن): حماية تشغيل / حماية ايقاف" % st)
    if not await is_admin(u, c, u.effective_user.id):
        return await u.message.reply_text("الأمر ده للأدمن بس.")
    on = arg in ("تشغيل", "on")
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (chat, 1 if on else 0))
    db.commit()
    await u.message.reply_text("🛡️ الحماية اتشغلت: بتمسح الروابط والسبام وتحذّر. لازم البوت يكون أدمن." if on else "🛡️ الحماية اتقفلت.")

ALIASES = {"الاوامر": help_cmd, "الأوامر": help_cmd, "اوامر": help_cmd, "ايدي": id_cmd,
           "نقاطي": points, "توب": top, "ترتيب": top, "يومي": daily, "عملة": flip,
           "زهر": dice, "تخمين": guess, "سؤال": quiz, "تحويل": give, "اسأل": ai, "اسال": ai,
           "تحذير": warn_cmd, "كتم": mute_cmd, "طرد": kick_cmd, "حظر": ban_cmd, "حماية": protect_cmd}
TWO_WORDS = {"فك كتم": unmute_cmd, "فك حظر": unban_cmd, "الغاء كتم": unmute_cmd, "الغاء حظر": unban_cmd}

async def on_text(u: Update, c: ContextTypes.DEFAULT_TYPE):
    us = u.effective_user
    if not us or us.is_bot or not u.message or not u.message.text:
        return
    chat, txt = u.effective_chat.id, u.message.text.strip()
    parts = txt.split()
    fn = ALIASES.get(parts[0]) if parts else None
    if len(parts) >= 2 and " ".join(parts[:2]) in TWO_WORDS:
        c.args = parts[2:]
        return await TWO_WORDS[" ".join(parts[:2])](u, c)
    if fn:
        c.args = parts[1:]
        return await fn(u, c)
    try:
        num = int(txt)
    except ValueError:
        num = None
    q = c.chat_data.get("quiz")
    if q and num is not None:
        if time.time() - q["t"] > 30:
            c.chat_data.pop("quiz")
        elif num == q["ans"]:
            c.chat_data.pop("quiz")
            add_points(chat, us.id, who(u), 10)
            await u.message.reply_text("✅ صح يا %s! +10 نقاط." % who(u))
    g = c.chat_data.get("guess")
    if g and num is not None:
        if num == g["n"]:
            c.chat_data.pop("guess")
            add_points(chat, us.id, who(u), 20)
            await u.message.reply_text("🎯 برافو! الرقم %d. +20 نقطة." % num)
        else:
            g["tries"] -= 1
            if g["tries"] <= 0:
                c.chat_data.pop("guess")
                await u.message.reply_text("خلصت المحاولات. الرقم كان %d." % g["n"])
            else:
                await u.message.reply_text(("اكبر ⬆️" if num < g["n"] else "اصغر ⬇️") + " باقي %d." % g["tries"])
    add_points(chat, us.id, who(u), 1)

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    for name, fn in [("start", start), ("help", help_cmd), ("id", id_cmd), ("points", points), ("top", top),
                     ("daily", daily), ("flip", flip), ("dice", dice), ("guess", guess), ("quiz", quiz), ("give", give), ("ai", ai),
                     ("warn", warn_cmd), ("mute", mute_cmd), ("unmute", unmute_cmd), ("kick", kick_cmd),
                     ("ban", ban_cmd), ("unban", unban_cmd), ("protect", protect_cmd)]:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.StatusUpdate.ALL, guard), group=-1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()

if __name__ == "__main__":
    main()
