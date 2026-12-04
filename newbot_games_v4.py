# بوت تليجرام - النسخة 4: نقاط + ترتيب + ألعاب + ذكاء اصطناعي (Gemini)
import os, sqlite3, logging, random, time, json, asyncio, urllib.request, urllib.error
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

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

ALIASES = {"الاوامر": help_cmd, "الأوامر": help_cmd, "اوامر": help_cmd, "ايدي": id_cmd,
           "نقاطي": points, "توب": top, "ترتيب": top, "يومي": daily, "عملة": flip,
           "زهر": dice, "تخمين": guess, "سؤال": quiz, "تحويل": give, "اسأل": ai, "اسال": ai}

async def on_text(u: Update, c: ContextTypes.DEFAULT_TYPE):
    us = u.effective_user
    if not us or us.is_bot or not u.message or not u.message.text:
        return
    chat, txt = u.effective_chat.id, u.message.text.strip()
    parts = txt.split()
    fn = ALIASES.get(parts[0]) if parts else None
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
                     ("daily", daily), ("flip", flip), ("dice", dice), ("guess", guess), ("quiz", quiz), ("give", give), ("ai", ai)]:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()

if __name__ == "__main__":
    main()
