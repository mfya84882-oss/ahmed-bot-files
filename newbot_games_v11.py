# بوت تليجرام - النسخة 11: نقاط + ترتيب + ألعاب + ذكاء اصطناعي (Gemini) + حماية جروب + تواصل مع المالك + موسيقى + ردود + تحميل وقرآن وأذان
import json, re, datetime, os, tempfile, shutil, glob, urllib.request, urllib.parse, sqlite3, logging, random, time, json, asyncio, urllib.request, urllib.error
from telegram import Update, ChatPermissions, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationHandlerStop, ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

try:
    OWNER_ID = int(os.environ.get("OWNER_ID", "7222040716"))
except ValueError:
    OWNER_ID = 7222040716
WELCOME_PHOTO = "welcome.jpg"  # اختياري: حط صورة بالاسم ده جنب الملف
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
# لا تسمح للمكتبات بطباعة رابط الـ API (فيه التوكن) في اللوج
for _n in ("httpx", "httpcore", "telegram", "telegram.ext", "apscheduler", "urllib3"):
    logging.getLogger(_n).setLevel(logging.WARNING)
db = sqlite3.connect("bot.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS pts (chat INTEGER, uid INTEGER, name TEXT, p INTEGER DEFAULT 0, PRIMARY KEY(chat, uid))")
db.execute("CREATE TABLE IF NOT EXISTS daily (chat INTEGER, uid INTEGER, t INTEGER, PRIMARY KEY(chat, uid))")
db.execute("CREATE TABLE IF NOT EXISTS settings (chat INTEGER PRIMARY KEY, prot INTEGER DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS warns (chat INTEGER, uid INTEGER, n INTEGER DEFAULT 0, PRIMARY KEY(chat, uid))")
db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, name TEXT, username TEXT, joined TEXT DEFAULT CURRENT_TIMESTAMP)")
db.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)")
db.execute("CREATE TABLE IF NOT EXISTS replies (keyword TEXT PRIMARY KEY, answer TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS gset (name TEXT PRIMARY KEY, value TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY, title TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS music_queue (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, file_id TEXT, title TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS relay (owner_msg INTEGER PRIMARY KEY, user_id INTEGER)")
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

WELCOME_TEXT = """👑 أهلاً وسهلاً بك في إمبراطورية مافيا 👑

🔥 نورت عرش الإمبراطورية!
أنت الآن داخل عالم MAFIA BOT.

⚜️ مميزات البوت:
• نظام تواصل مباشر مع الإدارة
• ردود تلقائية
• نقاط وترتيب وألعاب وتحديات
• ذكاء اصطناعي وحماية للجروبات

👑 صاحب الإمبراطورية: عمك مفيا الهولندي

🔥 اختار من الأزرار وابدأ رحلتك!

📩 تنبيه: رسائلك المرسلة للبوت في الخاص قد يطلع عليها مالك البوت للرد على استفساراتك."""

AUTO_REPLIES = {
    "السلام عليكم": ["وعليكم السلام ورحمة الله وبركاته 👑", "أهلاً بيك في إمبراطورية مافيا 🔥"],
    "صباح الخير": ["صباح الفل والنور 🌹", "صباح الإمبراطورية 👑"],
    "مساء الخير": ["مساء النور يا غالي 🔥"],
    "ازيك": ["الحمد لله! نورت مافيا 👑", "تمام يا بطل، أخبارك إيه؟"],
    "عامل ايه": ["أنا تمام ومستني أوامرك 👑"],
    "اسمك ايه": ["أنا MAFIA BOT 👑"],
    "مين صاحبك": ["صاحب الإمبراطورية هو عمك مفيا الهولندي 👑"],
    "شكرا": ["العفو يا بطل ❤️", "تحت أمرك دايماً 👑"],
    "مساعدة": ["اختار زر قائمة الأوامر أو تواصل مع الإدارة 📩"],
    "باي": ["في أمان الله، نورتنا 👑"],
}
DEFAULT_REPLIES = ["وصلت رسالتك 👑 تحب أساعدك في إيه؟", "أنا معاك، وضّحلي طلبك 🔥",
                   "نورت إمبراطورية مافيا! استخدم الأزرار أو اكتب طلبك.",
                   "رسالتك وصلت، ولو محتاج الإدارة اكتب تفاصيل طلبك 📩"]

KEYBOARD = ReplyKeyboardMarkup([
    [KeyboardButton("👑 لوحة مافيا"), KeyboardButton("📋 قائمة الأوامر")],
    [KeyboardButton("🛡️ الحماية والأمان"), KeyboardButton("🎮 الألعاب")],
    [KeyboardButton("🏆 نقاطي"), KeyboardButton("🎵 الموسيقى")],
    [KeyboardButton("👤 حسابي"), KeyboardButton("📞 الدعم")],
    [KeyboardButton("📞 تواصل مع الإدارة"), KeyboardButton("ℹ️ معلومات البوت")],
    [KeyboardButton("🌟 مزايا اخرى")],
], resize_keyboard=True)

def get_set(name, default="on"):
    r = db.execute("SELECT value FROM gset WHERE name=?", (name,)).fetchone()
    return r[0] if r else default

def is_owner(u):
    return bool(u.effective_user) and u.effective_user.id == OWNER_ID

def register(us):
    db.execute("INSERT OR IGNORE INTO users(user_id,name,username) VALUES(?,?,?)", (us.id, us.full_name, us.username))
    db.execute("UPDATE users SET name=?, username=? WHERE user_id=?", (us.full_name, us.username, us.id))
    db.commit()

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    us = u.effective_user
    if u.effective_chat.type != "private":
        return await u.message.reply_text("أهلاً " + who(u) + " 👋\nاكتب الاوامر عشان تشوف الأوامر.")
    new = db.execute("SELECT 1 FROM users WHERE user_id=?", (us.id,)).fetchone() is None
    register(us)
    sent = False
    if os.path.exists(WELCOME_PHOTO):
        try:
            with open(WELCOME_PHOTO, "rb") as f:
                await u.message.reply_photo(f, caption=WELCOME_TEXT, reply_markup=KEYBOARD)
            sent = True
        except Exception as e:
            logging.warning("Photo error: %s", e)
    if not sent:
        await u.message.reply_text(WELCOME_TEXT, reply_markup=KEYBOARD)
    if new and us.id != OWNER_ID:
        try:
            await c.bot.send_message(OWNER_ID, "👤 مستخدم جديد دخل البوت\n\nالاسم: %s\nالمعرف: @%s\nID: %d" % (us.full_name, us.username or "لا يوجد", us.id))
        except Exception:
            pass

async def myid(u, c):
    await u.message.reply_text("🆔 ID الخاص بك: %d" % u.effective_user.id)

async def relay_to_owner(u, c):
    """يبعت رسالة العضو (أي نوع) للمالك، ويفتكر رسالة المالك عشان الرد."""
    us, m = u.effective_user, u.message
    register(us)
    txt = m.text or m.caption or "[وسائط]"
    db.execute("INSERT INTO messages(user_id,text) VALUES(?,?)", (us.id, txt[:3000]))
    db.commit()
    try:
        await c.bot.send_message(OWNER_ID, "📩 رسالة جديدة\n\n👤 الاسم: %s\n🔗 المعرف: @%s\n🆔 ID: %d\n\n↩️ ردّ على الرسالة المنسوخة تحتها للرد على العضو." % (us.full_name, us.username or "لا يوجد", us.id))
        cp = await c.bot.copy_message(OWNER_ID, m.chat.id, m.message_id)
        db.execute("INSERT OR REPLACE INTO relay VALUES(?,?)", (cp.message_id, us.id))
        db.commit()
    except Exception as e:
        logging.error("Relay error: %s", e)

async def owner_reply(u, c):
    """المالك بيرد على رسالة منسوخة -> الرد يوصل للعضو. بيرجع True لو اتعامل معاها."""
    m = u.message
    if not m.reply_to_message:
        return False
    r = db.execute("SELECT user_id FROM relay WHERE owner_msg=?", (m.reply_to_message.message_id,)).fetchone()
    if not r:
        return False
    try:
        await c.bot.copy_message(r[0], OWNER_ID, m.message_id)
        await m.reply_text("✅ تم إرسال ردك للعضو.")
    except Exception as e:
        await m.reply_text("❌ تعذر إرسال الرد: %s" % e)
    return True

async def private_media(u, c):
    if is_owner(u):
        await owner_reply(u, c)
    else:
        await relay_to_owner(u, c)
        await u.message.reply_text("وصلت رسالتك للإدارة 📩", reply_markup=KEYBOARD)

def owner_only(fn):
    async def w(u, c):
        if is_owner(u) and u.effective_chat.type == "private":
            return await fn(u, c)
    return w

@owner_only
async def panel(u, c):
    await u.message.reply_text("👑 لوحة تحكم المالك\n\n/stats - الإحصائيات\n/users - عدد المستخدمين\n"
        "/broadcast نص - إعلان لكل المستخدمين\n/addreply كلمة | رد - إضافة رد تلقائي\n"
        "/delreply كلمة - حذف رد\n/replies - الردود المخصصة")

@owner_only
async def stats(u, c):
    n = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    k = db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    await u.message.reply_text("📊 إحصائيات\n\n👥 المستخدمون: %d\n👥 الجروبات المسجلة: %d\n📩 الرسائل المستلمة: %d\n🤖 الرد التلقائي: %s\n⚙️ حالة البوت: يعمل" % (n, db.execute("SELECT COUNT(*) FROM chats").fetchone()[0], k, get_set("autoreply")))

@owner_only
async def users_cmd(u, c):
    await u.message.reply_text("👥 إجمالي المستخدمين: %d" % db.execute("SELECT COUNT(*) FROM users").fetchone()[0])

@owner_only
async def addreply(u, c):
    content = u.message.text.partition(" ")[2]
    if "|" not in content:
        return await u.message.reply_text("استخدم:\n/addreply كلمة | الرد")
    k, a = [x.strip() for x in content.split("|", 1)]
    if not k or not a:
        return await u.message.reply_text("اكتب الكلمة والرد بشكل صحيح.")
    db.execute("INSERT OR REPLACE INTO replies VALUES(?,?)", (k.lower(), a))
    db.commit()
    await u.message.reply_text("✅ تم حفظ الرد التلقائي.")

@owner_only
async def delreply(u, c):
    k = u.message.text.partition(" ")[2].strip().lower()
    if not k:
        return await u.message.reply_text("استخدم /delreply كلمة")
    db.execute("DELETE FROM replies WHERE keyword=?", (k,))
    db.commit()
    await u.message.reply_text("✅ تم حذف الرد.")

@owner_only
async def replies_cmd(u, c):
    rows = db.execute("SELECT keyword,answer FROM replies").fetchall()
    if not rows:
        return await u.message.reply_text("لا توجد ردود مخصصة.")
    await u.message.reply_text(("📋 الردود المخصصة:\n\n" + "\n\n".join("🔹 %s = %s" % r for r in rows))[:4000])

@owner_only
async def broadcast(u, c):
    text = u.message.text.partition(" ")[2].strip()
    if not text:
        return await u.message.reply_text("استخدم:\n/broadcast نص الإعلان")
    ids = db.execute("SELECT user_id FROM users").fetchall()
    ok = bad = 0
    st = await u.message.reply_text("📢 جاري الإرسال...")
    for (uid,) in ids:
        try:
            await c.bot.send_message(uid, text)
            ok += 1
        except Exception:
            bad += 1
        await asyncio.sleep(0.04)
    await st.edit_text("✅ انتهى الإرسال\n\nوصل: %d\nتعذر: %d" % (ok, bad))

async def btn_home(u, c):
    await u.message.reply_text("👑 أهلاً بك في لوحة مافيا\n\nإمبراطورية الخدمات والترفيه 🔥")

async def btn_security(u, c):
    await u.message.reply_text("🛡️ قسم الحماية\n\nضيف البوت في جروبك كأدمن (حذف رسائل + كتم + حظر)، واكتب في الجروب: حماية تشغيل.\n"
        "أوامر الأدمن بالرد: تحذير، كتم، فك كتم، طرد، حظر، فك حظر.")

async def btn_games(u, c):
    await u.message.reply_text("🎮 الألعاب\n\nيومي - هدية\nعملة 10 - صورة ولا كتابة\nزهر 10 - زهر ضد البوت\nتخمين - خمّن الرقم\nسؤال - سؤال حساب\n🤖 اسأل <سؤال> - الذكاء الاصطناعي")

async def btn_account(u, c):
    us = u.effective_user
    await u.message.reply_text("👤 ملفك الشخصي\n\nالاسم: %s\nالمعرف: @%s\nID: %d\nنقاطك: %d ⭐" % (us.full_name, us.username or "لا يوجد", us.id, get_points(u.effective_chat.id, us.id)))

async def btn_contact(u, c):
    await u.message.reply_text("📩 اكتب رسالتك هنا مباشرة وهتوصل لإدارة مافيا.\nتنبيه: مالك البوت بيشوف الرسائل دي عشان يرد عليك.")

async def btn_about(u, c):
    await u.message.reply_text("👑 MAFIA BOT\n\nبوت تواصل ونقاط وألعاب وحماية وذكاء اصطناعي.\nصاحب البوت: عمك مفيا الهولندي")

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
        "تحذير (/warn) - 3 تحذيرات = حظر نهائي\n"
        "كتم 10 (/mute) - كتم بالدقايق | فك كتم (/unmute)\n"
        "طرد (/kick) | حظر (/ban) | فك حظر (/unban)\n"
        "حماية تشغيل / حماية ايقاف (/protect) - مسح الروابط والسبام\n\n"
        "🎵 الموسيقى (ملفات صوتية في الجروب):\n"
        "شغل (/play) - ردّ على ملف صوتي | /queue /next /stopmusic\n"
        "📜 قوانين (/rules)\n\n"
        "🎧 تحميل وموسيقى:\n"
        "شغل / تنزيل + اسم - أغنية | فيديو / تحميل + اسم - فيديو\n"
        "تشغيل عشوائي | بحث + اسم | ميكس + اسم | اغاني\n"
        "سوشيال + رابط (تيك توك / فيسبوك / انستجرام)\n"
        "قران (أو قران 36) | تفعيل الاذان القاهرة | الغاء الاذان\n"
        "بنج | سورس\n\n"
        "🌟 محتوى:\n"
        "اذكار | شعر | اقتباسات | قصص | قران (آية عشوائية بصوت)\n"
        "ختمة + عدد الصفحات (متابعة ختمتك) | مزايا اخرى (قائمة)\n"
        "هيدرات، جداريات، ميمز، ايدت، افتارات... (المالك يضيفها: ردّ على صورة بـ اضف + القسم)\n\n"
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
            await c.bot.ban_chat_member(chat, user.id)
            await c.bot.send_message(chat, "⛔ %s وصل %d تحذيرات (%s). تم حظره نهائياً." % (mention(user), MAX_WARNS, reason))
        except Exception:
            await c.bot.send_message(chat, "⚠️ %s وصل %d تحذيرات (%s) لكن معرفتش أحظره. اتأكد إن البوت أدمن." % (mention(user), MAX_WARNS, reason))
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
    if c.args and c.args[0].isdigit():
        try:
            await c.bot.unban_chat_member(u.effective_chat.id, int(c.args[0]), only_if_banned=True)
            return await u.message.reply_text("✅ تم فك الحظر.")
        except Exception:
            return await u.message.reply_text("معرفتش أفك الحظر.")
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
@owner_only
async def autoreply_cmd(u, c):
    v = (c.args[0] if c.args else "").lower()
    if v not in ("on", "off"):
        return await u.message.reply_text("استخدم /autoreply on أو /autoreply off\nدلوقتي: %s" % get_set("autoreply"))
    db.execute("INSERT OR REPLACE INTO gset VALUES('autoreply',?)", (v,))
    db.commit()
    await u.message.reply_text("✅ تم تحديث الرد التلقائي: %s" % v)

async def rules_cmd(u, c):
    await u.message.reply_text("📜 قوانين الجروب\n\n1- الاحترام المتبادل.\n2- ممنوع الإزعاج والسبام.\n3- ممنوع نشر الروابط دون إذن الإدارة.\n4- الالتزام بتعليمات المشرفين.")

async def welcome_new(u, c):
    for us in (u.message.new_chat_members or []):
        if not us.is_bot:
            await u.message.reply_text("👑 أهلاً %s\nنورت جروب مافيا!" % (us.full_name or ""))

async def play_cmd(u, c):
    if u.effective_chat.type == "private":
        return await u.message.reply_text("استخدم الأمر في الجروب بالرد على ملف صوتي.")
    src = u.message.reply_to_message
    if not src:
        return await u.message.reply_text("🎵 ردّ على رسالة فيها ملف صوتي واكتب: شغل")
    if src.audio:
        fid, title = src.audio.file_id, src.audio.title or src.audio.file_name or "ملف صوتي"
    elif src.document and (src.document.mime_type or "").startswith("audio/"):
        fid, title = src.document.file_id, src.document.file_name or "ملف صوتي"
    else:
        return await u.message.reply_text("❌ الرسالة دي مفيهاش ملف صوتي.")
    db.execute("INSERT INTO music_queue(chat_id,file_id,title) VALUES(?,?,?)", (u.effective_chat.id, fid, title))
    db.commit()
    await u.message.reply_text("✅ تمت إضافة %s." % title)
    await send_next_music(u, c)

async def send_next_music(u, c):
    chat = u.effective_chat.id
    r = db.execute("SELECT id,file_id,title FROM music_queue WHERE chat_id=? ORDER BY id LIMIT 1", (chat,)).fetchone()
    if not r:
        return await u.message.reply_text("🎵 القائمة فاضية.")
    db.execute("DELETE FROM music_queue WHERE id=?", (r[0],))
    db.commit()
    try:
        await c.bot.send_audio(chat, r[1], caption="🎵 MAFIA MUSIC\n🎧 %s" % r[2])
    except Exception:
        await u.message.reply_text("❌ معرفتش أبعت الملف الصوتي.")

async def queue_cmd(u, c):
    rows = db.execute("SELECT title FROM music_queue WHERE chat_id=? ORDER BY id", (u.effective_chat.id,)).fetchall()
    if not rows:
        return await u.message.reply_text("🎵 قائمة الانتظار فاضية.")
    await u.message.reply_text(("🎶 قائمة الموسيقى:\n\n" + "\n".join("%d. %s" % (i, r[0]) for i, r in enumerate(rows, 1)))[:4000])

async def next_cmd(u, c):
    if u.effective_chat.type != "private" and await is_admin(u, c, u.effective_user.id):
        await send_next_music(u, c)
    else:
        await u.message.reply_text("❌ الأمر للمشرفين فقط في الجروب.")

async def stopmusic_cmd(u, c):
    if u.effective_chat.type != "private" and await is_admin(u, c, u.effective_user.id):
        db.execute("DELETE FROM music_queue WHERE chat_id=?", (u.effective_chat.id,))
        db.commit()
        await u.message.reply_text("⏹️ تم مسح قائمة الموسيقى.")
    else:
        await u.message.reply_text("❌ الأمر للمشرفين فقط في الجروب.")

async def btn_music(u, c):
    await u.message.reply_text("🎵 لتشغيل ملف صوتي داخل الجروب:\nابعت الملف الصوتي ثم ردّ عليه بـ: شغل (أو /play)\n/queue - القائمة\n/next - التالي (للأدمن)\n/stopmusic - مسح القائمة (للأدمن)\n\nدي ملفات صوتية في الشات، مش بث مباشر.")

async def btn_panel(u, c):
    if is_owner(u) and u.effective_chat.type == "private":
        await panel(u, c)

DEFAULT_GROUP = {"السلام عليكم": "وعليكم السلام ورحمة الله وبركاته 👑", "صباح الخير": "صباح النور ☀️",
                 "مساء الخير": "مساء الفل 🌙", "عامل ايه": "تمام يا زعيم، نورت مافيا 👑",
                 "شكرا": "العفو يا زعيم ❤️", "اسمك ايه": "أنا MAFIA BOT 🤖"}

async def group_replies(u, txt):
    if get_set("autoreply") != "on":
        return
    low = txt.lower()
    for k, a in db.execute("SELECT keyword,answer FROM replies").fetchall():
        if k in low:
            return await u.message.reply_text(a)
    for k, a in DEFAULT_GROUP.items():
        if k in txt:
            return await u.message.reply_text(a)

ALIASES.update({"قوانين": rules_cmd, "القوانين": rules_cmd})

# ---------------- تحميل وموسيقى وقرآن وأذان ----------------
# محتاج: pip install yt-dlp tzdata   (و pkg install ffmpeg اختياري)
# اختياري: YT_COOKIES=/path/cookies.txt لو يوتيوب طلب تسجيل دخول، و YT_PROXY لو عندك بروكسي
MAX_BYTES = 49 * 1024 * 1024
dl_lock = asyncio.Semaphore(1)
last_dl = {}
REPO_URL = "https://github.com/mfya84882-oss/ahmed-bot-files"
SOCIAL_HOSTS = ("tiktok.com", "facebook.com", "fb.watch", "fb.com", "instagram.com")
RANDOM_ARTISTS = ["عمرو دياب", "تامر حسني", "محمد منير", "ام كلثوم", "عبد الحليم حافظ", "شيرين", "حماقي",
                  "محمد رمضان", "حسين الجسمي", "كاظم الساهر", "ويجز", "مروان موسى", "فيروز", "ماجد المهندس"]
db.execute("CREATE TABLE IF NOT EXISTS songs (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE)")
db.execute("CREATE TABLE IF NOT EXISTS adhan (chat INTEGER PRIMARY KEY, city TEXT, country TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS adhan_sent (chat INTEGER, day TEXT, prayer TEXT, PRIMARY KEY(chat, day, prayer))")
db.commit()

def _ydl_base(outdir):
    o = {"quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 30, "retries": 3,
         "outtmpl": os.path.join(outdir, "f_%(id)s.%(ext)s"), "max_filesize": MAX_BYTES}
    if os.environ.get("YT_COOKIES"):
        o["cookiefile"] = os.environ["YT_COOKIES"]
    if os.environ.get("YT_PROXY"):
        o["proxy"] = os.environ["YT_PROXY"]
    return o

def _download(target, kind, outdir):
    """بينزّل ملف (audio/video). بيرجع (path, title) أو يرفع خطأ."""
    import yt_dlp
    limit = 900 if kind == "audio" else 600
    fmt = "bestaudio[ext=m4a]/bestaudio" if kind == "audio" else "best[ext=mp4][height<=480]/best[ext=mp4]/best[height<=480]/best"
    last = None
    is_yt = target.startswith("ytsearch") or "youtu" in target
    for client in ((None, "android_vr", "web_embedded", "mweb", "tv") if is_yt else (None,)):
        o = _ydl_base(outdir)
        o["format"] = fmt
        o["match_filter"] = yt_dlp.utils.match_filter_func("duration < %d" % limit)
        if client:
            o["extractor_args"] = {"youtube": {"player_client": [client]}}
        try:
            with yt_dlp.YoutubeDL(o) as y:
                info = y.extract_info(target, download=True)
            if info and info.get("entries"):
                info = next((e for e in info["entries"] if e), None)
            files = [f for f in glob.glob(os.path.join(outdir, "f_*")) if not f.endswith((".part", ".ytdl"))]
            if info and files:
                return files[0], (info.get("title") or "ملف")
            last = "طويل أو كبير"
        except Exception as e:
            last = str(e)[:200]
    raise RuntimeError(last or "فشل")

def _search(q, n=5):
    import yt_dlp
    o = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True, "socket_timeout": 20}
    if os.environ.get("YT_PROXY"):
        o["proxy"] = os.environ["YT_PROXY"]
    with yt_dlp.YoutubeDL(o) as y:
        r = y.extract_info("ytsearch%d:%s" % (n, q), download=False)
    return [(e.get("title") or "?", "https://www.youtube.com/watch?v=" + e["id"], e.get("duration") or 0) for e in (r.get("entries") or []) if e]

async def _cooldown(u, secs=15):
    uid = u.effective_user.id
    w = secs - (time.time() - last_dl.get(uid, 0))
    if w > 0:
        await u.message.reply_text("استنى %d ثانية." % (w + 1))
        return False
    last_dl[uid] = time.time()
    return True

async def fetch_send(u, c, kind, target, label=None):
    st = await u.message.reply_text("⏳ جاري التحميل...")
    d = tempfile.mkdtemp(prefix="bot_")
    try:
        async with dl_lock:
            path, title = await asyncio.get_running_loop().run_in_executor(None, _download, target, kind, d)
        if os.path.getsize(path) > MAX_BYTES:
            return await st.edit_text("❌ الملف أكبر من 49 ميجا (حد تليجرام للبوتات).")
        with open(path, "rb") as f:
            if kind == "audio":
                await c.bot.send_audio(u.effective_chat.id, f, title=title[:60], caption="🎧 " + title[:200],
                                       reply_to_message_id=u.message.message_id)
            else:
                await c.bot.send_video(u.effective_chat.id, f, caption="🎬 " + title[:200],
                                       reply_to_message_id=u.message.message_id, supports_streaming=True)
        try:
            await st.delete()
        except Exception:
            pass
        return True
    except Exception as e:
        logging.warning("download error: %s", e)
        msg = str(e)
        if "Sign in" in msg or "bot" in msg.lower():
            hint = "يوتيوب رفض الطلب (بيشك إنه بوت). جرب بعد شوية أو حط YT_COOKIES."
        elif "طويل" in msg:
            hint = "المقطع طويل أو كبير (الحد 15 دقيقة صوت، 10 دقايق فيديو، 49 ميجا)."
        else:
            hint = "معرفتش أحمّله. جرب اسم تاني أو رابط."
        await st.edit_text("❌ " + hint)
    finally:
        shutil.rmtree(d, ignore_errors=True)

def _need_arg(c):
    return " ".join(c.args or []).strip()

async def song_cmd(u, c):
    src = u.message.reply_to_message
    if not _need_arg(c) and src and (src.audio or src.document):
        return await play_cmd(u, c)
    q = _need_arg(c)
    if not q:
        return await u.message.reply_text("اكتب اسم الأغنية بعد الأمر. مثال: شغل خليك معايا")
    if await _cooldown(u):
        await fetch_send(u, c, "audio", q if q.startswith("http") else "ytsearch1:" + q)

async def video_cmd(u, c):
    q = _need_arg(c)
    if not q:
        return await u.message.reply_text("اكتب اسم الفيديو بعد الأمر. مثال: فيديو خليك معايا")
    if await _cooldown(u):
        await fetch_send(u, c, "video", q if q.startswith("http") else "ytsearch1:" + q)

async def social_cmd(u, c):
    url = _need_arg(c)
    host = urllib.parse.urlparse(url).netloc.lower()
    if not url.startswith("http") or not any(h in host for h in SOCIAL_HOSTS):
        return await u.message.reply_text("اكتب: سوشيال + رابط (تيك توك / فيسبوك / انستجرام)")
    if await _cooldown(u):
        await fetch_send(u, c, "video", url)

async def random_cmd(u, c):
    names = [r[0] for r in db.execute("SELECT name FROM songs").fetchall()]
    q = random.choice(names) if names else random.choice(RANDOM_ARTISTS) + " اغنية"
    if await _cooldown(u):
        if not names:
            try:
                res = await asyncio.get_running_loop().run_in_executor(None, _search, q, 8)
                if res:
                    return await fetch_send(u, c, "audio", random.choice(res)[1])
            except Exception:
                pass
        await fetch_send(u, c, "audio", "ytsearch1:" + q)

async def search_cmd(u, c):
    q = _need_arg(c)
    if not q:
        return await u.message.reply_text("اكتب: بحث + اسم. مثال: بحث عمرو دياب")
    if not await _cooldown(u, 5):
        return
    try:
        res = await asyncio.get_running_loop().run_in_executor(None, _search, q, 5)
    except Exception:
        return await u.message.reply_text("❌ معرفتش أبحث دلوقتي.")
    if not res:
        return await u.message.reply_text("مفيش نتايج.")
    lines = ["%d. %s (%d:%02d)\n%s" % (i, t, d // 60, d % 60, l) for i, (t, l, d) in enumerate(res, 1)]
    await u.message.reply_text("🔎 نتايج «%s»:\n\n%s\n\nللتشغيل: شغل + الاسم أو الرابط" % (q, "\n\n".join(lines)), disable_web_page_preview=True)

async def mix_cmd(u, c):
    q = _need_arg(c)
    if not q:
        return await u.message.reply_text("اكتب: ميكس + اسم. مثال: ميكس عمرو دياب")
    if not await _cooldown(u, 60):
        return
    try:
        res = await asyncio.get_running_loop().run_in_executor(None, _search, q, 6)
    except Exception:
        return await u.message.reply_text("❌ معرفتش أبحث دلوقتي.")
    res = [r for r in res if 0 < r[2] < 600][:3]
    if not res:
        return await u.message.reply_text("مفيش نتايج مناسبة.")
    await u.message.reply_text("🎶 ميكس %s: %d أغاني جاية..." % (q, len(res)))
    for t, l, d in res:
        await fetch_send(u, c, "audio", l)

async def songs_cmd(u, c):
    names = [r[0] for r in db.execute("SELECT name FROM songs ORDER BY id").fetchall()]
    if not names:
        return await u.message.reply_text("🎵 قايمة الأغاني فاضية.\\nالمالك يضيف بـ /addsong اسم الأغنية.\\nتقدر تشغل أي أغنية: شغل + الاسم، أو تشغيل عشوائي.".replace("\\n", "\n"))
    await u.message.reply_text(("🎵 قايمة الأغاني:\n\n" + "\n".join("%d. %s" % (i, n) for i, n in enumerate(names, 1)) + "\n\nللتشغيل: شغل + الاسم")[:4000])

async def addsong_cmd(u, c):
    if not is_owner(u):
        return
    n = _need_arg(c)
    if not n:
        return await u.message.reply_text("استخدم /addsong اسم الأغنية - الفنان")
    db.execute("INSERT OR IGNORE INTO songs(name) VALUES(?)", (n,))
    db.commit()
    await u.message.reply_text("✅ اتضافت للقايمة.")

async def delsong_cmd(u, c):
    if not is_owner(u):
        return
    db.execute("DELETE FROM songs WHERE name=?", (_need_arg(c),))
    db.commit()
    await u.message.reply_text("✅ اتمسحت لو كانت موجودة.")

_surahs = {"t": 0, "list": []}

def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def _surah_list():
    if _surahs["list"]:
        return _surahs["list"]
    d = _get_json("https://api.alquran.cloud/v1/surah")["data"]
    _surahs["list"] = [(x["number"], x["name"].replace("سُورَةُ ", "").strip()) for x in d]
    return _surahs["list"]

def _norm_ar(t):
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", t)
    return t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("سوره", "").replace("ٱ", "ا").strip()

async def quran_cmd(u, c):
    arg = _need_arg(c)
    loop = asyncio.get_running_loop()
    try:
        lst = await loop.run_in_executor(None, _surah_list)
    except Exception:
        return await u.message.reply_text("❌ معرفتش أجيب قايمة السور دلوقتي.")
    if not arg:
        if not await _cooldown(u, 5):
            return
        return await random_ayah(u, c)
    num = None
    if arg.isdigit():
        num = int(arg)
    else:
        na = _norm_ar(arg)
        for n, nm in lst:
            if _norm_ar(nm) == na or (na and na in _norm_ar(nm)):
                num = n
                break
    if not num or not 1 <= num <= 114:
        return await u.message.reply_text("مش لاقي السورة دي. اكتب قران لعرض القايمة.")
    if not await _cooldown(u):
        return
    st = await u.message.reply_text("⏳ جاري تحميل السورة...")
    url = "https://cdn.islamic.network/quran/audio-surah/128/ar.alafasy/%d.mp3" % num
    d = tempfile.mkdtemp(prefix="bot_")
    try:
        def get():
            p = os.path.join(d, "s.mp3")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(p, "wb") as f:
                size = int(r.headers.get("Content-Length") or 0)
                if size > MAX_BYTES:
                    raise RuntimeError("big")
                shutil.copyfileobj(r, f)
            return p
        p = await loop.run_in_executor(None, get)
        name = dict(lst).get(num, str(num))
        with open(p, "rb") as f:
            await c.bot.send_audio(u.effective_chat.id, f, title="سورة " + name, performer="مشاري العفاسي", caption="📖 سورة " + name)
        await st.delete()
    except Exception as e:
        await st.edit_text("❌ السورة دي كبيرة أو حصل خطأ." if "big" in str(e) else "❌ معرفتش أحمّل السورة.")
    finally:
        shutil.rmtree(d, ignore_errors=True)

CITY_MAP = {"القاهره": "Cairo", "القاهرة": "Cairo", "الاسكندريه": "Alexandria", "الاسكندرية": "Alexandria", "الجيزه": "Giza",
            "الجيزة": "Giza", "المنصوره": "Mansoura", "المنصورة": "Mansoura", "طنطا": "Tanta", "اسيوط": "Asyut",
            "الاقصر": "Luxor", "اسوان": "Aswan", "بورسعيد": "Port Said", "السويس": "Suez", "الزقازيق": "Zagazig"}
PRAYERS = [("Fajr", "الفجر"), ("Dhuhr", "الظهر"), ("Asr", "العصر"), ("Maghrib", "المغرب"), ("Isha", "العشاء")]
_adhan_cache = {}

def _timings(city, country):
    key = (city, country)
    ent = _adhan_cache.get(key)
    today = datetime.date.today().isoformat()
    tzn = "Africa/Cairo"
    url = "https://api.aladhan.com/v1/timingsByCity?city=%s&country=%s&method=5" % (urllib.parse.quote(city), urllib.parse.quote(country))
    d = _get_json(url)["data"]
    tzn = d["meta"].get("timezone", tzn)
    return {k: d["timings"][k][:5] for k, _ in PRAYERS}, tzn

def _local_now(tzn):
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo(tzn))
    except Exception:
        return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))

async def adhan_on(u, c):
    chat = u.effective_chat.id
    if u.effective_chat.type != "private" and not await is_admin(u, c, u.effective_user.id):
        return await u.message.reply_text("❌ الأمر للمشرفين فقط.")
    arg = _need_arg(c)
    city = CITY_MAP.get(arg, arg) if arg else "Cairo"
    country = "Egypt"
    try:
        tm, tzn = await asyncio.get_running_loop().run_in_executor(None, _timings, city, country)
    except Exception:
        return await u.message.reply_text("❌ معرفتش أجيب مواعيد الصلاة للمدينة دي. جرب: تفعيل الاذان القاهرة")
    db.execute("INSERT OR REPLACE INTO adhan VALUES(?,?,?)", (chat, city, country))
    db.commit()
    await u.message.reply_text("🕌 تم تفعيل تنبيهات الصلاة (%s، %s).\nمواعيد النهاردة: %s\nللإلغاء: الغاء الاذان" % (
        city, country, " | ".join("%s %s" % (ar, tm[k]) for k, ar in PRAYERS)))

async def adhan_off(u, c):
    if u.effective_chat.type != "private" and not await is_admin(u, c, u.effective_user.id):
        return await u.message.reply_text("❌ الأمر للمشرفين فقط.")
    db.execute("DELETE FROM adhan WHERE chat=?", (u.effective_chat.id,))
    db.commit()
    await u.message.reply_text("🕌 تم إلغاء تنبيهات الصلاة.")

async def adhan_loop(app):
    while True:
        try:
            await asyncio.sleep(30)
            rows = db.execute("SELECT chat,city,country FROM adhan").fetchall()
            for chat, city, country in rows:
                key = (city, country)
                now0 = _local_now("Africa/Cairo").date().isoformat()
                ent = _adhan_cache.get(key)
                if not ent or ent[0] != now0:
                    try:
                        tm, tzn = await asyncio.get_running_loop().run_in_executor(None, _timings, city, country)
                        ent = _adhan_cache[key] = (now0, tm, tzn)
                    except Exception:
                        continue
                _, tm, tzn = ent
                now = _local_now(tzn)
                hm, day = now.strftime("%H:%M"), now.date().isoformat()
                for k, ar in PRAYERS:
                    if tm[k] == hm and not db.execute("SELECT 1 FROM adhan_sent WHERE chat=? AND day=? AND prayer=?", (chat, day, k)).fetchone():
                        db.execute("INSERT OR IGNORE INTO adhan_sent VALUES(?,?,?)", (chat, day, k))
                        db.commit()
                        try:
                            await app.bot.send_message(chat, "🕌 حان الآن موعد أذان %s حسب توقيت %s.\nحيّ على الصلاة 🤲" % (ar, city))
                        except Exception:
                            pass
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logging.warning("adhan loop: %s", e)

async def ping_cmd(u, c):
    t = time.time()
    m = await u.message.reply_text("🏓 بنج...")
    await m.edit_text("🏓 بونج! %d ms" % ((time.time() - t) * 1000))

async def source_cmd(u, c):
    await u.message.reply_text("👑 MAFIA BOT\n\nبوت تواصل ونقاط وألعاب وحماية وموسيقى وقرآن وأذان وذكاء اصطناعي.\nبايثون + python-telegram-bot\nالكود: " + REPO_URL + "\nصاحب البوت: عمك مفيا الهولندي", disable_web_page_preview=True)

ALIASES.update({"شغل": song_cmd, "تشغيل": song_cmd, "تنزيل": song_cmd, "فيد": video_cmd, "فيديو": video_cmd, "تحميل": video_cmd,
                "بحث": search_cmd, "ميكس": mix_cmd, "اغاني": songs_cmd, "قران": quran_cmd, "القران": quran_cmd, "قرآن": quran_cmd,
                "بنج": ping_cmd, "سورس": source_cmd, "سوس": source_cmd, "سوشيال": social_cmd})
_TW_EXTRA = ({"تشغيل عشوائي": random_cmd, "شغل عشوائي": random_cmd, "تفعيل الاذان": adhan_on, "تفعيل الأذان": adhan_on,
                  "الغاء الاذان": adhan_off, "الغاء الأذان": adhan_off})

async def _post_init(app):
    app.bot_data["adhan_task"] = asyncio.get_running_loop().create_task(adhan_loop(app))

# ---------------- محتوى: قرآن عشوائي، اذكار، شعر، اقتباسات، قصص، ختمة، صور ----------------
db.execute("CREATE TABLE IF NOT EXISTS content (id INTEGER PRIMARY KEY AUTOINCREMENT, cat TEXT, text TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS media (id INTEGER PRIMARY KEY AUTOINCREMENT, cat TEXT, file_id TEXT, kind TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS khatma (uid INTEGER PRIMARY KEY, pages INTEGER DEFAULT 0, done INTEGER DEFAULT 0)")
db.commit()

POEMS = [
    "على قدرِ أهلِ العزمِ تأتي العزائمُ\nوتأتي على قدرِ الكرامِ المكارمُ\n\n— المتنبي",
    "ما كلُّ ما يتمنّى المرءُ يُدركُهُ\nتجري الرياحُ بما لا تشتهي السفنُ\n\n— المتنبي",
    "إذا غامَرتَ في شرفٍ مَرومِ\nفلا تقنعْ بما دونَ النجومِ\n\n— المتنبي",
    "الخيلُ والليلُ والبيداءُ تعرفُني\nوالسيفُ والرمحُ والقرطاسُ والقلمُ\n\n— المتنبي",
    "وما نيلُ المطالبِ بالتمنّي\nولكنْ تؤخذُ الدنيا غِلابا\n\n— أحمد شوقي",
    "إذا الشعبُ يوماً أرادَ الحياةَ\nفلا بدَّ أن يستجيبَ القدرْ\nولا بدَّ لليلِ أن ينجلي\nولا بدَّ للقيدِ أن ينكسرْ\n\n— أبو القاسم الشابي",
    "دعِ الأيامَ تفعلُ ما تشاءُ\nوطِبْ نفساً إذا حكمَ القضاءُ\nولا تجزعْ لحادثةِ الليالي\nفما لحوادثِ الدنيا بقاءُ\n\n— الإمام الشافعي",
    "أيُّهذا الشاكي وما بكَ داءٌ\nكنْ جميلاً ترى الوجودَ جميلا\n\n— إيليا أبو ماضي",
    "قِفا نبكِ من ذكرى حبيبٍ ومنزلِ\nبسقطِ اللّوى بينَ الدَّخولِ فحَوْملِ\n\n— امرؤ القيس",
]
PROVERBS = [
    "من جدّ وجد، ومن زرع حصد.",
    "الصبر مفتاح الفرج.",
    "العلم في الصغر كالنقش على الحجر.",
    "الوقت كالسيف، إن لم تقطعه قطعك.",
    "الجار قبل الدار، والرفيق قبل الطريق.",
    "خير الكلام ما قلّ ودلّ.",
    "لا تؤجل عمل اليوم إلى الغد.",
    "الصديق وقت الضيق.",
    "من سار على الدرب وصل.",
    "اللسان الطيب يفتح القلوب المغلقة.",
    "القناعة كنز لا يفنى.",
    "إذا كان الكلام من فضة فالسكوت من ذهب.",
    "رُبَّ كلمةٍ طيبة غيّرت يوم إنسان.",
    "ما كل ما يلمع ذهباً.",
]
STORIES = [
    "🌱 الشجرة الصغيرة\n\nكانت شجرة صغيرة تشتكي أنها لا تكبر بسرعة مثل غيرها. قال لها البستاني: «الجذور تكبر قبل أن تراها العيون». مرت السنين وصارت أقوى شجرة في الحديقة، لأنها أخذت وقتها لتقوى من الداخل.\n\nالعبرة: النجاح البطيء الثابت يدوم أكثر.",
    "🐜 النملة والصيف\n\nفي أيام الصيف كانت نملة تجمع الحبوب بينما صديقها يلعب. جاء الشتاء وجاع الصديق، فتقاسمت النملة معه طعامها وقالت: «تعلّم من اليوم أن تجمع قبل أن تحتاج».\n\nالعبرة: الاستعداد المبكر أفضل من الندم.",
    "🔑 المفتاح الصدئ\n\nوجد طفل مفتاحاً صدئاً فرماه. رآه جده فنظّفه وجرّبه على صندوق قديم ففُتح. قال الجد: «ما يبدو عديم القيمة قد يفتح بابا كبيرا إن اعتنيت به».\n\nالعبرة: لا تحتقر الأشياء ولا الناس من الشكل.",
    "🐦 العصفور والعاصفة\n\nاحتمت العصافير تحت الشجر وقت العاصفة، أما العصفور الحكيم فطار فوق السحب. قال: «المشكلة لا تختفي إذا خبأت رأسك، لكن ترتفع عنها إذا غيّرت زاويتك».\n\nالعبرة: غيّر نظرتك للمشكلة وستبدو أصغر.",
    "💧 قطرة الماء\n\nقالت قطرة: «ماذا أفعل وأنا صغيرة؟» ثم تجمّعت مع آلاف القطرات فصارت نهراً يروي مدينة كاملة.\n\nالعبرة: الجهد الصغير مع التعاون يصنع أثراً كبيراً.",
]
MEDIA_CATS = ["افتارات بنات", "افتارات عيال", "افتارات تطقيم", "افتارات فنانين", "افتارات انمي", "افتارات كيوب",
              "هيدرات", "جداريات", "ميمز", "ايدت", "قيفات"]
TEXT_CATS = {"شعر": POEMS, "اقتباسات": PROVERBS, "قصص": STORIES}
_azkar = {"list": []}

def pick_text(cat):
    pool = list(TEXT_CATS[cat]) + [r[0] for r in db.execute("SELECT text FROM content WHERE cat=?", (cat,)).fetchall()]
    return random.choice(pool)

async def poem_cmd(u, c):
    await u.message.reply_text("📜 " + pick_text("شعر"))

async def quote_cmd(u, c):
    await u.message.reply_text("💬 " + pick_text("اقتباسات"))

async def story_cmd(u, c):
    await u.message.reply_text(pick_text("قصص"))

def _load_azkar():
    if not _azkar["list"]:
        d = _get_json("https://raw.githubusercontent.com/Seen-Arabic/Morning-And-Evening-Adhkar-DB/main/ar.json")
        _azkar["list"] = [x for x in d if x.get("content")]
    return _azkar["list"]

async def azkar_cmd(u, c):
    try:
        items = await asyncio.get_running_loop().run_in_executor(None, _load_azkar)
        z = random.choice(items)
        txt = "🤲 " + z["content"].strip()
        if z.get("count_description"):
            txt += "\n\n🔁 التكرار: " + z["count_description"]
        if z.get("fadl"):
            txt += "\n✨ " + z["fadl"][:300]
        await u.message.reply_text(txt[:4000])
    except Exception:
        await u.message.reply_text("🤲 سبحان الله وبحمده، سبحان الله العظيم.\n\n(معرفتش أجيب الأذكار دلوقتي، جرب بعد شوية)")

async def random_ayah(u, c):
    n = random.randint(1, 6236)
    d = tempfile.mkdtemp(prefix="bot_")
    try:
        def get():
            j = _get_json("https://api.alquran.cloud/v1/ayah/%d/ar.alafasy" % n)["data"]
            p = os.path.join(d, "a.mp3")
            req = urllib.request.Request("https://cdn.islamic.network/quran/audio/128/ar.alafasy/%d.mp3" % n, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r, open(p, "wb") as f:
                shutil.copyfileobj(r, f)
            return j, p
        j, p = await asyncio.get_running_loop().run_in_executor(None, get)
        cap = "﴿%s﴾\n\nسورة %s - آية %d" % (j["text"], j["surah"]["name"].replace("سُورَةُ ", ""), j["numberInSurah"])
        with open(p, "rb") as f:
            await c.bot.send_audio(u.effective_chat.id, f, title="آية", performer="مشاري العفاسي", caption=cap[:1000],
                                   reply_to_message_id=u.message.message_id)
    except Exception:
        await u.message.reply_text("❌ معرفتش أجيب آية دلوقتي.")
    finally:
        shutil.rmtree(d, ignore_errors=True)

async def surahs_cmd(u, c):
    c.args = []
    await _surah_menu(u, c)

async def _surah_menu(u, c):
    lst = await asyncio.get_running_loop().run_in_executor(None, _surah_list)
    await u.message.reply_text(("📖 القرآن الكريم (الشيخ مشاري العفاسي)\n\n" + "  ".join("%d-%s" % (n, nm) for n, nm in lst))[:4000])
    await u.message.reply_text("لسماع سورة: قران + رقمها أو اسمها. مثال: قران 36  أو  قران يس\nآية عشوائية: قران")

async def khatma_cmd(u, c):
    uid = u.effective_user.id
    row = db.execute("SELECT pages, done FROM khatma WHERE uid=?", (uid,)).fetchone()
    pages, done = row if row else (0, 0)
    arg = _need_arg(c)
    msg_done = ""
    if arg in ("صفر", "جديده", "جديدة", "ريست"):
        pages = 0
    elif arg.isdigit():
        pages += max(0, min(int(arg), 604))
        if pages >= 604:
            done += 1
            pages -= 604
            msg_done = "\n🎉 ما شاء الله، ختمت القرآن! تقبل الله منك. (ختماتك: %d)" % done
    db.execute("INSERT OR REPLACE INTO khatma VALUES(?,?,?)", (uid, pages, done))
    db.commit()
    bar = "▓" * int(pages / 604 * 20) + "░" * (20 - int(pages / 604 * 20))
    txt = "📿 ختمتك\n\n%s %d%%\nقرأت %d من 604 صفحة\nباقي %d صفحة\nالختمات المكتملة: %d\n\nلتسجيل ورد: ختمة + عدد الصفحات (مثال: ختمة 5)\nلبدء ختمة جديدة: ختمة صفر" % (bar, pages * 100 // 604, pages, 604 - pages, done)
    txt += msg_done
    await u.message.reply_text(txt)

async def send_media_cat(u, c, cat):
    rows = db.execute("SELECT file_id, kind FROM media WHERE cat=?", (cat,)).fetchall()
    if not rows:
        return await u.message.reply_text("القسم ده لسه فاضي. المالك يقدر يضيف: يرد على صورة بكلمة «اضف %s»." % cat)
    fid, kind = random.choice(rows)
    send = getattr(c.bot, "send_" + kind)
    try:
        await send(u.effective_chat.id, fid, reply_to_message_id=u.message.message_id)
    except Exception:
        await u.message.reply_text("❌ معرفتش أبعت الملف.")

async def add_media_cmd(u, c):
    if not is_owner(u):
        return
    cat = _need_arg(c)
    if cat not in MEDIA_CATS:
        return await u.message.reply_text("اكتب اسم القسم بعد اضف. الأقسام:\n" + "\n".join(MEDIA_CATS))
    r = u.message.reply_to_message
    if not r:
        return await u.message.reply_text("ردّ على صورة أو فيديو أو GIF بالأمر: اضف %s" % cat)
    if r.photo:
        fid, kind = r.photo[-1].file_id, "photo"
    elif r.animation:
        fid, kind = r.animation.file_id, "animation"
    elif r.video:
        fid, kind = r.video.file_id, "video"
    else:
        return await u.message.reply_text("ردّ على صورة أو فيديو أو GIF.")
    db.execute("INSERT INTO media(cat,file_id,kind) VALUES(?,?,?)", (cat, fid, kind))
    db.commit()
    n = db.execute("SELECT COUNT(*) FROM media WHERE cat=?", (cat,)).fetchone()[0]
    await u.message.reply_text("✅ اتضافت لقسم %s (العدد: %d)." % (cat, n))

async def add_content_cmd(u, c):
    if not is_owner(u):
        return
    v = u.message.text.partition(" ")[2]
    if "|" not in v:
        return await u.message.reply_text("استخدم:\n/addcontent شعر | النص\nالأقسام: شعر، اقتباسات، قصص")
    cat, text = [x.strip() for x in v.split("|", 1)]
    if cat not in TEXT_CATS or not text:
        return await u.message.reply_text("القسم لازم يكون: شعر أو اقتباسات أو قصص.")
    db.execute("INSERT INTO content(cat,text) VALUES(?,?)", (cat, text))
    db.commit()
    await u.message.reply_text("✅ اتضاف.")

def _kb(rows):
    return ReplyKeyboardMarkup([[KeyboardButton(x) for x in r] for r in rows], resize_keyboard=True)

MORE_KB = _kb([["الختمه", "قران"], ["اذكار", "اقتباسات"], ["شعر", "قصص"], ["قسم الافتارات", "قسم القيفات"],
               ["هيدرات", "جداريات"], ["ميمز", "ايدت"], ["اطربني", "افلام"], ["الرجوع"]])
AVATAR_KB = _kb([["افتارات عيال", "افتارات بنات"], ["افتارات فنانين", "افتارات تطقيم"], ["افتارات كيوب", "افتارات انمي"], ["الرجوع"]])

async def more_menu(u, c):
    if u.effective_chat.type == "private":
        await u.message.reply_text("🌟 المزايا", reply_markup=MORE_KB)
    else:
        await u.message.reply_text("🌟 المزايا: " + "، ".join(["الختمه", "قران", "اذكار", "اقتباسات", "شعر", "قصص", "هيدرات", "جداريات", "ميمز", "ايدت", "افتارات بنات", "قيفات"]))

async def avatar_menu(u, c):
    if u.effective_chat.type == "private":
        await u.message.reply_text("اختار الأفتار اللي عايزه 👇", reply_markup=AVATAR_KB)
    else:
        await u.message.reply_text("الأقسام: " + "، ".join(x for x in MEDIA_CATS if x.startswith("افتارات")))

async def back_menu(u, c):
    await u.message.reply_text("👑 القائمة الرئيسية", reply_markup=KEYBOARD)

async def movies_cmd(u, c):
    await u.message.reply_text("🎬 الأفلام مش متاحة في البوت (حقوق النشر). تقدر تلاقي الأفلام على خدمات المشاهدة الرسمية.")


ALIASES.update({"اذكار": azkar_cmd, "أذكار": azkar_cmd, "شعر": poem_cmd, "اقتباسات": quote_cmd, "اقتباس": quote_cmd,
                "قصص": story_cmd, "قصه": story_cmd, "قصة": story_cmd, "الختمه": khatma_cmd, "الختمة": khatma_cmd,
                "ختمة": khatma_cmd, "ختمه": khatma_cmd, "السور": surahs_cmd, "اضف": add_media_cmd})

BUTTONS = {"👑 لوحة مافيا": btn_home, "📋 قائمة الأوامر": help_cmd, "🛡️ الحماية والأمان": btn_security,
           "🎮 الألعاب": btn_games, "🏆 نقاطي": points, "👤 حسابي": btn_account,
           "📞 تواصل مع الإدارة": btn_contact, "📞 الدعم": btn_contact, "🎵 الموسيقى": btn_music,
           "📋 الأوامر": help_cmd, "👑 لوحة المالك": btn_panel, "ℹ️ معلومات البوت": btn_about,
           "🌟 مزايا اخرى": more_menu, "مزايا اخرى": more_menu, "مميزات اخرى": more_menu, "مزيد من المزايا": more_menu,
           "قسم الافتارات": avatar_menu, "الرجوع": back_menu, "افلام": movies_cmd, "اطربني": random_cmd,
           "قسم القيفات": lambda u, c: send_media_cat(u, c, "قيفات")}
TWO_WORDS = {"فك كتم": unmute_cmd, "فك حظر": unban_cmd, "الغاء كتم": unmute_cmd, "الغاء حظر": unban_cmd}
TWO_WORDS.update(_TW_EXTRA)

async def on_text(u: Update, c: ContextTypes.DEFAULT_TYPE):
    us = u.effective_user
    if not us or us.is_bot or not u.message or not u.message.text:
        return
    chat, txt = u.effective_chat.id, u.message.text.strip()
    private = u.effective_chat.type == "private"
    if not private:
        db.execute("INSERT OR REPLACE INTO chats VALUES(?,?)", (chat, u.effective_chat.title or ""))
        db.commit()
    if private and is_owner(u) and await owner_reply(u, c):
        return
    if txt in BUTTONS:
        return await BUTTONS[txt](u, c)
    if txt in MEDIA_CATS:
        return await send_media_cat(u, c, txt)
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
    consumed = False
    q = c.chat_data.get("quiz")
    if q and num is not None:
        consumed = True
        if time.time() - q["t"] > 30:
            c.chat_data.pop("quiz")
        elif num == q["ans"]:
            c.chat_data.pop("quiz")
            add_points(chat, us.id, who(u), 10)
            await u.message.reply_text("✅ صح يا %s! +10 نقاط." % who(u))
    g = c.chat_data.get("guess")
    if g and num is not None:
        consumed = True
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
    if not private and not consumed:
        await group_replies(u, txt)
    if private and not is_owner(u) and not consumed:
        await relay_to_owner(u, c)
        low = txt.lower()
        row = db.execute("SELECT answer FROM replies WHERE keyword=?", (low,)).fetchone()
        if get_set("autoreply") != "on":
            return
        if row:
            ans = row[0]
        else:
            ans = next((random.choice(v) for k, v in AUTO_REPLIES.items() if k in low), None)
        await u.message.reply_text(ans or random.choice(DEFAULT_REPLIES), reply_markup=KEYBOARD)

def main():
    app = ApplicationBuilder().token(TOKEN).post_init(_post_init).build()
    for name, fn in [("start", start), ("help", help_cmd), ("id", id_cmd), ("points", points), ("top", top),
                     ("daily", daily), ("flip", flip), ("dice", dice), ("guess", guess), ("quiz", quiz), ("give", give), ("ai", ai),
                     ("warn", warn_cmd), ("mute", mute_cmd), ("unmute", unmute_cmd), ("kick", kick_cmd),
                     ("ban", ban_cmd), ("unban", unban_cmd), ("protect", protect_cmd),
                     ("myid", myid), ("panel", panel), ("stats", stats), ("users", users_cmd), ("addreply", addreply),
                     ("delreply", delreply), ("replies", replies_cmd), ("broadcast", broadcast),
                     ("autoreply", autoreply_cmd), ("rules", rules_cmd), ("play", play_cmd), ("queue", queue_cmd),
                     ("next", next_cmd), ("stopmusic", stopmusic_cmd), ("profile", points), ("antilink", protect_cmd),
                     ("addsong", addsong_cmd), ("addcontent", add_content_cmd), ("delsong", delsong_cmd), ("ping", ping_cmd), ("source", source_cmd)]:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.StatusUpdate.ALL, guard), group=-1)
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND & ~filters.TEXT & ~filters.StatusUpdate.ALL, private_media))
    app.run_polling()

if __name__ == "__main__":
    main()
