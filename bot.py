"""
D3MONAG Official Giveaway Bot
CPM / CPM2 Account Giveaways • Unique email:pass delivery • WebApp Support
"""
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

import asyncio
import os
import sqlite3
import json
import random
import re
import time
from typing import Optional

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    BotCommand, BotCommandScopeDefault, BotCommandScopeChat,
    WebAppInfo, MenuButtonWebApp
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, filters
)

# ──────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────
TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8972048112"))
CHANNEL = os.environ.get("CHANNEL", "@CPMFReeCarS90")
CHANNEL_LINK = os.environ.get("CHANNEL_LINK", "https://t.me/CPMFReeCarS90")
REQUIRED_GROUP = os.environ.get("REQUIRED_GROUP", "@TheRGXIMPIRE")
GROUP_LINK = os.environ.get("GROUP_LINK", "https://t.me/TheRGXIMPIRE")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").rstrip("/")
DB = "d3monag.db"
DEFAULT_DURATION = 3600          # 1 hour
DEFAULT_WINNERS = 5

# ──────────────────────────────────────────────
# DATABASE
# ──────────────────────────────────────────────
def connect_db():
    return sqlite3.connect(DB, check_same_thread=False)

def init_db():
    with connect_db() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS bot_members (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_seen INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS giveaways (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'CPM1',
                duration INTEGER NOT NULL,
                winner_count INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'DRAFT',
                created_at INTEGER NOT NULL,
                end_time INTEGER,
                post_message_id INTEGER,
                target_chat TEXT,
                created_by INTEGER
            );
            CREATE TABLE IF NOT EXISTS entries (
                giveaway_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT,
                entered_at INTEGER NOT NULL,
                PRIMARY KEY (giveaway_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS prize_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                giveaway_id INTEGER NOT NULL,
                account TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'AVAILABLE'
                    CHECK(status IN ('AVAILABLE','ASSIGNED')),
                assigned_user_id INTEGER,
                assigned_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS winners (
                giveaway_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT,
                account TEXT,
                delivery_status TEXT NOT NULL DEFAULT 'PENDING',
                selected_at INTEGER NOT NULL,
                PRIMARY KEY (giveaway_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS drop_inventory (
                drop_code TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'AVAILABLE'
                    CHECK(status IN ('AVAILABLE','CLAIMED')),
                claimed_user_id INTEGER,
                claimed_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS drop_claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                drop_code TEXT NOT NULL UNIQUE,
                claimed_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS drop_claim_usage (
                user_id INTEGER PRIMARY KEY,
                claimed_count INTEGER NOT NULL DEFAULT 0
            );
            INSERT OR IGNORE INTO settings(key, value) VALUES
                ('drop_vault_locked', '0'),
                ('drop_claim_limit', '1'),
                ('active_giveaway_id', '0');
        """)

def get_setting(key: str, default: str = "") -> str:
    with connect_db() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default

def set_setting(key: str, value):
    with connect_db() as con:
        con.execute(
            "INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)",
            (key, str(value))
        )

def record_member(user):
    if not user:
        return
    with connect_db() as con:
        con.execute(
            "INSERT OR IGNORE INTO bot_members(user_id, username, first_seen) VALUES (?,?,?)",
            (user.id, user.username or user.full_name, int(time.time()))
        )
        con.execute(
            "UPDATE bot_members SET username=? WHERE user_id=?",
            (user.username or user.full_name, user.id)
        )

# ──────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────
async def has_joined(bot, user_id: int) -> tuple[bool, Optional[str]]:
    for chat in (CHANNEL, REQUIRED_GROUP):
        try:
            member = await bot.get_chat_member(chat, user_id)
            if member.status not in ("member", "administrator", "creator"):
                return False, chat
        except Exception as e:
            print(f"Membership check failed for {chat}: {e}")
            return False, chat
    return True, None

async def send_private(context, user_id: int, text: str, reply_markup=None):
    return await context.bot.send_message(chat_id=user_id, text=text, reply_markup=reply_markup)

def demon_header(title: str = "") -> str:
    return (
        "⛧ 𝐃𝟑𝐌𝐎𝐍𝐀𝐆 ⛧\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        + (f"{title}\n━━━━━━━━━━━━━━━━━━━━\n\n" if title else "\n")
    )

# ──────────────────────────────────────────────
# KEYBOARDS
# ──────────────────────────────────────────────
def main_menu_kb(user_id: int = 0):
    buttons = []
    with connect_db() as con:
        active = con.execute(
            "SELECT id, title, category FROM giveaways "
            "WHERE status='ACTIVE' AND end_time > ? ORDER BY id DESC",
            (int(time.time()),)
        ).fetchall()

    for gid, title, cat in active:
        prefix = "💎 " if cat == "CPM2" else "🎁 "
        buttons.append([InlineKeyboardButton(
            f"{prefix}JOIN {title[:40].upper()}",
            callback_data=f"join:{gid}"
        )])

    buttons.append([InlineKeyboardButton("🎁 CLAIM FREE DROP", callback_data="claim_drop")])
    buttons.append([
        InlineKeyboardButton("📢 CHANNEL", url=CHANNEL_LINK),
        InlineKeyboardButton("👥 GROUP", url=GROUP_LINK),
    ])
    if WEBAPP_URL:
        buttons.append([InlineKeyboardButton(
            "🌐 OPEN WEBAPP",
            web_app=WebAppInfo(url=f"{WEBAPP_URL}/")
        )])
    if user_id == ADMIN_ID:
        buttons.append([InlineKeyboardButton("⚙️ ADMIN PANEL", callback_data="admin:panel")])
    return InlineKeyboardMarkup(buttons)

def join_gate_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 JOIN CHANNEL", url=CHANNEL_LINK)],
        [InlineKeyboardButton("👥 JOIN GROUP", url=GROUP_LINK)],
        [InlineKeyboardButton("✅ VERIFY JOIN", callback_data="verify_join")],
    ])

def admin_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ CREATE GIVEAWAY", callback_data="admin:create")],
        [InlineKeyboardButton("📋 ACTIVE GIVEAWAYS", callback_data="admin:list")],
        [InlineKeyboardButton("🛑 END GIVEAWAY", callback_data="admin:endlist")],
        [InlineKeyboardButton("📥 ADD PRIZES (email:pass)", callback_data="admin:addprizes")],
        [InlineKeyboardButton("📦 PRIZE STOCK", callback_data="admin:stock")],
        [InlineKeyboardButton("🎁 ADD FREE DROPS", callback_data="admin:adddrops")],
        [InlineKeyboardButton("🔒 TOGGLE DROP VAULT", callback_data="admin:toggledrop")],
        [InlineKeyboardButton("📊 STATS", callback_data="admin:stats")],
        [InlineKeyboardButton("🏆 LAST WINNERS", callback_data="admin:winners")],
        [InlineKeyboardButton("🔄 REFRESH", callback_data="admin:panel")],
    ])

# ──────────────────────────────────────────────
# START / MENU
# ──────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    user = update.effective_user
    if not msg or not user:
        return
    record_member(user)

    try:
        ok, missing = await has_joined(context.bot, user.id)
    except Exception as e:
        print("Join check error:", e)
        await msg.reply_text(
            "⚠️ Membership verification failed.\n"
            "Make sure the bot is admin in channel & group."
        )
        return

    if not ok:
        await msg.reply_text(
            demon_header("ACCESS DENIED")
            + "Join BOTH required places first.\n\n"
            "📢 Channel — announcements\n"
            "👥 Group — community\n\n"
            "After joining, tap VERIFY JOIN.",
            reply_markup=join_gate_kb()
        )
        return

    await send_main_menu(msg, user.id)

async def send_main_menu(message, user_id: int = 0):
    text = (
        demon_header("OFFICIAL REWARDS")
        + "🔥 Welcome to D3MONAG Giveaways\n\n"
        "Join active giveaways below.\n"
        "Winners receive unique email:pass accounts privately.\n\n"
        "⛧ Stay active • Stay connected ⛧"
    )
    await message.reply_text(text, reply_markup=main_menu_kb(user_id))

async def verify_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    record_member(q.from_user)
    try:
        ok, missing = await has_joined(context.bot, q.from_user.id)
    except Exception:
        await q.answer("Verification temporarily unavailable.", show_alert=True)
        return
    if not ok:
        await q.answer("Join both channel and group first.", show_alert=True)
        return
    await q.answer("✅ Verified!", show_alert=True)
    await q.message.reply_text(
        demon_header("ACCESS GRANTED")
        + "Membership confirmed.\nWelcome to D3MONAG."
    )
    await send_main_menu(q.message, q.from_user.id)

# ──────────────────────────────────────────────
# JOIN GIVEAWAY
# ──────────────────────────────────────────────
async def join_giveaway(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    await q.answer()
    try:
        gid = int(q.data.split(":")[1])
    except Exception:
        return

    user = q.from_user
    with connect_db() as con:
        row = con.execute(
            "SELECT title, status, end_time, category FROM giveaways WHERE id=?",
            (gid,)
        ).fetchone()
        if not row:
            await q.message.reply_text("Giveaway not found.")
            return
        title, status, end_time, category = row
        if status != "ACTIVE" or (end_time and end_time < int(time.time())):
            await q.message.reply_text("⏳ This giveaway has ended.")
            return

        # membership already checked at /start, but double-check optional
        con.execute(
            "INSERT OR IGNORE INTO entries(giveaway_id, user_id, username, entered_at) "
            "VALUES (?,?,?,?)",
            (gid, user.id, user.username or user.full_name, int(time.time()))
        )
        changes = con.execute("SELECT changes()").fetchone()[0]

    if changes:
        await q.message.reply_text(
            demon_header("ENTRY LOCKED")
            + f"✅ You entered: {title}\n"
            f"Category: {category}\n\n"
            "Good luck. Winners will be selected automatically."
        )
    else:
        await q.message.reply_text("You are already registered for this giveaway.")

# ──────────────────────────────────────────────
# FREE DROP CLAIM
# ──────────────────────────────────────────────
async def claim_drop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    await q.answer()
    user_id = q.from_user.id

    # Preflight DM
    try:
        await context.bot.send_message(
            user_id,
            "🔐 Private delivery ready. Your free drop will arrive here."
        )
    except Exception:
        await q.message.reply_text(
            "🔒 Open @your_bot in private and press Start first,\n"
            "then come back and claim again."
        )
        return

    if get_setting("drop_vault_locked", "0") == "1":
        await send_private(context, user_id, "🔒 Free drops are temporarily locked.")
        return

    limit = max(1, int(get_setting("drop_claim_limit", "1")))
    result = ""
    try:
        with connect_db() as con:
            con.execute("BEGIN IMMEDIATE")
            usage = con.execute(
                "SELECT claimed_count FROM drop_claim_usage WHERE user_id=?",
                (user_id,)
            ).fetchone()
            claimed = usage[0] if usage else 0
            if claimed >= limit:
                result = f"⚠️ Claim limit reached ({limit})."
            else:
                row = con.execute(
                    "SELECT drop_code FROM drop_inventory "
                    "WHERE status='AVAILABLE' ORDER BY rowid LIMIT 1"
                ).fetchone()
                if not row:
                    result = "🎉 No free accounts available right now."
                else:
                    code = row[0]
                    now = int(time.time())
                    con.execute(
                        "UPDATE drop_inventory SET status='CLAIMED', "
                        "claimed_user_id=?, claimed_at=? WHERE drop_code=? AND status='AVAILABLE'",
                        (user_id, now, code)
                    )
                    con.execute(
                        "INSERT INTO drop_claims(user_id, drop_code, claimed_at) VALUES (?,?,?)",
                        (user_id, code, now)
                    )
                    con.execute(
                        "INSERT INTO drop_claim_usage(user_id, claimed_count) VALUES (?,1) "
                        "ON CONFLICT(user_id) DO UPDATE SET claimed_count=claimed_count+1",
                        (user_id,)
                    )
                    result = (
                        demon_header("FREE DROP CLAIMED")
                        + f"🔐 Account:\n`{code}`\n\n"
                        "Keep it private. — D3MONAG"
                    )
    except Exception as e:
        print("Drop claim error:", e)
        result = "⚠️ Could not process claim. Try again later."

    try:
        await send_private(context, user_id, result)
        await q.message.reply_text("🔐 Result sent privately.")
    except Exception:
        await q.message.reply_text("Claim processed but DM failed. Open bot privately.")

# ──────────────────────────────────────────────
# ADMIN PANEL
# ──────────────────────────────────────────────
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    user = update.effective_user
    if user and user.id != ADMIN_ID:
        if q:
            await q.answer("Admin only.", show_alert=True)
        else:
            await update.message.reply_text("Admin only.")
        return

    text = (
        demon_header("ADMIN CONTROL")
        + "Create giveaways, add email:pass prizes,\n"
        "set duration & winners. One account = one winner."
    )
    if q:
        await q.answer()
        await q.message.reply_text(text, reply_markup=admin_kb())
    else:
        await update.message.reply_text(text, reply_markup=admin_kb())

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q or q.from_user.id != ADMIN_ID:
        if q:
            await q.answer("Admin only.", show_alert=True)
        return
    await q.answer()
    data = q.data or ""

    if data == "admin:panel":
        await admin_panel(update, context)
        return

    if data == "admin:create":
        context.user_data["admin_mode"] = "create_title"
        await q.message.reply_text(
            "➕ CREATE GIVEAWAY\n\n"
            "Send the giveaway title (e.g. CPM1 Weekend Drop):"
        )
        return

    if data == "admin:list":
        with connect_db() as con:
            rows = con.execute(
                "SELECT id, title, category, end_time, winner_count FROM giveaways "
                "WHERE status='ACTIVE' ORDER BY id DESC"
            ).fetchall()
        if not rows:
            await q.message.reply_text("No active giveaways.")
            return
        lines = ["📋 ACTIVE GIVEAWAYS\n"]
        for gid, title, cat, end, wc in rows:
            left = max(0, (end or 0) - int(time.time()))
            lines.append(f"#{gid} [{cat}] {title}\n  ⏳ {left//60}m left • 🏆 {wc} winners")
        await q.message.reply_text("\n".join(lines), reply_markup=admin_kb())
        return

    if data == "admin:endlist":
        with connect_db() as con:
            rows = con.execute(
                "SELECT id, title FROM giveaways WHERE status='ACTIVE' ORDER BY id DESC"
            ).fetchall()
        if not rows:
            await q.message.reply_text("No active giveaways to end.")
            return
        kb = [[InlineKeyboardButton(f"🛑 End #{gid} {title[:30]}", callback_data=f"admin:end:{gid}")]
              for gid, title in rows]
        kb.append([InlineKeyboardButton("⬅️ Back", callback_data="admin:panel")])
        await q.message.reply_text("Select giveaway to end now:", reply_markup=InlineKeyboardMarkup(kb))
        return

    if data.startswith("admin:end:"):
        gid = int(data.split(":")[2])
        await finish_giveaway(context, gid)
        await q.message.reply_text(f"✅ Giveaway #{gid} ended & winners processed.")
        return

    if data == "admin:addprizes":
        with connect_db() as con:
            rows = con.execute(
                "SELECT id, title FROM giveaways WHERE status IN ('ACTIVE','DRAFT') ORDER BY id DESC LIMIT 20"
            ).fetchall()
        if not rows:
            await q.message.reply_text("Create a giveaway first.")
            return
        kb = [[InlineKeyboardButton(f"#{gid} {title[:35]}", callback_data=f"admin:prizegid:{gid}")]
              for gid, title in rows]
        await q.message.reply_text("Select giveaway to add prizes (email:pass):", reply_markup=InlineKeyboardMarkup(kb))
        return

    if data.startswith("admin:prizegid:"):
        gid = int(data.split(":")[2])
        context.user_data["admin_mode"] = "add_prizes"
        context.user_data["prize_gid"] = gid
        await q.message.reply_text(
            f"📥 Send 1–200 accounts for giveaway #{gid}, one per line.\n"
            "Format:\nemail:password\nemail2:password2\n\n"
            "Duplicates are automatically skipped."
        )
        return

    if data == "admin:stock":
        with connect_db() as con:
            rows = con.execute(
                "SELECT g.id, g.title, "
                "SUM(CASE WHEN p.status='AVAILABLE' THEN 1 ELSE 0 END), "
                "SUM(CASE WHEN p.status='ASSIGNED' THEN 1 ELSE 0 END) "
                "FROM giveaways g LEFT JOIN prize_inventory p ON p.giveaway_id=g.id "
                "GROUP BY g.id ORDER BY g.id DESC LIMIT 15"
            ).fetchall()
        lines = ["📦 PRIZE STOCK\n"]
        for gid, title, avail, assigned in rows:
            lines.append(f"#{gid} {title[:30]}\n  Available: {avail or 0} | Assigned: {assigned or 0}")
        await q.message.reply_text("\n".join(lines) if len(lines) > 1 else "No stock yet.", reply_markup=admin_kb())
        return

    if data == "admin:adddrops":
        context.user_data["admin_mode"] = "add_drops"
        await q.message.reply_text(
            "📥 Send free drop accounts (email:pass), one per line (max 100)."
        )
        return

    if data == "admin:toggledrop":
        locked = get_setting("drop_vault_locked", "0") == "1"
        set_setting("drop_vault_locked", "0" if locked else "1")
        state = "UNLOCKED 🔓" if locked else "LOCKED 🔒"
        await q.message.reply_text(f"Drop vault is now {state}", reply_markup=admin_kb())
        return

    if data == "admin:stats":
        with connect_db() as con:
            members = con.execute("SELECT COUNT(*) FROM bot_members").fetchone()[0]
            active_g = con.execute("SELECT COUNT(*) FROM giveaways WHERE status='ACTIVE'").fetchone()[0]
            total_entries = con.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
            total_winners = con.execute("SELECT COUNT(*) FROM winners").fetchone()[0]
        await q.message.reply_text(
            demon_header("STATS")
            + f"🤖 Bot users: {members}\n"
            f"🎁 Active giveaways: {active_g}\n"
            f"📝 Total entries: {total_entries}\n"
            f"🏆 Total winners recorded: {total_winners}",
            reply_markup=admin_kb()
        )
        return

    if data == "admin:winners":
        with connect_db() as con:
            rows = con.execute(
                "SELECT w.giveaway_id, g.title, w.user_id, w.username, w.delivery_status "
                "FROM winners w JOIN giveaways g ON g.id=w.giveaway_id "
                "ORDER BY w.selected_at DESC LIMIT 30"
            ).fetchall()
        if not rows:
            await q.message.reply_text("No winners yet.")
            return
        lines = ["🏆 RECENT WINNERS\n"]
        for gid, title, uid, uname, status in rows:
            name = f"@{uname}" if uname else str(uid)
            lines.append(f"#{gid} {title[:20]} → {name} [{status}]")
        await q.message.reply_text("\n".join(lines), reply_markup=admin_kb())
        return

# ──────────────────────────────────────────────
# ADMIN TEXT INPUT
# ──────────────────────────────────────────────
async def admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or update.effective_user.id != ADMIN_ID:
        return
    if not update.message or not update.message.text:
        return

    mode = context.user_data.get("admin_mode")
    if not mode:
        return

    text = update.message.text.strip()

    # ── Create wizard ──
    if mode == "create_title":
        if not text or len(text) > 120:
            await update.message.reply_text("Title 1–120 chars.")
            return
        context.user_data["new_title"] = text
        context.user_data["admin_mode"] = "create_category"
        await update.message.reply_text(
            "Choose category:\nSend: CPM1  or  CPM2"
        )
        return

    if mode == "create_category":
        cat = text.upper().replace(" ", "")
        if cat not in ("CPM1", "CPM2"):
            await update.message.reply_text("Send exactly CPM1 or CPM2")
            return
        context.user_data["new_category"] = cat
        context.user_data["admin_mode"] = "create_duration"
        await update.message.reply_text(
            "Duration? Examples:\n30m\n1h\n2h\n6h\n1d"
        )
        return

    if mode == "create_duration":
        m = re.fullmatch(r"(\d+)\s*(m|min|h|hour|d|day)s?", text.lower())
        if not m:
            await update.message.reply_text("Use e.g. 30m / 1h / 2h / 1d")
            return
        n = int(m.group(1))
        unit = m.group(2)[0]
        seconds = n * (60 if unit == "m" else 3600 if unit == "h" else 86400)
        if not 60 <= seconds <= 7 * 86400:
            await update.message.reply_text("Duration must be 1 min – 7 days.")
            return
        context.user_data["new_duration"] = seconds
        context.user_data["admin_mode"] = "create_winners"
        await update.message.reply_text("How many winners? (1–50)")
        return

    if mode == "create_winners":
        try:
            wc = int(text)
            if not 1 <= wc <= 50:
                raise ValueError
        except ValueError:
            await update.message.reply_text("Enter 1–50")
            return
        context.user_data["new_winners"] = wc
        context.user_data["admin_mode"] = "create_confirm"

        title = context.user_data["new_title"]
        cat = context.user_data["new_category"]
        dur = context.user_data["new_duration"]
        await update.message.reply_text(
            f"Confirm create?\n\n"
            f"Title: {title}\n"
            f"Category: {cat}\n"
            f"Duration: {dur//60} minutes\n"
            f"Winners: {wc}\n\n"
            "Send YES to publish & start, or CANCEL"
        )
        return

    if mode == "create_confirm":
        if text.upper() not in ("YES", "Y"):
            context.user_data.clear()
            await update.message.reply_text("Cancelled.", reply_markup=admin_kb())
            return

        title = context.user_data["new_title"]
        cat = context.user_data["new_category"]
        duration = context.user_data["new_duration"]
        wc = context.user_data["new_winners"]
        now = int(time.time())
        end = now + duration

        with connect_db() as con:
            cur = con.execute(
                "INSERT INTO giveaways(title, category, duration, winner_count, "
                "status, created_at, end_time, target_chat, created_by) "
                "VALUES (?,?,?,?,'ACTIVE',?,?,?,?)",
                (title, cat, duration, wc, now, end, CHANNEL, ADMIN_ID)
            )
            gid = cur.lastrowid

        # Announce
        post_text = (
            demon_header(f"{cat} GIVEAWAY")
            + f"🔥 {title}\n\n"
            f"🏆 Winners: {wc}\n"
            f"⏳ Duration: {duration//60} minutes\n\n"
            "Tap the button below to enter.\n"
            "Winners receive unique email:pass accounts via DM."
        )
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("🔐 ENTER GIVEAWAY", callback_data=f"join:{gid}")
        ]])
        try:
            post = await context.bot.send_message(CHANNEL, post_text, reply_markup=kb)
            with connect_db() as con:
                con.execute(
                    "UPDATE giveaways SET post_message_id=? WHERE id=?",
                    (post.message_id, gid)
                )
        except Exception as e:
            print("Announce failed:", e)
            await update.message.reply_text(f"Giveaway #{gid} created but channel post failed: {e}")
        else:
            await update.message.reply_text(
                f"✅ Giveaway #{gid} LIVE!\n"
                f"Add prizes now with Admin → Add Prizes.",
                reply_markup=admin_kb()
            )

        # Schedule end
        context.job_queue.run_once(
            lambda ctx: asyncio.create_task(finish_giveaway(ctx, gid)),
            when=duration,
            name=f"end_{gid}",
            data={"gid": gid}
        )
        context.user_data.clear()
        return

    # ── Add prizes ──
    if mode == "add_prizes":
        gid = context.user_data.get("prize_gid")
        if not gid:
            context.user_data.clear()
            return
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines or len(lines) > 200:
            await update.message.reply_text("Send 1–200 lines of email:pass")
            return
        added = skipped = 0
        with connect_db() as con:
            con.execute("BEGIN IMMEDIATE")
            for line in lines:
                try:
                    con.execute(
                        "INSERT INTO prize_inventory(giveaway_id, account, status) "
                        "VALUES (?,?, 'AVAILABLE')",
                        (gid, line)
                    )
                    added += 1
                except sqlite3.IntegrityError:
                    skipped += 1
        context.user_data.clear()
        await update.message.reply_text(
            f"✅ Added {added} unique accounts to #{gid}\n"
            f"Skipped duplicates: {skipped}",
            reply_markup=admin_kb()
        )
        return

    # ── Add free drops ──
    if mode == "add_drops":
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines or len(lines) > 100:
            await update.message.reply_text("Send 1–100 lines")
            return
        added = skipped = 0
        with connect_db() as con:
            con.execute("BEGIN IMMEDIATE")
            for line in lines:
                try:
                    con.execute(
                        "INSERT INTO drop_inventory(drop_code, status) VALUES (?,'AVAILABLE')",
                        (line,)
                    )
                    added += 1
                except sqlite3.IntegrityError:
                    skipped += 1
        context.user_data.clear()
        await update.message.reply_text(
            f"✅ Added {added} free drops\nSkipped: {skipped}",
            reply_markup=admin_kb()
        )
        return

# ──────────────────────────────────────────────
# FINISH GIVEAWAY + DELIVER
# ──────────────────────────────────────────────
async def finish_giveaway(context: ContextTypes.DEFAULT_TYPE, gid: int = None):
    if gid is None and context.job and context.job.data:
        gid = context.job.data.get("gid")
    if not gid:
        return

    with connect_db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT title, winner_count, status, target_chat FROM giveaways WHERE id=?",
            (gid,)
        ).fetchone()
        if not row or row[2] != "ACTIVE":
            return
        title, winner_count, _, target = row
        con.execute("UPDATE giveaways SET status='ENDED' WHERE id=? AND status='ACTIVE'", (gid,))

        entrants = con.execute(
            "SELECT user_id, username FROM entries WHERE giveaway_id=?",
            (gid,)
        ).fetchall()

        # Prefer users who never won before (optional fairness)
        winners = []
        if entrants:
            sample_size = min(winner_count, len(entrants))
            winners = random.SystemRandom().sample(entrants, sample_size)

        assigned = []
        for uid, uname in winners:
            prize = con.execute(
                "SELECT id, account FROM prize_inventory "
                "WHERE giveaway_id=? AND status='AVAILABLE' ORDER BY id LIMIT 1",
                (gid,)
            ).fetchone()
            account = None
            if prize:
                account = prize[1]
                con.execute(
                    "UPDATE prize_inventory SET status='ASSIGNED', assigned_user_id=?, assigned_at=? "
                    "WHERE id=? AND status='AVAILABLE'",
                    (uid, int(time.time()), prize[0])
                )
            con.execute(
                "INSERT OR IGNORE INTO winners(giveaway_id, user_id, username, account, delivery_status, selected_at) "
                "VALUES (?,?,?,?,?,?)",
                (gid, uid, uname, account, "PENDING", int(time.time()))
            )
            assigned.append((uid, uname, account))

    # Announce winners (no accounts public)
    if not assigned:
        announce = f"🏁 {title} ended.\nNo valid entries."
    else:
        lines = [f"🏆 D3MONAG WINNERS — {title}\n"]
        for i, (uid, uname, _) in enumerate(assigned, 1):
            name = f"@{uname}" if uname else f"ID:{uid}"
            lines.append(f"{i}. {name}")
        lines.append(f"\nTotal: {len(assigned)} winners")
        lines.append("Accounts sent privately via DM.")
        announce = "\n".join(lines)

    try:
        await context.bot.send_message(target or CHANNEL, announce)
    except Exception as e:
        print("Winner announce failed:", e)

    # DM each winner their unique account
    for uid, uname, account in assigned:
        if not account:
            continue
        try:
            await context.bot.send_message(
                uid,
                demon_header("YOU WON")
                + f"Congratulations!\n\n"
                f"🎁 Prize Account:\n`{account}`\n\n"
                "Keep this private. — D3MONAG"
            )
            with connect_db() as con:
                con.execute(
                    "UPDATE winners SET delivery_status='DELIVERED' "
                    "WHERE giveaway_id=? AND user_id=?",
                    (gid, uid)
                )
        except Exception as e:
            print(f"DM failed for {uid}: {e}")
            with connect_db() as con:
                con.execute(
                    "UPDATE winners SET delivery_status='FAILED' "
                    "WHERE giveaway_id=? AND user_id=?",
                    (gid, uid)
                )

    try:
        await context.bot.send_message(
            ADMIN_ID,
            f"Giveaway #{gid} ({title}) finished.\n"
            f"Entries: {len(entrants)} | Winners: {len(assigned)}"
        )
    except Exception:
        pass

# ──────────────────────────────────────────────
# RESTORE TIMERS ON RESTART
# ──────────────────────────────────────────────
async def restore(application: Application):
    init_db()
    await application.bot.set_my_commands([
        BotCommand("start", "Start / Main menu"),
        BotCommand("accounts", "View my won accounts"),
    ], scope=BotCommandScopeDefault())
    await application.bot.set_my_commands([
        BotCommand("start", "Start"),
        BotCommand("admin", "Admin panel"),
        BotCommand("accounts", "My accounts"),
    ], scope=BotCommandScopeChat(chat_id=ADMIN_ID))

    with connect_db() as con:
        rows = con.execute(
            "SELECT id, end_time FROM giveaways WHERE status='ACTIVE'"
        ).fetchall()
    for gid, end_time in rows:
        remaining = max(0, (end_time or 0) - int(time.time()))
        application.job_queue.run_once(
            lambda ctx, g=gid: asyncio.create_task(finish_giveaway(ctx, g)),
            when=remaining,
            name=f"end_{gid}",
            data={"gid": gid}
        )

# ──────────────────────────────────────────────
# /accounts
# ──────────────────────────────────────────────
async def accounts_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or not update.message:
        return
    with connect_db() as con:
        rows = con.execute(
            "SELECT account, delivery_status FROM winners WHERE user_id=? AND account IS NOT NULL",
            (user.id,)
        ).fetchall()
        drops = con.execute(
            "SELECT drop_code FROM drop_claims WHERE user_id=? ORDER BY id",
            (user.id,)
        ).fetchall()

    lines = [demon_header("MY ACCOUNTS")]
    if rows:
        lines.append("🏆 Giveaway Wins:")
        for i, (acc, status) in enumerate(rows, 1):
            lines.append(f"{i}. `{acc}`  [{status}]")
    if drops:
        lines.append("\n🎁 Free Drops:")
        for i, (code,) in enumerate(drops, 1):
            lines.append(f"{i}. `{code}`")
    if not rows and not drops:
        lines.append("No accounts linked to your ID yet.")

    try:
        await context.bot.send_message(user.id, "\n".join(lines))
        if update.effective_chat.type != "private":
            await update.message.reply_text("🔒 Sent privately.")
    except Exception:
        await update.message.reply_text(
            "Open the bot in private chat and press Start, then /accounts again."
        )

# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────
def main():
    init_db()
    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(restore)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("accounts", accounts_cmd))
    app.add_handler(CallbackQueryHandler(verify_join, pattern="^verify_join$"))
    app.add_handler(CallbackQueryHandler(join_giveaway, pattern="^join:"))
    app.add_handler(CallbackQueryHandler(claim_drop, pattern="^claim_drop$"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern="^admin:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_text))

    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    print("⛧ D3MONAG Giveaway Bot starting...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
