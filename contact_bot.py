"""Telegram contact bot (stdlib only). Anyone messages the bot -> owner gets the
message with sender info + a Reply button. Owner replies to the forwarded message
(or taps Reply then types). Env: BOT_TOKEN, OWNER_ID (numeric Telegram user id)."""
import json, os, time, urllib.request, urllib.parse

TOKEN = os.environ.get("BOT_TOKEN") or "PASTE_BOT_TOKEN_HERE"  # paste your token here if the host has no env vars
OWNER = int(os.environ.get("OWNER_ID", "7222040716"))
API = f"https://api.telegram.org/bot{TOKEN}/"
DB = os.environ.get("DB_PATH", "users.json")
users = json.load(open(DB)) if os.path.exists(DB) else {}  # id -> info
banned = set(users.pop("_banned", [])) if "_banned" in users else set()
route = {}      # owner-side message_id -> user id
target = None   # user id the owner is currently replying to


def save():
    d = dict(users); d["_banned"] = list(banned)
    json.dump(d, open(DB, "w"))


def call(method, **p):
    data = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in p.items()}).encode()
    try:
        with urllib.request.urlopen(API + method, data, timeout=60) as r:
            return json.load(r)
    except Exception as e:
        print("err", method, e); return {}


def send(chat, text, **kw):
    return call("sendMessage", chat_id=chat, text=text, **kw)


def name_of(u):
    n = (u.get("first_name", "") + " " + u.get("last_name", "")).strip()
    return n + (f" @{u['username']}" if u.get("username") else "") + f" (id {u['id']})"


def kb(uid):
    return {"inline_keyboard": [[{"text": "Reply", "callback_data": f"r:{uid}"},
                                 {"text": "Ban", "callback_data": f"b:{uid}"}]]}


def handle_owner(m):
    global target
    t = m.get("text", "")
    if t.startswith("/start") or t.startswith("/help"):
        send(OWNER, "Contact bot ready. Messages to this bot show up here. Reply to a message or tap Reply.\n/stats /unban <id> /cancel")
    elif t == "/stats":
        send(OWNER, f"Users: {len(users)}  Banned: {len(banned)}")
    elif t == "/cancel":
        target = None; send(OWNER, "Cancelled.")
    elif t.startswith("/unban"):
        try: banned.discard(int(t.split()[1])); save(); send(OWNER, "Unbanned.")
        except Exception: send(OWNER, "Usage: /unban <id>")
    else:
        uid = route.get(m.get("reply_to_message", {}).get("message_id")) or target
        if not uid:
            return send(OWNER, "Tap Reply under a message first, or reply to it.")
        call("copyMessage", chat_id=uid, from_chat_id=OWNER, message_id=m["message_id"])
        send(OWNER, "Sent.")


def handle_user(m):
    u = m["from"]; uid = u["id"]
    if uid in banned:
        return
    if str(uid) not in users:
        users[str(uid)] = {"name": name_of(u)}; save()
        send(uid, "Hi! Send your message and it will be delivered.")
    r = send(OWNER, f"From {name_of(u)}:", reply_markup=kb(uid))
    c = call("copyMessage", chat_id=OWNER, from_chat_id=uid, message_id=m["message_id"], reply_markup=kb(uid))
    for x in (r, c):
        mid = x.get("result", {}).get("message_id")
        if mid: route[mid] = uid


def handle_cb(q):
    global target
    if q["from"]["id"] != OWNER:
        return
    act, uid = q["data"].split(":"); uid = int(uid)
    if act == "r":
        target = uid; send(OWNER, f"Replying to {users.get(str(uid), {}).get('name', uid)}. Type your message (/cancel to stop).")
    else:
        banned.add(uid); save(); send(OWNER, "Banned.")
    call("answerCallbackQuery", callback_query_id=q["id"])


off = 0
while True:
    res = call("getUpdates", offset=off, timeout=50, allowed_updates=["message", "callback_query"])
    for up in res.get("result", []):
        off = up["update_id"] + 1
        if "callback_query" in up: handle_cb(up["callback_query"])
        elif "message" in up and up["message"].get("chat", {}).get("type") == "private":
            m = up["message"]
            (handle_owner if m["from"]["id"] == OWNER else handle_user)(m)
    if not res: time.sleep(3)
