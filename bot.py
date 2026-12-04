# -*- coding: utf-8 -*-
# بوت تليجرام: أغاني + تحميل + قرآن + زخرفة + ألعاب + بنك + إدارة وحماية جروبات
# التشغيل في Termux:
#   pip install python-telegram-bot yt-dlp
#   export BOT_TOKEN="التوكن"
#   python bot.py
import os, json, time, random, asyncio, html, logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (Application, MessageHandler, CallbackQueryHandler, ChatMemberHandler,
                          ContextTypes, filters)

logging.basicConfig(level=logging.WARNING)

BANK_FILE = "bank.json"
MEMBERS_FILE = "members.json"

# ------------------------------------------------------------------ تخزين
def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save(path, data):
    """بيحفظ لو التخزين شغال، ولو الاستضافة مانعة الكتابة البوت يكمل من غير حفظ."""
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as e:
        try:
            STORAGE["ok"] = False
        except NameError:
            pass
        logging.warning("save failed: %s", e)

BANK = load(BANK_FILE)
MEMBERS = load(MEMBERS_FILE)  # {chat_id: {user_id: name}}

def acc(user):
    a = BANK.setdefault(str(user.id), {"name": user.first_name, "bal": 1000, "last": 0})
    a["name"] = user.first_name
    return a

def mention(uid, name):
    return '<a href="tg://user?id=%s">%s</a>' % (uid, html.escape(name or "عضو"))

# ------------------------------------------------------------------ محتوى
QUIZ = [
    ("عاصمة مصر؟", ["القاهرة", "الإسكندرية", "الجيزة", "أسوان"], 0),
    ("أكبر كوكب في المجموعة الشمسية؟", ["الأرض", "المشتري", "زحل", "المريخ"], 1),
    ("كم عدد أيام الأسبوع؟", ["5", "6", "7", "8"], 2),
    ("أطول نهر في العالم (المشهور)؟", ["النيل", "الأمازون", "المسيسيبي", "الدانوب"], 0),
    ("كم لاعب في فريق كرة القدم داخل الملعب؟", ["9", "10", "11", "12"], 2),
    ("ما هو أسرع حيوان بري؟", ["الأسد", "الفهد", "الحصان", "النمر"], 1),
    ("كم ناتج 12 × 12؟", ["124", "144", "154", "164"], 1),
    ("أكبر محيط في العالم؟", ["الأطلسي", "الهندي", "الهادي", "المتجمد"], 2),
    ("ما هي عاصمة السعودية؟", ["جدة", "الرياض", "مكة", "الدمام"], 1),
    ("كم عدد حروف اللغة العربية؟", ["26", "28", "30", "32"], 1),
    ("من اخترع المصباح الكهربائي (المشهور)؟", ["إديسون", "تسلا", "نيوتن", "أينشتاين"], 0),
    ("ما هو العنصر الذي رمزه O؟", ["ذهب", "أكسجين", "حديد", "فضة"], 1),
    ("كم عدد قارات العالم؟", ["5", "6", "7", "8"], 2),
    ("أكبر دولة في العالم مساحة؟", ["الصين", "كندا", "روسيا", "أمريكا"], 2),
    ("ما هي عاصمة فرنسا؟", ["لندن", "باريس", "روما", "مدريد"], 1),
    ("كم عدد أضلاع المثلث؟", ["2", "3", "4", "5"], 1),
    ("أي كوكب يسمى الكوكب الأحمر؟", ["الزهرة", "المريخ", "عطارد", "نبتون"], 1),
    ("ما هو أكبر حيوان في العالم؟", ["الفيل", "الحوت الأزرق", "الزرافة", "القرش"], 1),
    ("في أي سنة بدأت كأس العالم لأول مرة؟", ["1930", "1950", "1900", "1970"], 0),
    ("كم عدد ألوان قوس قزح؟", ["5", "6", "7", "8"], 2),
    ("ما هي أصغر دولة في العالم؟", ["موناكو", "الفاتيكان", "مالطا", "سان مارينو"], 1),
    ("ما هو الغاز الذي نتنفسه ونحتاجه للحياة؟", ["النيتروجين", "الأكسجين", "الهيدروجين", "الهيليوم"], 1),
    ("كم دقيقة في الساعة؟", ["50", "60", "70", "100"], 1),
    ("من هو مؤلف رواية «أولاد حارتنا»؟", ["طه حسين", "نجيب محفوظ", "توفيق الحكيم", "يوسف إدريس"], 1),
    ("ما هي لغة البرمجة التي رمزها أفعى؟", ["جافا", "بايثون", "سي", "روبي"], 1),
]

KAT = [
    "لو معاك مليون جنيه دلوقتي هتعمل بيهم إيه أول حاجة؟",
    "إيه أكتر موقف محرج حصلك قدام الناس؟",
    "إيه أحسن أكلة بتحبها ومستعد تاكلها كل يوم؟",
    "مين أكتر شخص بتتصل بيه لما بتبقى زهقان؟",
    "لو ينفع تسافر أي بلد بكرة، هتروح فين؟",
    "إيه أغرب حاجة بتخاف منها؟",
    "إيه آخر أغنية سمعتها؟",
    "لو هتختار موهبة تتولد بيها، هتختار إيه؟",
    "إيه أحسن نصيحة سمعتها في حياتك؟",
    "تفضل الصبح ولا الليل؟ ليه؟",
    "إيه الحاجة اللي بتأجلها دايما؟",
    "إيه أكتر كلمة بتقولها كتير؟",
    "لو اتحولت لحيوان ليوم واحد، هتبقى إيه؟",
    "إيه أسوأ هدية جاتلك؟",
    "إيه الفيلم اللي بتحب تعيد مشاهدته؟",
    "لو ينفع ترجع بالزمن، هتروح لأنهي سنة؟",
    "إيه أكتر حاجة بتضايقك في الناس؟",
    "مين أقرب صاحب ليك؟ ولو عايز تقول ليه؟",
    "إيه حلمك اللي نفسك يتحقق؟",
    "لو بقيت مدير بكرة، أول قرار هتاخده إيه؟",
]

SARAHA = [
    "هل بتحب حد دلوقتي؟ 👀",
    "إيه أكبر كذبة قلتها؟",
    "مين آخر واحد زعلت منه ولسه؟",
    "إيه أكتر حاجة ندمت عليها؟",
    "هل في حد في الجروب بتحبه أكتر من غيره؟",
    "إيه أكتر سر مخبيه ومحدش يعرفه؟",
    "هل غشيت في امتحان قبل كده؟",
    "إيه أكتر عيب فيك؟",
    "هل عيطت قدام حد؟ إمتى؟",
    "مين أكتر حد في الجروب بيضحكك؟",
]

KHAYAROK = [
    "لو خيروك: تعيش بدون موبايل شهر ولا بدون أكل مفضل شهر؟",
    "لو خيروك: تبقى غني ومشهور بس وحيد ولا عادي ومعاك ناس تحبك؟",
    "لو خيروك: تسافر للماضي ولا للمستقبل؟",
    "لو خيروك: تعرف أفكار الناس ولا تطير؟",
    "لو خيروك: تنام 3 ساعات بس وتبقى نشيط ولا تنام 12 ساعة؟",
    "لو خيروك: تاكل حلو طول عمرك ولا مالح طول عمرك؟",
    "لو خيروك: تفضل في الشتا طول السنة ولا الصيف طول السنة؟",
    "لو خيروك: تحفظ كل حاجة تقراها ولا تتكلم كل لغات العالم؟",
]

NOKAT = [
    "واحد غبي سأل صاحبه: ليه الساعة بتتحرك؟ قاله: عشان لو وقفت هتبقى جدار 😂",
    "مدرس سأل تلميذ: إيه عاصمة مصر؟ قاله: القاهرة. قاله: برافو. قاله: عشان كنت مستني السؤال ده من الصبح 😄",
    "واحد راح للدكتور قاله: أنا بنسى كل حاجة. قاله: من إمتى؟ قاله: هي إيه؟ 😅",
    "واحد بيقول لصاحبه: أنا بحب أنام قوي. قاله: وإيه اللي بيصحيك؟ قاله: الجوع 😴🍔",
    "اتنين بيتخانقوا، واحد قال للتاني: أنا هعلمك الأدب. قاله: إنت لسه بتتعلم؟ 😂",
]

HANG_WORDS = ["مدرسة", "كمبيوتر", "موبايل", "جامعة", "طيارة", "شوكولاتة", "مصر", "برمجة",
              "تليجرام", "سيارة", "كرة", "مكتبة", "حديقة", "ساعة", "قهوة", "بطيخ", "اسكندرية",
              "اهرامات", "فلسطين", "رمضان"]

FACES = ["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]

# ------------------------------------------------------------------ أساسيات
HELP_TEXT = (
    "📖 أوامر البوت:\n\n"
    "🎵 تشغيل اسم الأغنية\n"
    "🎮 العاب - قايمة كل الألعاب\n"
    "💰 البنك: رصيد - راتب - تحويل (بالرد) - ترتيب - رهان 100 - سلوت 100\n"
    "👥 تاك - منشن للكل (في الجروب)\n"
    "❓ سؤال - سؤال معلومات | كت - سؤال للدردشة\n"
    "🤫 صراحة | 🤔 خيروك | 😂 نكتة\n"
    "📥 تحميل | 📖 قرآن | ✨ زخرفة | قائمة (أزرار)\n"
    "👑 للإدارة والحماية: اكتب أوامر الإدارة\n"
    "⭐ نقاطي | الرتب | ترتيب النقاط | سرعة (لعبة)\n"
    "/help - المساعدة"
)

GAMES_TEXT = (
    "🎮 الألعاب:\n\n"
    "1) خمن الرقم: خمن\n"
    "2) XO ضد البوت: xo\n"
    "3) حجر ورقة مقص: حجر\n"
    "4) المشنقة: مشنقة\n"
    "5) حساب سريع: حساب\n"
    "6) نرد: نرد\n"
    "7) عملة (صورة ولا كتابة): عملة\n"
    "8) أسئلة معلومات: سؤال\n"
    "9) كت (أسئلة دردشة): كت\n"
    "10) صراحة: صراحة\n"
    "11) لو خيروك: خيروك\n"
    "12) نكتة: نكتة\n"
    "13) لعبة البنك: اكتب البنك\n"
    "14) رهان وسلوت: رهان 100 / سلوت 100\n"
    "15) اختار: اختار شاي قهوة عصير"
)

async def reply(update, text, **kw):
    return await update.message.reply_text(text, **kw)

async def c_start(update, ctx):
    await reply(update, "أهلا! 🎵🎮 أنا بوت أغاني وألعاب وإدارة جروبات.\nاختار من الزراير 👇", reply_markup=main_menu())

async def c_help(update, ctx):
    await reply(update, HELP_TEXT)

async def c_games(update, ctx):
    await reply(update, GAMES_TEXT)

# ------------------------------------------------------------------ أغاني
def ydl_opts():
    """إعدادات yt-dlp. لو يوتيوب رفض السيرفر، التعديل بيتم هنا."""
    return {
        "format": "bestaudio[ext=m4a]/bestaudio",
        "outtmpl": "song_%(id)s.%(ext)s",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "retries": 5,
    }

async def download_audio(update, ctx, q):
    q = (q or "").strip()
    if not q:
        await reply(update, "اكتب: تشغيل اسم الأغنية")
        return
    wait = await reply(update, "بدور على الأغنية... 🔎")

    def dl():
        import ytfallback
        return ytfallback.fetch_audio(q, ".")

    path = None
    try:
        path, title, dur = await asyncio.to_thread(dl)
        if os.path.getsize(path) > 49 * 1024 * 1024:
            raise ValueError("الملف كبير على تليجرام")
        with open(path, "rb") as f:
            await update.message.reply_audio(f, title=title, duration=dur)
    except Exception as e:
        await reply(update, "حصل خطأ: " + str(e)[:200])
    finally:
        if path and os.path.exists(path):
            os.remove(path)
        try:
            await wait.delete()
        except Exception:
            pass

async def c_play(update, ctx):
    parts = update.message.text.split(None, 1)
    await download_audio(update, ctx, parts[1] if len(parts) > 1 else "")

# ------------------------------------------------------------------ خمن الرقم + حساب
async def c_guess(update, ctx):
    ctx.user_data["num"] = {"type": "guess", "n": random.randint(1, 100), "tries": 0}
    await reply(update, "فكرت في رقم من 1 لـ 100، خمنه! ابعت رقم 🔢")

async def c_math(update, ctx):
    a, b = random.randint(5, 30), random.randint(2, 12)
    op = random.choice(["+", "-", "×"])
    ans = a + b if op == "+" else a - b if op == "-" else a * b
    ctx.user_data["num"] = {"type": "math", "n": ans, "t": time.time()}
    await reply(update, "⚡ حساب سريع: %d %s %d = ؟" % (a, op, b))

async def handle_number(update, ctx, g):
    st = ctx.user_data.get("num")
    if not st:
        return False
    if st["type"] == "guess":
        st["tries"] += 1
        if g == st["n"]:
            ctx.user_data.pop("num")
            a = acc(update.effective_user)
            a["bal"] += 50
            save(BANK_FILE, BANK)
            await reply(update, "كسبت! 🎉 في %d محاولة. خدت 50 💰 (خمن للعب تاني)" % st["tries"])
        elif g < st["n"]:
            await reply(update, "أكبر ⬆️")
        else:
            await reply(update, "أصغر ⬇️")
    else:
        if g == st["n"]:
            ctx.user_data.pop("num")
            a = acc(update.effective_user)
            a["bal"] += 30
            save(BANK_FILE, BANK)
            await reply(update, "صح! ✅ في %.1f ثانية. خدت 30 💰" % (time.time() - st["t"]))
        else:
            await reply(update, "غلط ❌ جرب تاني")
    return True

# ------------------------------------------------------------------ XO
def xo_board(b, over=False):
    rows = []
    for r in range(3):
        rows.append([InlineKeyboardButton(b[r * 3 + c] if b[r * 3 + c] != " " else "▫️",
                                          callback_data="xo:%d" % (r * 3 + c)) for c in range(3)])
    return InlineKeyboardMarkup(rows)

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def xo_winner(b):
    for a, c, d in LINES:
        if b[a] != " " and b[a] == b[c] == b[d]:
            return b[a]
    return None

def xo_bot_move(b):
    for who in ("⭕", "❌"):
        for i in range(9):
            if b[i] == " ":
                b[i] = who
                w = xo_winner(b)
                b[i] = " "
                if w:
                    return i
    if b[4] == " ":
        return 4
    return random.choice([i for i in range(9) if b[i] == " "])

async def c_xo(update, ctx):
    b = [" "] * 9
    m = await reply(update, "XO: انت ❌ وأنا ⭕. دورك!", reply_markup=xo_board(b))
    ctx.bot_data.setdefault("xo", {})[(m.chat_id, m.message_id)] = {"b": b, "uid": update.effective_user.id}

async def cb_xo(update, ctx):
    q = update.callback_query
    key = (q.message.chat_id, q.message.message_id)
    g = ctx.bot_data.get("xo", {}).get(key)
    if not g:
        await q.answer("اللعبة خلصت، اكتب xo")
        return
    if q.from_user.id != g["uid"]:
        await q.answer("دي لعبة حد تاني، اكتب xo وابدأ لعبتك")
        return
    b = g["b"]
    i = int(q.data.split(":")[1])
    if b[i] != " ":
        await q.answer("المكان ده اتاخد")
        return
    b[i] = "❌"
    text, done = "دورك!", False
    w = xo_winner(b)
    if w:
        text, done = "كسبت! 🎉 (+40 💰)", True
        a = acc(q.from_user); a["bal"] += 40; save(BANK_FILE, BANK)
    elif " " not in b:
        text, done = "تعادل 🤝", True
    else:
        b[xo_bot_move(b)] = "⭕"
        if xo_winner(b):
            text, done = "كسبتك! 😎", True
        elif " " not in b:
            text, done = "تعادل 🤝", True
    if done:
        ctx.bot_data["xo"].pop(key, None)
    await q.answer()
    await q.edit_message_text("XO: " + text, reply_markup=xo_board(b))

# ------------------------------------------------------------------ حجر ورقة مقص
RPS = {"r": "🪨 حجر", "p": "📄 ورقة", "s": "✂️ مقص"}
RPS_WIN = {("r", "s"), ("p", "r"), ("s", "p")}

async def c_rps(update, ctx):
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(v, callback_data="rps:" + k) for k, v in RPS.items()]])
    await reply(update, "اختار:", reply_markup=kb)

async def cb_rps(update, ctx):
    q = update.callback_query
    me = q.data.split(":")[1]
    bot = random.choice(list(RPS))
    if me == bot:
        res = "تعادل 🤝"
    elif (me, bot) in RPS_WIN:
        res = "كسبت! 🎉 (+20 💰)"
        a = acc(q.from_user); a["bal"] += 20; save(BANK_FILE, BANK)
    else:
        res = "خسرت 😅"
    await q.answer()
    await q.edit_message_text("انت: %s\nأنا: %s\n\n%s\n(اكتب حجر للعب تاني)" % (RPS[me], RPS[bot], res))

# ------------------------------------------------------------------ مشنقة
def hang_text(h):
    shown = " ".join(c if c in h["g"] else "_" for c in h["w"])
    return "🪢 المشنقة\n%s\n\nمحاولات باقية: %d ❤️\nحروف جربتها: %s\nابعت حرف واحد." % (
        shown, h["lives"], " ".join(sorted(h["g"])) or "-")

def norm_letter(c):
    return {"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"}.get(c, c)

async def c_hang(update, ctx):
    w = "".join(norm_letter(c) for c in random.choice(HANG_WORDS))
    ctx.user_data["hang"] = {"w": w, "g": set(), "lives": 6}
    await reply(update, hang_text(ctx.user_data["hang"]))

async def handle_letter(update, ctx, ch):
    h = ctx.user_data.get("hang")
    if not h:
        return False
    ch = norm_letter(ch)
    if ch in h["g"]:
        await reply(update, "جربت الحرف ده قبل كده")
        return True
    h["g"].add(ch)
    if ch not in h["w"]:
        h["lives"] -= 1
    if all(c in h["g"] for c in h["w"]):
        ctx.user_data.pop("hang")
        a = acc(update.effective_user); a["bal"] += 40; save(BANK_FILE, BANK)
        await reply(update, "كسبت! 🎉 الكلمة: %s (+40 💰)" % h["w"])
    elif h["lives"] <= 0:
        ctx.user_data.pop("hang")
        await reply(update, "خسرت 😢 الكلمة كانت: %s" % h["w"])
    else:
        await reply(update, hang_text(h))
    return True

# ------------------------------------------------------------------ سؤال (اختيار من متعدد)
async def c_quiz(update, ctx):
    i = random.randrange(len(QUIZ))
    q, opts, _ = QUIZ[i]
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(o, callback_data="qz:%d:%d" % (i, k))]
                               for k, o in enumerate(opts)])
    await reply(update, "❓ " + q, reply_markup=kb)

async def cb_quiz(update, ctx):
    q = update.callback_query
    _, i, k = q.data.split(":")
    i, k = int(i), int(k)
    text, opts, right = QUIZ[i]
    if k == right:
        a = acc(q.from_user); a["bal"] += 25; save(BANK_FILE, BANK)
        res = "✅ صح يا %s! (+25 💰)" % q.from_user.first_name
    else:
        res = "❌ غلط يا %s. الإجابة: %s" % (q.from_user.first_name, opts[right])
    await q.answer()
    await q.edit_message_text("❓ %s\n\n%s" % (text, res))

# ------------------------------------------------------------------ كت وغيره
async def c_kat(update, ctx):
    await reply(update, "💬 " + random.choice(KAT))

async def c_saraha(update, ctx):
    await reply(update, "🤫 " + random.choice(SARAHA))

async def c_khayarok(update, ctx):
    await reply(update, "🤔 " + random.choice(KHAYAROK))

async def c_joke(update, ctx):
    await reply(update, random.choice(NOKAT))

async def c_dice(update, ctx):
    a, b = random.randint(1, 6), random.randint(1, 6)
    await reply(update, "🎲 %s %s = %d" % (FACES[a - 1], FACES[b - 1], a + b))

async def c_coin(update, ctx):
    await reply(update, "🪙 " + random.choice(["صورة", "كتابة"]))

async def c_choose(update, ctx):
    opts = update.message.text.split()[1:]
    if len(opts) < 2:
        await reply(update, "اكتب: اختار شاي قهوة عصير")
        return
    await reply(update, "اخترتلك: " + random.choice(opts) + " ✅")

# ------------------------------------------------------------------ البنك
def parse_amount(update):
    p = update.message.text.split()
    if len(p) < 2 or not p[1].isdigit():
        return None
    return int(p[1])

async def c_balance(update, ctx):
    a = acc(update.effective_user)
    save(BANK_FILE, BANK)
    await reply(update, "رصيدك: %d 💰" % a["bal"])

async def c_salary(update, ctx):
    a = acc(update.effective_user)
    wait = 3600 - (time.time() - a["last"])
    if wait > 0:
        await reply(update, "استنى %d دقيقة لراتبك الجاي ⏳" % (wait // 60 + 1))
        return
    a["bal"] += 500
    a["last"] = time.time()
    save(BANK_FILE, BANK)
    await reply(update, "استلمت راتب 500 💵 رصيدك: %d" % a["bal"])

async def c_top(update, ctx):
    top = sorted(BANK.values(), key=lambda x: -x["bal"])[:10]
    if not top:
        await reply(update, "مفيش لاعبين لسه")
        return
    medals = ["🥇", "🥈", "🥉"]
    lines = ["%s %s - %d" % (medals[i] if i < 3 else "%d)" % (i + 1), x["name"], x["bal"])
             for i, x in enumerate(top)]
    await reply(update, "🏆 الأغنى:\n" + "\n".join(lines))

async def c_transfer(update, ctx):
    u = update.effective_user
    a = acc(u)
    r = update.message.reply_to_message
    amt = parse_amount(update)
    if not r or amt is None:
        await reply(update, "اعمل رد على رسالة الشخص واكتب: تحويل 100")
        return
    t = r.from_user
    if t.is_bot or t.id == u.id or amt <= 0 or amt > a["bal"]:
        await reply(update, "مبلغ أو شخص غير صالح")
        return
    b = acc(t)
    a["bal"] -= amt
    b["bal"] += amt
    save(BANK_FILE, BANK)
    await reply(update, "اتحول %d 💸 من %s إلى %s\nرصيدك: %d" % (amt, u.first_name, t.first_name, a["bal"]))

async def c_bet(update, ctx):
    a = acc(update.effective_user)
    amt = parse_amount(update)
    if amt is None or amt <= 0 or amt > a["bal"]:
        await reply(update, "اكتب: رهان 100 (ولازم يكون معاك الفلوس)")
        return
    if random.random() < 0.5:
        a["bal"] += amt
        msg = "كسبت %d 🎉 رصيدك: %d" % (amt, a["bal"])
    else:
        a["bal"] -= amt
        msg = "خسرت %d 😢 رصيدك: %d" % (amt, a["bal"])
    save(BANK_FILE, BANK)
    await reply(update, msg)

async def c_slot(update, ctx):
    a = acc(update.effective_user)
    amt = parse_amount(update)
    if amt is None or amt <= 0 or amt > a["bal"]:
        await reply(update, "اكتب: سلوت 100 (ولازم يكون معاك الفلوس)")
        return
    sym = ["🍒", "🍋", "🍉", "⭐", "7️⃣"]
    r = [random.choice(sym) for _ in range(3)]
    if r[0] == r[1] == r[2]:
        a["bal"] += amt * 5
        msg = "جاكبوت! 🎰 كسبت %d" % (amt * 5)
    elif len(set(r)) == 2:
        a["bal"] += amt
        msg = "اتنين زي بعض، كسبت %d" % amt
    else:
        a["bal"] -= amt
        msg = "خسرت %d 😢" % amt
    save(BANK_FILE, BANK)
    await reply(update, "%s\n%s\nرصيدك: %d" % (" | ".join(r), msg, a["bal"]))

BANK_HELP = (
    "💰 البنك:\n\n"
    "رصيد - رصيدك\n"
    "راتب - راتب 500 كل ساعة\n"
    "ترتيب - أغنى 10\n"
    "تحويل 100 - بالرد على رسالة الشخص\n"
    "رهان 100 - رهان بنسبة 50%\n"
    "سلوت 100 - ماكينة الحظ 🎰"
)

async def c_bank(update, ctx):
    a = acc(update.effective_user)
    save(BANK_FILE, BANK)
    await reply(update, BANK_HELP + "\n\nرصيدك دلوقتي: %d 💰" % a["bal"])

# ------------------------------------------------------------------ تاك للكل
TAG_LAST = {}

async def c_tag(update, ctx):
    chat = update.effective_chat
    if chat.type not in ("group", "supergroup"):
        await reply(update, "الأمر ده للجروبات بس 👥")
        return
    cid = str(chat.id)
    if time.time() - TAG_LAST.get(cid, 0) < 60:
        await reply(update, "استنى دقيقة بين كل تاك والتاني ⏳")
        return
    TAG_LAST[cid] = time.time()
    users = {}
    users.update(MEMBERS.get(cid, {}))
    for uid, v in STATS.get(cid, {}).items():   # كل اللي كتبوا من وقت ما البوت اشتغل
        users.setdefault(uid, v.get("name") or "عضو")
    n_admins = 0
    try:
        for adm in await ctx.bot.get_chat_administrators(chat.id):
            if not adm.user.is_bot:
                users[str(adm.user.id)] = adm.user.first_name
                n_admins += 1
    except Exception:
        pass
    me = await ctx.bot.get_me()
    users.pop(str(me.id), None)
    parts = update.message.text.split(None, 1)
    note = parts[1].strip() if len(parts) > 1 else ""
    if nar(note) in ("للكل", "الكل", "كلكم", "للجميع", "الجميع"):
        note = ""
    note = html.escape(note) if note else "📢 تاك للكل"
    if not users:
        await reply(update, "لسه معرفش حد هنا. لازم الناس تكتب في الجروب وأنا أحفظهم.")
        return
    items = [mention(i, n) for i, n in list(users.items())[:300]]
    total_members = None
    try:
        total_members = await ctx.bot.get_chat_member_count(chat.id)
    except Exception:
        pass
    head = "✅ هعمل تاك لـ %d عضو" % len(items)
    if total_members:
        head += " من %d في الجروب (الباقي لسه ما كتبش ولا انضم والبوت شغال)" % total_members
    await update.message.reply_text(head)
    for k in range(0, len(items), 5):
        await update.message.reply_text(note + "\n" + " ".join(items[k:k + 5]),
                                        parse_mode=ParseMode.HTML)
        await asyncio.sleep(1.5)

async def track(update, ctx):
    chat = update.effective_chat
    if not chat or chat.type not in ("group", "supergroup"):
        return
    m = MEMBERS.setdefault(str(chat.id), {})
    users = []
    if update.effective_user and not update.effective_user.is_bot:
        users.append(update.effective_user)
    if update.message and update.message.new_chat_members:
        users += [u for u in update.message.new_chat_members if not u.is_bot]
    changed = False
    lm = update.message.left_chat_member if update.message else None
    if lm and m.pop(str(lm.id), None) is not None:
        changed = True
    for u in users:
        if m.get(str(u.id)) != u.first_name:
            m[str(u.id)] = u.first_name
            changed = True
    if changed:
        save(MEMBERS_FILE, MEMBERS)

# ================================================================== الإدارة والحماية (المرحلة 1)
import re, datetime, urllib.request
from collections import deque
from telegram import ChatPermissions
from telegram.error import TelegramError
from telegram.ext import ApplicationHandlerStop

GROUPS_FILE = "groups.json"
STATS_FILE = "stats.json"
GROUPS = load(GROUPS_FILE)   # {chat_id: {"set":{}, "warns":{}, "banned":{}, "plog":[], "alog":[]}}
STATS = load(STATS_FILE)     # {chat_id: {user_id: {"n": عدد الرسايل, "name": الاسم}}}

DEFAULT_SET = {
    "links": False, "photos": False, "video": False, "files": False,
    "repeat": False, "spam": False, "flood": False, "antibot": False,
    "autowarn": False, "autopunish": True,
    "punish": "mute",      # mute | ban | kick
    "warn_limit": 3,
}

FEATURES = [  # (key, اسم عربي, أسماء بديلة)
    ("links", "الروابط", ["الروابط", "الرابط", "اللينكات"]),
    ("photos", "الصور", ["الصور", "الصوره"]),
    ("video", "الفيديو", ["الفيديو", "الفيديوهات"]),
    ("files", "الملفات", ["الملفات", "الملف"]),
    ("repeat", "التكرار", ["التكرار"]),
    ("spam", "السبام", ["السبام"]),
    ("flood", "منع الإغراق", ["الاغراق", "منع الاغراق", "منع الاغراق بالرسايل", "منع الاغراق بالرسائل"]),
    ("antibot", "منع الحسابات المزعجة", ["الحسابات المزعجه", "منع الحسابات المزعجه"]),
    ("autowarn", "تحذير تلقائي", ["تحذير تلقائي", "التحذير التلقائي"]),
    ("autopunish", "عقوبة تلقائية", ["عقوبه تلقائيه", "العقوبه التلقائيه"]),
]
PUNISH_AR = {"mute": "كتم", "ban": "حظر", "kick": "طرد"}

def nar(s):
    """توحيد الحروف العربية للمقارنة (طول النص بيفضل زي ما هو)."""
    return (s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
             .replace("ى", "ي").replace("ة", "ه").lower())

_last_save = {"t": 0}
STORAGE = {"ok": True}

def gsave(force=True):
    if not force and time.time() - _last_save["t"] < 30:
        return
    _last_save["t"] = time.time()
    save(GROUPS_FILE, GROUPS)
    save(STATS_FILE, STATS)

def G(chat_id):
    g = GROUPS.setdefault(str(chat_id), {})
    s = g.setdefault("set", {})
    for k, v in DEFAULT_SET.items():
        s.setdefault(k, v)
    g.setdefault("warns", {})
    g.setdefault("banned", {})
    g.setdefault("plog", [])
    g.setdefault("alog", [])
    return g

def log(g, which, by, act, target="", note=""):
    g[which].append({"t": int(time.time()), "by": by, "act": act, "to": target, "note": note})
    del g[which][:-100]

def fmt_log(entries, n=15):
    if not entries:
        return "مفيش سجل لسه."
    out = []
    for e in entries[-n:][::-1]:
        tm = datetime.datetime.fromtimestamp(e["t"], datetime.timezone(datetime.timedelta(hours=2))).strftime("%m/%d %H:%M")
        line = "• %s | %s: %s" % (tm, html.escape(e["by"]), e["act"])
        if e.get("to"):
            line += " ← " + html.escape(e["to"])
        if e.get("note"):
            line += " (%s)" % html.escape(e["note"])
        out.append(line)
    return "\n".join(out)

# ---------------------------------------------------------- صلاحيات
_mcache = {}

async def get_member(ctx, chat_id, uid):
    k = (chat_id, uid)
    c = _mcache.get(k)
    if c and time.time() - c[0] < 60:
        return c[1]
    m = await ctx.bot.get_chat_member(chat_id, uid)
    _mcache[k] = (time.time(), m)
    return m

async def user_status(ctx, chat_id, uid):
    try:
        return (await get_member(ctx, chat_id, uid)).status
    except TelegramError:
        return "unknown"

async def is_admin_msg(update, ctx):
    """هل صاحب الرسالة مشرف (أو مشرف مخفي)؟"""
    msg = update.effective_message
    if msg.sender_chat and msg.sender_chat.id == update.effective_chat.id:
        return True
    st = await user_status(ctx, update.effective_chat.id, update.effective_user.id)
    return st in ("administrator", "creator")

async def has_right(update, ctx, right):
    msg = update.effective_message
    if msg.sender_chat and msg.sender_chat.id == update.effective_chat.id:
        return True
    try:
        m = await get_member(ctx, update.effective_chat.id, update.effective_user.id)
    except TelegramError:
        return False
    if m.status == "creator":
        return True
    return m.status == "administrator" and bool(getattr(m, right, False))

def dur_parse(txt):
    """'10د' '2س' '1ي' '30m' '2h' '1d' -> ثواني (أو None)."""
    m = re.match(r"^\s*(\d+)\s*([^\d\s]*)\s*(.*)$", txt or "", re.S)
    if not m:
        return None, txt or ""
    n, u, rest = int(m.group(1)), nar(m.group(2)), m.group(3)
    if u in ("د", "دقيقه", "دقايق", "دقائق", "m", "min"):
        return n * 60, rest
    if u in ("س", "ساعه", "ساعات", "h", "hr"):
        return n * 3600, rest
    if u in ("ي", "يوم", "ايام", "d"):
        return n * 86400, rest
    return None, txt

def dur_text(sec):
    if sec % 86400 == 0:
        return "%d يوم" % (sec // 86400)
    if sec % 3600 == 0:
        return "%d ساعة" % (sec // 3600)
    return "%d دقيقة" % max(1, sec // 60)

async def resolve_target(update, ctx, args):
    """بيرجع (user, باقي الكلام). الهدف: رد على رسالة، أو ID رقمي."""
    msg = update.effective_message
    r = msg.reply_to_message
    if r and r.from_user:
        return r.from_user, args
    p = args.split(None, 1)
    if p and p[0].lstrip("-").isdigit() and len(p[0]) >= 5:
        try:
            m = await ctx.bot.get_chat_member(update.effective_chat.id, int(p[0]))
            return m.user, (p[1] if len(p) > 1 else "")
        except TelegramError:
            return None, args
    return None, args

def uname(u):
    return u.first_name or str(u.id)

async def safe_target(update, ctx, u):
    """لا تعاقب مشرف أو البوت نفسه. بيرجع رسالة خطأ أو None."""
    me = await ctx.bot.get_me()
    if u.id == me.id:
        return "مش هعمل كده في نفسي 😄"
    st = await user_status(ctx, update.effective_chat.id, u.id)
    if st in ("administrator", "creator"):
        return "مينفعش مع مشرف. نزّله الأول لو عايز."
    return None

def bot_err(e):
    s = str(e)
    if "not enough rights" in s or "CHAT_ADMIN_REQUIRED" in s or "Forbidden" in type(e).__name__:
        return "معنديش صلاحية. خليني مشرف في الجروب وفعّل لي الحظر وحذف الرسايل."
    return "حصل خطأ من تليجرام: " + s[:120]

FULL = ChatPermissions(can_send_messages=True, can_send_audios=True, can_send_documents=True,
                       can_send_photos=True, can_send_videos=True, can_send_video_notes=True,
                       can_send_voice_notes=True, can_send_polls=True, can_send_other_messages=True,
                       can_add_web_page_previews=True)
NOPERM = ChatPermissions(can_send_messages=False)

async def do_mute(ctx, chat_id, uid, seconds=None):
    until = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=seconds)) if seconds else None
    await ctx.bot.restrict_chat_member(chat_id, uid, permissions=NOPERM, until_date=until)

async def do_unmute(ctx, chat_id, uid):
    try:
        perms = (await ctx.bot.get_chat(chat_id)).permissions or FULL
    except TelegramError:
        perms = FULL
    await ctx.bot.restrict_chat_member(chat_id, uid, permissions=perms)

async def do_ban(ctx, chat_id, uid, seconds=None):
    until = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=seconds)) if seconds else None
    await ctx.bot.ban_chat_member(chat_id, uid, until_date=until)

async def do_kick(ctx, chat_id, uid):
    await ctx.bot.ban_chat_member(chat_id, uid)
    await ctx.bot.unban_chat_member(chat_id, uid, only_if_banned=True)

def need_group(fn):
    async def w(update, ctx, args=""):
        if update.effective_chat.type not in ("group", "supergroup"):
            await reply(update, "الأمر ده للجروبات بس 👥")
            return
        return await fn(update, ctx, args)
    return w

def admin_only(right=None):
    def deco(fn):
        @need_group
        async def w(update, ctx, args=""):
            if right:
                ok = await has_right(update, ctx, right)
            else:
                ok = await is_admin_msg(update, ctx)
            if not ok:
                if args or update.effective_message.reply_to_message:
                    await reply(update, "⛔ الأمر ده للمشرفين فقط" + (" (بصلاحية مناسبة)." if right else "."))
                return
            return await fn(update, ctx, args)
        return w
    return deco

def by_name(update):
    return uname(update.effective_user) if update.effective_user else "مشرف"

NEED_TARGET = "اعمل رد على رسالة الشخص (أو اكتب الـ ID بتاعه) مع الأمر."

# ---------------------------------------------------------- أوامر العقوبات
@admin_only("can_restrict_members")
async def a_ban(update, ctx, args):
    u, reason = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    err = await safe_target(update, ctx, u)
    if err:
        return await reply(update, err)
    g = G(update.effective_chat.id)
    try:
        await do_ban(ctx, update.effective_chat.id, u.id)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    g["banned"][str(u.id)] = {"name": uname(u), "t": int(time.time())}
    log(g, "plog", by_name(update), "حظر", uname(u), reason.strip())
    gsave()
    await reply(update, "🚫 تم حظر %s" % mention(u.id, uname(u)) + ("\nالسبب: " + html.escape(reason.strip()) if reason.strip() else ""),
                parse_mode=ParseMode.HTML)

@admin_only("can_restrict_members")
async def a_unban(update, ctx, args):
    u, _ = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, "اكتب: رفع الحظر ID_الشخص (أو رد على رسالته). المحظور مش بيقدر يبعت رسايل فلازم الـ ID.")
    g = G(update.effective_chat.id)
    try:
        await ctx.bot.unban_chat_member(update.effective_chat.id, u.id, only_if_banned=True)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    g["banned"].pop(str(u.id), None)
    log(g, "plog", by_name(update), "رفع الحظر", uname(u))
    gsave()
    await reply(update, "✅ اتفك الحظر عن %s" % mention(u.id, uname(u)), parse_mode=ParseMode.HTML)

@admin_only("can_restrict_members")
async def a_tempban(update, ctx, args):
    u, rest = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET + "\nمثال: (بالرد) حظر مؤقت 2س")
    sec, reason = dur_parse(rest)
    if not sec:
        return await reply(update, "اكتب المدة: حظر مؤقت 30د أو 2س أو 1ي (د=دقيقة، س=ساعة، ي=يوم)")
    err = await safe_target(update, ctx, u)
    if err:
        return await reply(update, err)
    g = G(update.effective_chat.id)
    try:
        await do_ban(ctx, update.effective_chat.id, u.id, sec)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    g["banned"][str(u.id)] = {"name": uname(u), "t": int(time.time()), "until": int(time.time()) + sec}
    log(g, "plog", by_name(update), "حظر مؤقت " + dur_text(sec), uname(u), reason.strip())
    gsave()
    await reply(update, "⏳🚫 تم حظر %s لمدة %s" % (mention(u.id, uname(u)), dur_text(sec)), parse_mode=ParseMode.HTML)

@admin_only("can_restrict_members")
async def a_kick(update, ctx, args):
    u, reason = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    err = await safe_target(update, ctx, u)
    if err:
        return await reply(update, err)
    g = G(update.effective_chat.id)
    try:
        await do_kick(ctx, update.effective_chat.id, u.id)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    log(g, "plog", by_name(update), "طرد", uname(u), reason.strip())
    gsave()
    await reply(update, "👢 تم طرد %s (يقدر يرجع بلينك)" % mention(u.id, uname(u)), parse_mode=ParseMode.HTML)

@admin_only("can_restrict_members")
async def a_mute(update, ctx, args):
    u, rest = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET + "\nاختياري: كتم 30د")
    sec, reason = dur_parse(rest)
    err = await safe_target(update, ctx, u)
    if err:
        return await reply(update, err)
    g = G(update.effective_chat.id)
    try:
        await do_mute(ctx, update.effective_chat.id, u.id, sec)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    log(g, "plog", by_name(update), "كتم" + (" " + dur_text(sec) if sec else ""), uname(u), reason.strip())
    gsave()
    await reply(update, "🔇 تم كتم %s%s" % (mention(u.id, uname(u)), " لمدة " + dur_text(sec) if sec else " (لحد ما يتفك)"),
                parse_mode=ParseMode.HTML)

@admin_only("can_restrict_members")
async def a_unmute(update, ctx, args):
    u, _ = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    g = G(update.effective_chat.id)
    try:
        await do_unmute(ctx, update.effective_chat.id, u.id)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    log(g, "plog", by_name(update), "فك الكتم", uname(u))
    gsave()
    await reply(update, "🔊 اتفك الكتم عن %s" % mention(u.id, uname(u)), parse_mode=ParseMode.HTML)

async def apply_auto_punish(ctx, chat, u, g, count):
    """عقوبة بعد الوصول لحد التحذيرات. بترجع نص النتيجة."""
    kind = g["set"]["punish"]
    try:
        if kind == "ban":
            await do_ban(ctx, chat.id, u.id)
            g["banned"][str(u.id)] = {"name": uname(u), "t": int(time.time())}
        elif kind == "kick":
            await do_kick(ctx, chat.id, u.id)
        else:
            await do_mute(ctx, chat.id, u.id, 86400)
    except TelegramError as e:
        return "⚠️ وصل للحد بس معرفتش أعاقبه: " + bot_err(e)
    g["warns"][str(u.id)] = 0
    log(g, "plog", "البوت (عقوبة تلقائية)", PUNISH_AR[kind], uname(u), "وصل %d تحذيرات" % count)
    return "⚖️ وصل %d تحذيرات، العقوبة: %s%s" % (count, PUNISH_AR[kind], " (يوم)" if kind == "mute" else "")

async def add_warn(ctx, chat, u, g, by, reason=""):
    n = g["warns"].get(str(u.id), 0) + 1
    g["warns"][str(u.id)] = n
    limit = g["set"]["warn_limit"]
    log(g, "plog", by, "تحذير %d/%d" % (n, limit), uname(u), reason)
    txt = "⚠️ تحذير %d/%d لـ %s" % (n, limit, mention(u.id, uname(u)))
    if reason:
        txt += "\nالسبب: " + html.escape(reason)
    if n >= limit and g["set"]["autopunish"]:
        txt += "\n" + await apply_auto_punish(ctx, chat, u, g, n)
    elif n >= limit:
        txt += "\n(وصل للحد. العقوبة التلقائية مقفولة)"
    gsave()
    return txt

@admin_only()
async def a_warn(update, ctx, args):
    u, reason = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    err = await safe_target(update, ctx, u)
    if err:
        return await reply(update, err)
    g = G(update.effective_chat.id)
    await reply(update, await add_warn(ctx, update.effective_chat, u, g, by_name(update), reason.strip()),
                parse_mode=ParseMode.HTML)

@admin_only()
async def a_unwarn(update, ctx, args):
    u, _ = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    g = G(update.effective_chat.id)
    n = max(0, g["warns"].get(str(u.id), 0) - 1)
    g["warns"][str(u.id)] = n
    log(g, "plog", by_name(update), "حذف تحذير", uname(u))
    gsave()
    await reply(update, "✅ اتشال تحذير من %s. التحذيرات دلوقتي: %d/%d" % (
        mention(u.id, uname(u)), n, g["set"]["warn_limit"]), parse_mode=ParseMode.HTML)

@admin_only("can_promote_members")
async def a_promote(update, ctx, args):
    u, _ = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    g = G(update.effective_chat.id)
    try:
        await ctx.bot.promote_chat_member(update.effective_chat.id, u.id, can_delete_messages=True,
                                          can_restrict_members=True, can_pin_messages=True,
                                          can_invite_users=True, can_manage_video_chats=True)
    except TelegramError as e:
        return await reply(update, bot_err(e) + "\n(الترقية لازم أكون مشرف وعندي صلاحية إضافة مشرفين.)")
    _mcache.pop((update.effective_chat.id, u.id), None)
    log(g, "alog", by_name(update), "ترقية", uname(u))
    gsave()
    await reply(update, "⭐ تمت ترقية %s لمشرف" % mention(u.id, uname(u)), parse_mode=ParseMode.HTML)

@admin_only("can_promote_members")
async def a_demote(update, ctx, args):
    u, _ = await resolve_target(update, ctx, args)
    if not u:
        return await reply(update, NEED_TARGET)
    g = G(update.effective_chat.id)
    try:
        await ctx.bot.promote_chat_member(update.effective_chat.id, u.id, can_delete_messages=False,
                                          can_restrict_members=False, can_pin_messages=False,
                                          can_invite_users=False, can_manage_video_chats=False,
                                          can_promote_members=False, can_change_info=False,
                                          can_post_messages=False, can_edit_messages=False,
                                          is_anonymous=False)
    except TelegramError as e:
        return await reply(update, bot_err(e) + "\n(مقدرش أنزّل مشرف رفعه حد غيري.)")
    _mcache.pop((update.effective_chat.id, u.id), None)
    log(g, "alog", by_name(update), "تنزيل", uname(u))
    gsave()
    await reply(update, "⬇️ تم تنزيل %s" % mention(u.id, uname(u)), parse_mode=ParseMode.HTML)

@need_group
async def a_admins(update, ctx, args):
    try:
        adms = await ctx.bot.get_chat_administrators(update.effective_chat.id)
    except TelegramError as e:
        return await reply(update, bot_err(e))
    lines = []
    for a in adms:
        if a.user.is_bot:
            continue
        lines.append("%s %s" % ("👑" if a.status == "creator" else "🛡️", mention(a.user.id, uname(a.user))))
    await reply(update, "🛡️ المشرفين:\n" + ("\n".join(lines) or "-"), parse_mode=ParseMode.HTML)

@admin_only()
async def a_banned(update, ctx, args):
    g = G(update.effective_chat.id)
    now = time.time()
    lines = []
    for uid, d in g["banned"].items():
        if d.get("until") and d["until"] < now:
            continue
        lines.append("• %s (ID: %s)" % (html.escape(d["name"]), uid))
    await reply(update, "🚫 المحظورين عن طريق البوت:\n" + ("\n".join(lines[:50]) or "مفيش") +
                "\n\n(تليجرام مش بيسمح للبوت يشوف المحظورين اللي اتحظروا بره البوت.)", parse_mode=ParseMode.HTML)

@admin_only()
async def a_plog(update, ctx, args):
    await reply(update, "📜 سجل العقوبات (آخر 15):\n" + fmt_log(G(update.effective_chat.id)["plog"]), parse_mode=ParseMode.HTML)

@admin_only()
async def a_alog(update, ctx, args):
    await reply(update, "🗂️ سجل الإدارة (آخر 15):\n" + fmt_log(G(update.effective_chat.id)["alog"]), parse_mode=ParseMode.HTML)

@need_group
async def a_mywarns(update, ctx, args):
    u, _ = await resolve_target(update, ctx, args)
    u = u or update.effective_user
    g = G(update.effective_chat.id)
    await reply(update, "تحذيرات %s: %d/%d" % (mention(u.id, uname(u)), g["warns"].get(str(u.id), 0),
                g["set"]["warn_limit"]), parse_mode=ParseMode.HTML)

@admin_only()
async def a_warnlimit(update, ctx, args):
    p = args.strip()
    if not p.isdigit() or not (1 <= int(p) <= 20):
        return await reply(update, "اكتب: حد التحذيرات 3 (من 1 لـ 20)")
    g = G(update.effective_chat.id)
    g["set"]["warn_limit"] = int(p)
    log(g, "alog", by_name(update), "حد التحذيرات", "", p)
    gsave()
    await reply(update, "✅ حد التحذيرات بقى %s" % p)

# ---------------------------------------------------------- الحماية: أوامر
def feat_by_name(name):
    n = nar(name.strip())
    for key, ar, aliases in FEATURES:
        if n in [nar(a) for a in aliases] or n == nar(ar):
            return key, ar
    return None, None

async def set_feature(update, ctx, key, ar, val):
    g = G(update.effective_chat.id)
    g["set"][key] = val
    log(g, "alog", by_name(update), ("تشغيل " if val else "إيقاف ") + ar)
    gsave()

def lock_cmd(key, ar, val):
    @admin_only()
    async def f(update, ctx, args):
        await set_feature(update, ctx, key, ar, val)
        await reply(update, ("🔒 اتقفل: " if val else "🔓 اتفتح: ") + ar)
    return f

def toggle_cmd(key, ar):
    @admin_only()
    async def f(update, ctx, args):
        a = nar(args.strip())
        g = G(update.effective_chat.id)
        if a in ("ايقاف", "قفل", "off", "الغاء", "الغا"):
            await set_feature(update, ctx, key, ar, False)
            return await reply(update, "⏹️ اتقفل: " + ar)
        if key == "autopunish":
            kinds = {"كتم": "mute", "حظر": "ban", "طرد": "kick"}
            if a in kinds:
                g["set"]["punish"] = kinds[a]
            elif a:
                return await reply(update, "اكتب: عقوبة تلقائية كتم  (أو حظر / طرد / إيقاف)")
        await set_feature(update, ctx, key, ar, True)
        extra = " (النوع: %s، بعد %d تحذيرات)" % (PUNISH_AR[g["set"]["punish"]], g["set"]["warn_limit"]) if key == "autopunish" else ""
        await reply(update, "✅ اشتغل: " + ar + extra)
    return f

@admin_only()
async def a_protect_on(update, ctx, args):
    g = G(update.effective_chat.id)
    for k in ("links", "spam", "repeat", "flood", "antibot", "autowarn", "autopunish"):
        g["set"][k] = True
    log(g, "alog", by_name(update), "تشغيل الحماية")
    gsave()
    await reply(update, "🛡️ الحماية اشتغلت: قفل روابط + سبام + تكرار + إغراق + حسابات مزعجة + تحذير وعقوبة تلقائية.\n"
                        "الصور والفيديو والملفات سيبتها زي ما هي (اقفلها بـ: قفل الصور...).")

@admin_only()
async def a_protect_off(update, ctx, args):
    g = G(update.effective_chat.id)
    for k, _, _ in FEATURES:
        g["set"][k] = False
    log(g, "alog", by_name(update), "إلغاء الحماية")
    gsave()
    await reply(update, "⏹️ اتلغت كل أنواع الحماية.")

@admin_only()
async def a_on(update, ctx, args):
    key, ar = feat_by_name(args)
    if not key:
        return await reply(update, "اكتب: تشغيل الروابط / الصور / الفيديو / الملفات / التكرار / السبام / الاغراق / الحسابات المزعجة / تحذير تلقائي / عقوبة تلقائية")
    await set_feature(update, ctx, key, ar, True)
    await reply(update, "✅ اشتغل: " + ar)

@admin_only()
async def a_off(update, ctx, args):
    key, ar = feat_by_name(args)
    if not key:
        return await reply(update, "اكتب: إيقاف الروابط / الصور ... (نفس أسماء التشغيل)")
    await set_feature(update, ctx, key, ar, False)
    await reply(update, "⏹️ اتقفل: " + ar)

def settings_view(chat_id):
    g = G(chat_id)
    s = g["set"]
    lines = ["⚙️ إعدادات الجروب (خاصة بالجروب ده بس):\n"]
    kb = []
    for key, ar, _ in FEATURES:
        on = s[key]
        lines.append("%s %s" % ("🟢" if on else "⚪", ar))
        kb.append([InlineKeyboardButton("%s %s" % ("🟢" if on else "⚪", ar), callback_data="st:" + key)])
    lines.append("\n⚖️ العقوبة: %s بعد %d تحذيرات" % (PUNISH_AR[s["punish"]], s["warn_limit"]))
    lines.append("💾 الحفظ: " + ("شغال (لو الاستضافة مسحت الملفات عند الريستارت الإعدادات هترجع للافتراضي)" if STORAGE["ok"]
                                else "مش شغال، الإعدادات هتتمسح مع أول ريستارت"))
    lines.append("\nدوس على أي زرار عشان تشغله أو تقفله.")
    return "\n".join(lines), InlineKeyboardMarkup(kb)

@admin_only()
async def a_settings(update, ctx, args):
    text, kb = settings_view(update.effective_chat.id)
    await reply(update, text, reply_markup=kb)

async def cb_settings(update, ctx):
    q = update.callback_query
    chat = q.message.chat
    st = await user_status(ctx, chat.id, q.from_user.id)
    if st not in ("administrator", "creator"):
        return await q.answer("⛔ للمشرفين فقط", show_alert=True)
    key = q.data.split(":")[1]
    g = G(chat.id)
    if key in g["set"] and isinstance(g["set"][key], bool):
        g["set"][key] = not g["set"][key]
        log(g, "alog", uname(q.from_user), ("تشغيل " if g["set"][key] else "إيقاف ") + key)
        gsave()
    text, kb = settings_view(chat.id)
    await q.answer()
    try:
        await q.edit_message_text(text, reply_markup=kb)
    except TelegramError:
        pass

@admin_only()
async def a_adminhelp(update, ctx, args):
    await reply(update, ADMIN_HELP)

@need_group
async def a_gstats(update, ctx, args):
    cid = str(update.effective_chat.id)
    g = G(cid)
    st = STATS.get(cid, {})
    total = sum(v["n"] for v in st.values())
    try:
        cnt = await ctx.bot.get_chat_member_count(update.effective_chat.id)
    except TelegramError:
        cnt = "؟"
    await reply(update, "📊 إحصائيات الجروب\n👥 الأعضاء: %s\n💬 رسايل اتحسبت من وقت ما البوت اشتغل: %d\n"
                        "🧑‍💻 أعضاء اتكلموا: %d\n⚠️ أعضاء عليهم تحذيرات: %d\n🚫 محظورين بالبوت: %d" % (
                    cnt, total, len(st), sum(1 for v in g["warns"].values() if v), len(g["banned"])))

@need_group
async def a_mstats(update, ctx, args):
    st = STATS.get(str(update.effective_chat.id), {})
    top = sorted(st.items(), key=lambda kv: -kv[1]["n"])[:10]
    if not top:
        return await reply(update, "لسه مفيش إحصائيات.")
    medals = ["🥇", "🥈", "🥉"]
    lines = ["%s %s - %d رسالة" % (medals[i] if i < 3 else "%d)" % (i + 1), html.escape(v["name"]), v["n"])
             for i, (uid, v) in enumerate(top)]
    await reply(update, "📈 أنشط الأعضاء:\n" + "\n".join(lines), parse_mode=ParseMode.HTML)

ADMIN_HELP = (
    "👑 أوامر الإدارة (للمشرفين، بالرد على رسالة الشخص):\n"
    "حظر | رفع الحظر | حظر مؤقت 2س | طرد | كتم [30د] | فك الكتم\n"
    "تحذير [سبب] | حذف التحذير | تحذيراتي | حد التحذيرات 3\n"
    "ترقية | تنزيل | المشرفين | المحظورين | سجل العقوبات | سجل الإدارة\n\n"
    "🛡️ الحماية:\n"
    "قفل/فتح: الروابط - الصور - الفيديو - الملفات - التكرار - السبام\n"
    "حماية | إلغاء الحماية\n"
    "منع الحسابات المزعجة | منع الإغراق بالرسائل | تحذير تلقائي | عقوبة تلقائية [كتم/حظر/طرد]\n"
    "(اكتب إيقاف بعد أي واحد منهم عشان تقفله، مثال: تحذير تلقائي إيقاف)\n\n"
    "⚙️ التحكم: الإعدادات | تشغيل X | إيقاف X | إحصائيات الجروب | إحصائيات الأعضاء | قائمة الأوامر"
)

ADMIN_PHRASES = {}
def areg(fn, *phrases):
    for p in phrases:
        ADMIN_PHRASES[nar(p)] = fn

areg(a_ban, "حظر"); areg(a_unban, "رفع الحظر", "فك الحظر", "الغاء الحظر")
areg(a_tempban, "حظر مؤقت"); areg(a_kick, "طرد"); areg(a_mute, "كتم"); areg(a_unmute, "فك الكتم", "الغاء الكتم")
areg(a_warn, "تحذير"); areg(a_unwarn, "حذف التحذير", "حذف تحذير", "مسح التحذير")
areg(a_promote, "ترقية", "رفع مشرف"); areg(a_demote, "تنزيل", "تنزيل مشرف")
areg(a_admins, "المشرفين"); areg(a_banned, "المحظورين"); areg(a_plog, "سجل العقوبات"); areg(a_alog, "سجل الإدارة")
areg(a_mywarns, "تحذيراتي", "التحذيرات"); areg(a_warnlimit, "حد التحذيرات")
for _k, _ar in (("links", "الروابط"), ("photos", "الصور"), ("video", "الفيديو"), ("files", "الملفات"),
                ("repeat", "التكرار"), ("spam", "السبام")):
    areg(lock_cmd(_k, _ar, True), "قفل " + _ar)
    areg(lock_cmd(_k, _ar, False), "فتح " + _ar)
areg(a_protect_on, "حماية"); areg(a_protect_off, "إلغاء الحماية", "الغاء الحمايه")
areg(toggle_cmd("antibot", "منع الحسابات المزعجة"), "منع الحسابات المزعجة")
areg(toggle_cmd("flood", "منع الإغراق"), "منع الإغراق بالرسائل", "منع الاغراق بالرسايل", "منع الإغراق")
areg(toggle_cmd("autowarn", "تحذير تلقائي"), "تحذير تلقائي")
areg(toggle_cmd("autopunish", "عقوبة تلقائية"), "عقوبة تلقائية")
areg(a_settings, "الإعدادات", "اعدادات", "الاعدادات"); areg(a_on, "تشغيل"); areg(a_off, "إيقاف", "ايقاف")
areg(a_adminhelp, "أوامر الإدارة", "اوامر الادارة")
areg(a_gstats, "إحصائيات الجروب", "احصائيات الجروب"); areg(a_mstats, "إحصائيات الأعضاء", "احصائيات الاعضاء")
_PHRASES_SORTED = sorted(ADMIN_PHRASES, key=lambda p: -len(p))

async def try_admin(update, ctx):
    """لو الرسالة أمر إدارة ينفذه ويرجع True."""
    text = update.message.text.strip()
    if text.startswith("/"):
        text = text[1:]
    text = re.sub(r"^(\S+?)@\w+", r"\1", text, count=1)
    n = nar(text)
    for p in _PHRASES_SORTED:
        if n.startswith(p) and (len(n) == len(p) or n[len(p)] in " \n"):
            if p in (nar("تشغيل"), nar("إيقاف"), nar("ايقاف")) and not feat_by_name(text[len(p):])[0]:
                continue
            await ADMIN_PHRASES[p](update, ctx, text[len(p):].strip())
            return True
    return False

# ---------------------------------------------------------- الحماية: الفحص
LINK_RE = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|\b[\w-]+\.(com|net|org|me|io|xyz|ru|info|app|link|gg|co)\b)", re.I)
AD_NAME_RE = re.compile(r"(t\.me|https?://|www\.|\.com|\.xyz|promo|casino|bet365|crypto|airdrop|sex|porn|18\+)", re.I)
FLOOD = {}      # (chat,user) -> deque of times
REPEAT = {}     # (chat,user) -> list of (time, text)

def has_link(m):
    for e in (m.entities or []) + (m.caption_entities or []):
        if e.type in ("url", "text_link"):
            return True
    return bool(LINK_RE.search(m.text or m.caption or ""))

def is_spam(m):
    t = m.text or m.caption or ""
    ents = (m.entities or []) + (m.caption_entities or [])
    mentions = sum(1 for e in ents if e.type in ("mention", "text_mention"))
    fwd = getattr(m, "forward_origin", None) or getattr(m, "forward_from_chat", None)
    fwd_chan = bool(fwd) and getattr(fwd, "type", "") == "channel"
    return len(t) > 800 or mentions > 4 or fwd_chan

async def notice(ctx, chat_id, text, secs=10):
    try:
        m = await ctx.bot.send_message(chat_id, text, parse_mode=ParseMode.HTML)
    except TelegramError:
        return
    async def later():
        await asyncio.sleep(secs)
        try:
            await m.delete()
        except TelegramError:
            pass
    asyncio.create_task(later())

async def violation(update, ctx, g, why):
    msg, chat, u = update.message, update.effective_chat, update.effective_user
    try:
        await msg.delete()
    except TelegramError as e:
        if not g.get("warned_nodel"):
            g["warned_nodel"] = True
            await notice(ctx, chat.id, "⚠️ ماقدرتش أمسح الرسالة. خليني مشرف وفعّل لي «حذف الرسائل».", 20)
        return
    if g["set"]["autowarn"]:
        await notice(ctx, chat.id, "🛡️ ممنوع %s.\n%s" % (why, await add_warn(ctx, chat, u, g, "البوت (تلقائي)", why)), 15)
    else:
        await notice(ctx, chat.id, "🛡️ %s: ممنوع %s هنا." % (mention(u.id, uname(u)), why))

async def protect(update, ctx):
    msg = update.message
    chat = update.effective_chat
    if not msg or not chat or chat.type not in ("group", "supergroup") or not update.effective_user:
        return
    u = update.effective_user
    cid = str(chat.id)
    g = G(chat.id)
    s = g["set"]
    # إحصائيات
    if not u.is_bot:
        e = STATS.setdefault(cid, {}).setdefault(str(u.id), {"n": 0, "name": uname(u)})
        e["n"] += 1
        e["name"] = uname(u)
        if STATS[cid] and sum(v["n"] for v in STATS[cid].values()) % 25 == 0:
            gsave(force=False)
    # دخول أعضاء جدد: منع البوتات والحسابات المزعجة
    if msg.new_chat_members and s["antibot"]:
        adder_admin = (await user_status(ctx, chat.id, u.id)) in ("administrator", "creator")
        for nm in msg.new_chat_members:
            if nm.id == (await ctx.bot.get_me()).id:
                continue
            bad = (nm.is_bot and not adder_admin) or AD_NAME_RE.search((nm.full_name or "") + " " + (nm.username or ""))
            if bad:
                try:
                    await do_ban(ctx, chat.id, nm.id)
                    log(g, "plog", "البوت (حماية)", "حظر حساب مزعج", uname(nm))
                    await notice(ctx, chat.id, "🛡️ اتمنع حساب مزعج: %s" % html.escape(uname(nm)))
                except TelegramError:
                    pass
        gsave()
        return
    if u.is_bot or (msg.sender_chat and msg.sender_chat.id == chat.id):
        return
    if not any((s["links"], s["photos"], s["video"], s["files"], s["repeat"], s["spam"], s["flood"])):
        return
    if (await user_status(ctx, chat.id, u.id)) in ("administrator", "creator"):
        return
    now = time.time()
    # إغراق
    if s["flood"]:
        dq = FLOOD.setdefault((chat.id, u.id), deque(maxlen=10))
        dq.append(now)
        if len(dq) >= 6 and now - dq[-6] <= 8:
            dq.clear()
            try:
                await do_mute(ctx, chat.id, u.id, 600)
                log(g, "plog", "البوت (إغراق)", "كتم 10 دقايق", uname(u), "رسايل كتير بسرعة")
                gsave()
                await notice(ctx, chat.id, "🌊 تم كتم %s 10 دقايق بسبب الإغراق بالرسائل." % mention(u.id, uname(u)), 15)
            except TelegramError:
                pass
            try:
                await msg.delete()
            except TelegramError:
                pass
            raise ApplicationHandlerStop
    why = None
    if s["photos"] and msg.photo:
        why = "الصور"
    elif s["video"] and (msg.video or msg.video_note or msg.animation):
        why = "الفيديو"
    elif s["files"] and msg.document and not msg.animation:
        why = "الملفات"
    elif s["links"] and has_link(msg):
        why = "الروابط"
    elif s["spam"] and is_spam(msg):
        why = "السبام"
    elif s["repeat"] and (msg.text or msg.caption):
        lst = [x for x in REPEAT.get((chat.id, u.id), []) if now - x[0] < 60]
        key = nar((msg.text or msg.caption).strip())
        lst.append((now, key))
        REPEAT[(chat.id, u.id)] = lst
        if sum(1 for x in lst if x[1] == key) >= 3:
            why = "تكرار الرسايل"
    if why:
        await violation(update, ctx, g, why)
        raise ApplicationHandlerStop

# ================================================================== أزرار القائمة: تحميل / قرآن / زخرفة
SURAHS = ["الفاتحة","البقرة","آل عمران","النساء","المائدة","الأنعام","الأعراف","الأنفال","التوبة","يونس","هود","يوسف","الرعد","إبراهيم","الحجر","النحل","الإسراء","الكهف","مريم","طه","الأنبياء","الحج","المؤمنون","النور","الفرقان","الشعراء","النمل","القصص","العنكبوت","الروم","لقمان","السجدة","الأحزاب","سبأ","فاطر","يس","الصافات","ص","الزمر","غافر","فصلت","الشورى","الزخرف","الدخان","الجاثية","الأحقاف","محمد","الفتح","الحجرات","ق","الذاريات","الطور","النجم","القمر","الرحمن","الواقعة","الحديد","المجادلة","الحشر","الممتحنة","الصف","الجمعة","المنافقون","التغابن","الطلاق","التحريم","الملك","القلم","الحاقة","المعارج","نوح","الجن","المزمل","المدثر","القيامة","الإنسان","المرسلات","النبأ","النازعات","عبس","التكوير","الانفطار","المطففين","الانشقاق","البروج","الطارق","الأعلى","الغاشية","الفجر","البلد","الشمس","الليل","الضحى","الشرح","التين","العلق","القدر","البينة","الزلزلة","العاديات","القارعة","التكاثر","العصر","الهمزة","الفيل","قريش","الماعون","الكوثر","الكافرون","النصر","المسد","الإخلاص","الفلق","الناس"]
SURAH_IDX = {nar(n): i + 1 for i, n in enumerate(SURAHS)}

def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def quran_fetch(q):
    q = nar(q.strip().replace("سورة", "").replace("سوره", "")).strip()
    m = re.match(r"^(\d+)\s*[:/\-]\s*(\d+)$", q)
    if m:
        d = http_json("https://api.alquran.cloud/v1/ayah/%s:%s/quran-uthmani" % (m.group(1), m.group(2)))["data"]
        return ["%s\n\n﴿%s﴾ [%s:%s]" % (d["text"].strip(), d["surah"]["name"], d["surah"]["number"], d["numberInSurah"])]
    n = int(q) if q.isdigit() else SURAH_IDX.get(q)
    if not n or not 1 <= n <= 114:
        raise ValueError("مش لاقي السورة دي. اكتب اسمها (مثلا الكهف) أو رقمها (18) أو سورة:آية (2:255)")
    d = http_json("https://api.alquran.cloud/v1/surah/%d/quran-uthmani" % n)["data"]
    chunks, cur = [], d["name"] + "\n\n"
    for a in d["ayahs"]:
        piece = "%s ﴿%d﴾ " % (a["text"].strip(), a["numberInSurah"])
        if len(cur) + len(piece) > 3800:
            chunks.append(cur)
            cur = ""
        cur += piece
    chunks.append(cur)
    return chunks[:8]

_MAPS = {}
def _mk(upper, lower):
    d = {}
    for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        d[c] = upper[i]
    for i, c in enumerate("abcdefghijklmnopqrstuvwxyz"):
        d[c] = lower[i]
    return d
def _seq(start, n=26):
    return [chr(start + i) for i in range(n)]
_MAPS["bold"] = _mk(_seq(0x1D5D4), _seq(0x1D5EE))       # sans bold
_MAPS["script"] = _mk(_seq(0x1D4D0), _seq(0x1D4EA))     # bold script
_MAPS["double"] = _mk(_seq(0x1D538), _seq(0x1D552))     # double-struck (بعض الحروف تتعوض تحت)
_MAPS["circle"] = _mk(_seq(0x24B6), _seq(0x24D0))
_NOCONN = set("ادذرزوةىءأإآؤئ")

def tatweel(t):
    out = []
    for i, c in enumerate(t):
        out.append(c)
        if "\u0621" <= c <= "\u064A" and c not in _NOCONN and i + 1 < len(t) and "\u0621" <= t[i + 1] <= "\u064A":
            out.append("ـ")
    return "".join(out)

def decorate(t):
    t = t.strip()[:60]
    res = []
    if re.search(r"[\u0600-\u06FF]", t):
        tt = tatweel(t)
        res += [tt, "꧁ %s ꧂" % tt, "﴿ %s ﴾" % t, "❀ %s ❀" % tt, "★彡 %s 彡★" % tt,
                "『 %s 』" % t, "•°¯`•• %s ••´¯°•" % tt, "✦ %s ✦" % t]
    else:
        for name in ("bold", "script", "double", "circle"):
            res.append("".join(_MAPS[name].get(c, c) for c in t))
        res += ["꧁ %s ꧂" % t, "★彡 %s 彡★" % t]
    return res

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 تحميل", callback_data="menu:dl"),
         InlineKeyboardButton("📖 قرآن", callback_data="menu:quran"),
         InlineKeyboardButton("✨ زخرفة", callback_data="menu:deco")],
        [InlineKeyboardButton("🎮 ألعاب", callback_data="menu:games"),
         InlineKeyboardButton("👑 أوامر الإدارة", callback_data="menu:admin")],
        [InlineKeyboardButton("📖 المساعدة", callback_data="menu:help")],
    ])

PROMPTS = {
    "dl": ("dl", "📥 ابعت اسم الأغنية أو رابط يوتيوب وأنا أحملهالك."),
    "quran": ("quran", "📖 ابعت اسم السورة (مثلا: الكهف) أو رقمها (18) أو سورة:آية (2:255)."),
    "deco": ("deco", "✨ ابعت الاسم أو الكلمة اللي عايز تزخرفها."),
}

async def cb_menu(update, ctx):
    q = update.callback_query
    k = q.data.split(":")[1]
    await q.answer()
    if k in PROMPTS:
        ctx.user_data["await"] = PROMPTS[k][0]
        await q.message.reply_text(PROMPTS[k][1])
    elif k == "games":
        await q.message.reply_text(GAMES_TEXT)
    elif k == "admin":
        await q.message.reply_text(ADMIN_HELP)
    else:
        await q.message.reply_text(HELP_TEXT)

async def handle_await(update, ctx, text):
    mode = ctx.user_data.pop("await", None)
    if mode == "dl":
        await download_audio(update, ctx, text)
    elif mode == "quran":
        w = await reply(update, "ثواني... 📖")
        try:
            for part in await asyncio.to_thread(quran_fetch, text):
                await reply(update, part)
        except ValueError as e:
            await reply(update, str(e))
        except Exception:
            await reply(update, "معرفتش أجيب الآيات دلوقتي (النت أو الخدمة). جرب تاني بعد شوية.")
        try:
            await w.delete()
        except Exception:
            pass
    elif mode == "deco":
        await reply(update, "\n\n".join(decorate(text)))

async def c_quran(update, ctx):
    parts = update.message.text.split(None, 1)
    if len(parts) > 1:
        ctx.user_data["await"] = "quran"
        await handle_await(update, ctx, parts[1])
    else:
        ctx.user_data["await"] = "quran"
        await reply(update, PROMPTS["quran"][1])

async def c_deco(update, ctx):
    parts = update.message.text.split(None, 1)
    ctx.user_data["await"] = "deco"
    if len(parts) > 1:
        await handle_await(update, ctx, parts[1])
    else:
        await reply(update, PROMPTS["deco"][1])

async def c_dl(update, ctx):
    parts = update.message.text.split(None, 1)
    if len(parts) > 1:
        await download_audio(update, ctx, parts[1])
    else:
        ctx.user_data["await"] = "dl"
        await reply(update, PROMPTS["dl"][1])

async def c_menu(update, ctx):
    await reply(update, "اختار من القائمة 👇", reply_markup=main_menu())


# ------------------------------------------------------------------ الراوتر
COMMANDS = {}
def reg(fn, *names):
    for n in names:
        COMMANDS[n] = fn

reg(c_start, "start", "ابدأ", "ابدا")
reg(c_help, "help", "مساعدة", "المساعدة", "الاوامر", "الأوامر", "اوامر", "أوامر", "قائمة_الأوامر")
reg(c_games, "games", "العاب", "ألعاب", "الالعاب", "الألعاب")
reg(c_play, "تشغيل", "شغل", "play", "غنيلي")
reg(c_guess, "خمن", "game", "خمن_الرقم")
reg(c_math, "حساب", "math")
reg(c_xo, "xo", "اكس", "إكس")
reg(c_rps, "حجر", "rps", "حجرورقةمقص")
reg(c_hang, "مشنقة", "المشنقة", "hang")
reg(c_quiz, "سؤال", "اسئلة", "أسئلة", "quiz")
reg(c_kat, "كت", "kat")
reg(c_saraha, "صراحة", "صراحه")
reg(c_khayarok, "خيروك", "لو_خيروك")
reg(c_joke, "نكتة", "نكته")
reg(c_dice, "نرد", "dice")
reg(c_coin, "عملة", "عمله", "coin")
reg(c_choose, "اختار", "اختر")
reg(c_balance, "رصيد", "فلوسي", "balance")
reg(c_bank, "البنك", "بنك", "bank")
reg(c_salary, "راتب", "salary")
reg(c_top, "ترتيب", "الاغنى", "الأغنى", "top")
reg(c_transfer, "تحويل", "حول")
reg(c_bet, "رهان", "bet")
reg(c_slot, "سلوت", "slot")
reg(c_tag, "تاك", "تاك_للكل", "tag", "all", "منشن", "منشن_للكل")
reg(c_quran, "قرآن", "قران", "quran")
reg(c_deco, "زخرفة", "زخرفه", "زخرف")
reg(c_dl, "تحميل", "حمل", "download")
reg(c_menu, "قائمة", "قايمة", "menu", "القائمة")

# ================================================================== المرحلة 2: النقاط والرتب + لعبة السرعة
POINTS_FILE = "points.json"
POINTS = load(POINTS_FILE)   # {chat_id: {user_id: {"p": نقاط, "name": اسم, "last": آخر نقطة}}}
RANKS = [(0, "🌱 مبتدئ"), (50, "🙂 عضو"), (150, "💬 متفاعل"), (400, "⭐ نجم"),
         (800, "🔥 محترف"), (1500, "💎 أسطورة"), (3000, "👑 ملك الجروب")]
MSG_COOLDOWN = 20   # ثانية بين كل نقطة رسالة (عشان ما حدش يعمل سبام نقاط)
SPEED_WORDS = ["مدرسة", "تليجرام", "برمجة", "كمبيوتر", "موبايل", "سيارة", "حديقة", "مكتبة", "شوكولاتة",
               "اسكندرية", "فلسطين", "رمضان", "طيارة", "جامعة", "قهوة", "صحراء", "مستشفى", "ملعب",
               "صاروخ", "كهرباء", "مطبخ", "سلحفاة", "عصفور", "بطيخ", "نظارة"]
_pts_saved = {"t": 0}

def pts_save(force=False):
    if force or time.time() - _pts_saved["t"] > 30:
        _pts_saved["t"] = time.time()
        save(POINTS_FILE, POINTS)

def prank(p):
    cur = RANKS[0][1]
    nxt = None
    for i, (need, name) in enumerate(RANKS):
        if p >= need:
            cur = name
            nxt = RANKS[i + 1] if i + 1 < len(RANKS) else None
    return cur, nxt

def pacc(chat_id, user):
    d = POINTS.setdefault(str(chat_id), {}).setdefault(str(user.id), {"p": 0, "name": "", "last": 0})
    d["name"] = user.first_name or "عضو"
    return d

def add_points(chat_id, user, n):
    """بيرجع (النقاط الجديدة, رتبة جديدة لو اترقّى)."""
    d = pacc(chat_id, user)
    before = prank(d["p"])[0]
    d["p"] += n
    after = prank(d["p"])[0]
    pts_save()
    return d["p"], (after if after != before else None)

async def c_mypoints(update, ctx):
    chat = update.effective_chat
    if chat.type not in ("group", "supergroup"):
        return await reply(update, "النقاط للجروبات بس 👥")
    r = update.message.reply_to_message
    u = r.from_user if (r and r.from_user and not r.from_user.is_bot) else update.effective_user
    d = pacc(chat.id, u)
    cur, nxt = prank(d["p"])
    board = sorted(POINTS.get(str(chat.id), {}).items(), key=lambda kv: -kv[1]["p"])
    pos = next((i + 1 for i, (k, _) in enumerate(board) if k == str(u.id)), "-")
    txt = "%s\n⭐ النقاط: %d\n🏅 الرتبة: %s\n📊 ترتيبك: %s من %d" % (
        mention(u.id, uname(u)) if "uname" in globals() else html.escape(u.first_name or ""),
        d["p"], cur, pos, len(board))
    if nxt:
        txt += "\n⬆️ باقي %d نقطة على %s" % (nxt[0] - d["p"], nxt[1])
    await reply(update, txt, parse_mode=ParseMode.HTML)

async def c_toppoints(update, ctx):
    chat = update.effective_chat
    if chat.type not in ("group", "supergroup"):
        return await reply(update, "النقاط للجروبات بس 👥")
    board = sorted(POINTS.get(str(chat.id), {}).items(), key=lambda kv: -kv[1]["p"])[:10]
    if not board:
        return await reply(update, "لسه مفيش نقاط. اكتبوا في الجروب والعبوا «سرعة» 🎮")
    medals = ["🥇", "🥈", "🥉"]
    lines = ["%s %s - %d (%s)" % (medals[i] if i < 3 else "%d)" % (i + 1), html.escape(v["name"]), v["p"], prank(v["p"])[0])
             for i, (_, v) in enumerate(board)]
    await reply(update, "🏆 متصدرين النقاط:\n" + "\n".join(lines), parse_mode=ParseMode.HTML)

async def c_ranks(update, ctx):
    lines = ["%s - من %d نقطة" % (n, need) for need, n in RANKS]
    await reply(update, "🏅 الرتب:\n" + "\n".join(lines) +
                "\n\nبتاخد نقطة على الرسالة (كل %d ثانية) و10 نقاط لو كسبت «سرعة»." % MSG_COOLDOWN)

async def speed_timeout(ctx, chat_id, word):
    await asyncio.sleep(30)
    g = ctx.bot_data.get("speed", {}).get(chat_id)
    if g and g["word"] == word:
        ctx.bot_data["speed"].pop(chat_id, None)
        try:
            await ctx.bot.send_message(chat_id, "⌛ الوقت خلص. محدش كتب الكلمة «%s»." % word)
        except Exception:
            pass

async def c_speed(update, ctx):
    chat = update.effective_chat
    if chat.type not in ("group", "supergroup"):
        return await reply(update, "اللعبة دي للجروبات بس 👥")
    st = ctx.bot_data.setdefault("speed", {})
    if chat.id in st:
        return await reply(update, "فيه جولة شغالة! اكتب الكلمة: «%s»" % st[chat.id]["word"])
    word = random.choice(SPEED_WORDS)
    st[chat.id] = {"word": word, "t": time.time()}
    await reply(update, "⚡ لعبة السرعة!\nأول واحد يكتب الكلمة دي بالظبط يكسب 10 نقاط:\n\n👉 %s\n\n(30 ثانية)" % word)
    asyncio.create_task(speed_timeout(ctx, chat.id, word))

async def pts_handler(update, ctx):
    """بيشتغل بعد باقي الأوامر: بيحسب نقطة الرسالة وإجابة لعبة السرعة."""
    msg, chat, u = update.message, update.effective_chat, update.effective_user
    if not msg or not msg.text or not u or u.is_bot or chat.type not in ("group", "supergroup"):
        return
    st = ctx.bot_data.get("speed", {})
    g = st.get(chat.id)
    if g and nar(msg.text.strip()) == nar(g["word"]):
        st.pop(chat.id, None)
        total, newrank = add_points(chat.id, u, 10)
        t = "🏁 %s كسب في %.1f ثانية! +10 نقاط (المجموع %d)" % (
            html.escape(u.first_name or "عضو"), time.time() - g["t"], total)
        if newrank:
            t += "\n🎉 رتبة جديدة: " + newrank
        pts_save(True)
        return await reply(update, t)
    if msg.text.startswith("/"):
        return
    d = pacc(chat.id, u)
    if time.time() - d["last"] < MSG_COOLDOWN:
        return
    d["last"] = time.time()
    total, newrank = add_points(chat.id, u, 1)
    if newrank:
        pts_save(True)
        await reply(update, "🎉 مبروك %s! بقيت %s (%d نقطة)" % (html.escape(u.first_name or "عضو"), newrank, total))

STAGE2_PHRASES = {}
def sreg(fn, *names):
    for n in names:
        STAGE2_PHRASES[nar(n)] = fn
sreg(c_mypoints, "نقاطي", "نقاط", "رتبتي", "مستواي", "نقاطه")
sreg(c_toppoints, "ترتيب النقاط", "متصدرين النقاط", "المتصدرين", "توب النقاط")
sreg(c_ranks, "الرتب", "رتب", "قائمة الرتب")
sreg(c_speed, "سرعة", "سرعه", "لعبة السرعة", "لعبة سرعة")
_S2_SORTED = sorted(STAGE2_PHRASES, key=lambda p: -len(p))

async def try_stage2(update, ctx):
    n = nar(update.message.text.strip().lstrip("/"))
    n = re.sub(r"@\w+", "", n, count=1).strip() if n.split() and "@" in n.split()[0] else n
    for p in _S2_SORTED:
        if n == p or (n.startswith(p + " ") and p in ("نقاطي", "رتبتي", "نقاط")):
            await STAGE2_PHRASES[p](update, ctx)
            return True
    return False

STRIP = "،,.!؟?:؛ \u200f\u200e"

async def router(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text or not update.effective_user:
        return
    text = msg.text.strip()
    if nar(text).startswith("لعبه البنك"):
        await c_bank(update, ctx)
        return
    if nar(text) in ("قائمه الاوامر",):
        await c_help(update, ctx)
        if update.effective_chat.type in ("group", "supergroup"):
            await reply(update, ADMIN_HELP)
        return
    if update.effective_chat.type in ("group", "supergroup"):
        try:
            if await try_admin(update, ctx):
                return
        except Exception as e:
            logging.exception("admin error")
            await reply(update, "حصل خطأ: " + str(e)[:150])
            return
    if update.effective_chat.type in ("group", "supergroup") and await try_stage2(update, ctx):
        return
    first = text.split()[0] if text.split() else ""
    cmd = first.strip(STRIP).lstrip("/").split("@")[0].lower()
    fn = COMMANDS.get(cmd)
    if fn:
        try:
            await fn(update, ctx)
        except Exception as e:
            logging.exception("command error")
            await reply(update, "حصل خطأ: " + str(e)[:150])
        return
    if ctx.user_data.get("await"):
        await handle_await(update, ctx, text)
        return
    if text.lstrip("-").isdigit() and len(text) < 10:
        await handle_number(update, ctx, int(text))
        return
    if len(text) == 1:
        await handle_letter(update, ctx, text)

async def on_member(update, ctx):
    """انضمام/مغادرة (بيوصل لو البوت مشرف)."""
    cm = update.chat_member
    if not cm or cm.chat.type not in ("group", "supergroup"):
        return
    m = MEMBERS.setdefault(str(cm.chat.id), {})
    u = cm.new_chat_member.user
    if u.is_bot:
        return
    if cm.new_chat_member.status in ("left", "kicked"):
        m.pop(str(u.id), None)
    else:
        m[str(u.id)] = u.first_name
    save(MEMBERS_FILE, MEMBERS)

async def on_error(update, ctx):
    logging.error("error: %s", ctx.error)

# ------------------------------------------------------------------ بوت التواصل (ثريد منفصل)
# بوت تاني بتوكن تاني: أي حد يكلمه، الرسالة توصلك وإنت ترد من البوت.
# التوكن بيتقرا من متغير البيئة CONTACT_BOT_TOKEN في الاستضافة. لو سيبته زي ما هو مش هيشتغل والبوت الأساسي يكمل عادي.
CONTACT_BOT_TOKEN = (os.environ.get("CONTACT_BOT_TOKEN") or "").strip()
CONTACT_OWNER_ID = int(os.environ.get("CONTACT_OWNER_ID", "7222040716"))
CONTACT_DB = "contact_users.json"

def contact_bot_run():
    import urllib.parse
    api = "https://api.telegram.org/bot%s/" % CONTACT_BOT_TOKEN
    owner = CONTACT_OWNER_ID
    db = load(CONTACT_DB)
    users = db.get("users", {})
    banned = set(db.get("banned", []))
    route = {}
    st = {"target": None}

    def persist():
        save(CONTACT_DB, {"users": users, "banned": list(banned)})

    def call(method, **p):
        data = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (dict, list)) else v
                                       for k, v in p.items()}).encode()
        try:
            with urllib.request.urlopen(api + method, data, timeout=70) as r:
                return json.load(r)
        except Exception as e:
            logging.warning("contact bot %s: %s", method, e)
            return {}

    def send(chat, text, **kw):
        return call("sendMessage", chat_id=chat, text=text, **kw)

    def name_of(u):
        n = ((u.get("first_name") or "") + " " + (u.get("last_name") or "")).strip()
        return n + (" @%s" % u["username"] if u.get("username") else "") + " (id %s)" % u["id"]

    def kb(uid):
        return {"inline_keyboard": [[{"text": "رد", "callback_data": "r:%s" % uid},
                                     {"text": "حظر", "callback_data": "b:%s" % uid}]]}

    def from_owner(m):
        t = m.get("text", "") or ""
        if t.startswith("/start") or t.startswith("/help"):
            send(owner, "بوت التواصل شغال. أي رسالة توصل هنا، دوس رد أو اعمل Reply عليها.\n/stats /unban <id> /cancel")
        elif t == "/stats":
            send(owner, "المستخدمين: %d  المحظورين: %d" % (len(users), len(banned)))
        elif t == "/cancel":
            st["target"] = None; send(owner, "تم الإلغاء.")
        elif t.startswith("/unban"):
            try:
                banned.discard(int(t.split()[1])); persist(); send(owner, "تم فك الحظر.")
            except Exception:
                send(owner, "الاستخدام: /unban <id>")
        else:
            uid = route.get((m.get("reply_to_message") or {}).get("message_id")) or st["target"]
            if not uid:
                return send(owner, "دوس زر رد تحت رسالة الأول، أو اعمل Reply عليها.")
            call("copyMessage", chat_id=uid, from_chat_id=owner, message_id=m["message_id"])
            send(owner, "اتبعتت.")

    def from_user(m):
        u = m["from"]; uid = u["id"]
        if uid in banned:
            return
        if str(uid) not in users:
            users[str(uid)] = {"name": name_of(u)}; persist()
            send(uid, "أهلا! ابعت رسالتك وهتوصل.")
        r = send(owner, "من %s:" % name_of(u), reply_markup=kb(uid))
        c = call("copyMessage", chat_id=owner, from_chat_id=uid, message_id=m["message_id"], reply_markup=kb(uid))
        for x in (r, c):
            mid = (x.get("result") or {}).get("message_id")
            if mid:
                route[mid] = uid

    def from_cb(q):
        if q["from"]["id"] != owner:
            return
        act, uid = q["data"].split(":"); uid = int(uid)
        if act == "r":
            st["target"] = uid
            send(owner, "بترد على %s. اكتب رسالتك (/cancel للإلغاء)." % (users.get(str(uid), {}).get("name", uid)))
        else:
            banned.add(uid); persist(); send(owner, "تم الحظر.")
        call("answerCallbackQuery", callback_query_id=q["id"])

    off = 0
    while True:
        try:
            res = call("getUpdates", offset=off, timeout=50, allowed_updates=["message", "callback_query"])
            for up in res.get("result", []):
                off = up["update_id"] + 1
                try:
                    if "callback_query" in up:
                        from_cb(up["callback_query"])
                    elif "message" in up and up["message"].get("chat", {}).get("type") == "private":
                        m = up["message"]
                        (from_owner if m["from"]["id"] == owner else from_user)(m)
                except Exception as e:
                    logging.warning("contact bot handler: %s", e)
            if not res:
                time.sleep(5)
        except Exception as e:
            logging.warning("contact bot loop: %s", e); time.sleep(5)

import urllib.parse

def contact_diag(text):
    """بيبعتلك سبب المشكلة على تليجرام من البوت الأساسي (مفيش لوجات في الاستضافة)."""
    try:
        data = urllib.parse.urlencode({"chat_id": CONTACT_OWNER_ID, "text": text}).encode()
        urllib.request.urlopen("https://api.telegram.org/bot%s/sendMessage" % os.environ.get("BOT_TOKEN", ""), data, timeout=20)
    except Exception as e:
        logging.warning("diag failed: %s", e)

def start_contact_bot():
    import urllib.parse
    if not CONTACT_BOT_TOKEN:
        print("بوت التواصل: مش متفعل (ضيف CONTACT_BOT_TOKEN في Environment variables)")
        contact_diag("بوت التواصل مش شغال: متغير CONTACT_BOT_TOKEN فاضي أو اسمه غلط في الاستضافة.")
        return
    if CONTACT_BOT_TOKEN == (os.environ.get("BOT_TOKEN") or "").strip():
        contact_diag("بوت التواصل مش شغال: CONTACT_BOT_TOKEN هو نفس BOT_TOKEN. لازم توكن بوت التواصل (MafiVIPBot) هو اللي في CONTACT_BOT_TOKEN.")
        return
    try:
        me = json.load(urllib.request.urlopen("https://api.telegram.org/bot%s/getMe" % CONTACT_BOT_TOKEN, timeout=20))
        uname = me["result"]["username"]
    except Exception as e:
        contact_diag("بوت التواصل مش شغال: التوكن في CONTACT_BOT_TOKEN مرفوض من تليجرام (%s). انسخه تاني من BotFather من غير مسافات." % type(e).__name__)
        return
    contact_diag("بوت التواصل شغال: @%s" % uname)
    import threading
    threading.Thread(target=contact_bot_run, daemon=True).start()
    print("بوت التواصل شغال")

# ------------------------------------------------------------------ تشغيل
def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit('اكتب الأول: export BOT_TOKEN="التوكن"')
    app = (Application.builder().token(token)
           .read_timeout(120).write_timeout(120).connect_timeout(30).pool_timeout(30).build())
    app.add_handler(MessageHandler(filters.ChatType.GROUPS, protect), group=-1)
    app.add_handler(MessageHandler(filters.TEXT, router), group=0)
    app.add_handler(MessageHandler(filters.ALL, track), group=1)
    app.add_handler(CallbackQueryHandler(cb_xo, pattern=r"^xo:"))
    app.add_handler(CallbackQueryHandler(cb_rps, pattern=r"^rps:"))
    app.add_handler(CallbackQueryHandler(cb_quiz, pattern=r"^qz:"))
    app.add_handler(CallbackQueryHandler(cb_settings, pattern=r"^st:"))
    app.add_handler(CallbackQueryHandler(cb_menu, pattern=r"^menu:"))
    app.add_handler(ChatMemberHandler(on_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT, pts_handler), group=2)
    app.add_error_handler(on_error)
    try:  # اختبار الكتابة مرة عند التشغيل
        save("_write_test.json", {"ok": 1})
        os.remove("_write_test.json")
    except Exception:
        STORAGE["ok"] = False
    print("البوت شغال... التخزين:", "شغال" if STORAGE["ok"] else "مش شغال")
    try:
        start_contact_bot()
    except Exception as e:
        logging.warning("contact bot start failed: %s", e)
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
