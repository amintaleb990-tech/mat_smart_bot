
import os
import sqlite3
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ChatMemberHandler,
    ContextTypes,
)

TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])
CHANNEL_ID = os.getenv("CHANNEL_ID", "@smart_irani1405")

db = sqlite3.connect("referrals.db", check_same_thread=False)

db.execute("""
CREATE TABLE IF NOT EXISTS members (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    inviter_id INTEGER,
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS links (
    user_id INTEGER PRIMARY KEY,
    invite_link TEXT
)
""")
db.commit()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام! به MAT SMART BOT خوش آمدی.\n\n"
        "برای لینک دعوت اختصاصی: /link\n"
        "برای آمار دعوت‌ها: /stats\n"
        "برای دیدن دعوت‌شده‌ها: /referrals"
    )


async def link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    row = db.execute(
        "SELECT invite_link FROM links WHERE user_id = ?",
        (user.id,)
    ).fetchone()

    if row:
        invite = row[0]
    else:
        try:
            result = await context.bot.create_chat_invite_link(
                chat_id=CHANNEL_ID,
                name=f"ref-{user.id}"
            )
            invite = result.invite_link

            db.execute(
                "INSERT INTO links VALUES (?, ?)",
                (user.id, invite)
            )
            db.commit()

        except Exception:
            await update.message.reply_text(
                "ساخت لینک ناموفق بود. دسترسی ادمین ربات به کانال را بررسی کنید."
            )
            return

    await update.message.reply_text(
        f"لینک اختصاصی دعوت شما:\n{invite}"
    )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    count = db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id = ?",
        (user_id,)
    ).fetchone()[0]

    await update.message.reply_text(
        f"تعداد دعوت‌های ثبت‌شده شما: {count}"
    )


async def referrals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    rows = db.execute(
        "SELECT first_name, username FROM members WHERE inviter_id = ?",
        (user_id,)
    ).fetchall()

    if not rows:
        await update.message.reply_text("هنوز دعوتی برای شما ثبت نشده.")
        return

    result = "افرادی که با لینک شما آمده‌اند:\n"
    for name, username in rows:
        result += f"\n{name or 'بدون نام'}"
        if username:
            result += f" (@{username})"

    await update.message.reply_text(result)


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("این دستور مخصوص مدیر است.")
        return

    total = db.execute(
        "SELECT COUNT(*) FROM members"
    ).fetchone()[0]

    rows = db.execute("""
        SELECT inviter_id, COUNT(*)
        FROM members
        WHERE inviter_id IS NOT NULL
        GROUP BY inviter_id
        ORDER BY COUNT(*) DESC
    """).fetchall()

    result = f"تعداد اعضای ثبت‌شده: {total}\n\nآمار دعوت‌ها:\n"

    for inviter, count in rows:
        result += f"\nشناسه {inviter}: {count} دعوت"

    await update.message.reply_text(result)


async def track_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    event = update.chat_member

    channel = await context.bot.get_chat(CHANNEL_ID)
    if event.chat.id != channel.id:
        return

    old = event.old_chat_member
    new = event.new_chat_member

    was_member = (
        old.status in ("member", "administrator", "creator")
        or (old.status == "restricted" and old.is_member)
    )

    is_member = (
        new.status in ("member", "administrator", "creator")
        or (new.status == "restricted" and new.is_member)
    )

    if was_member or not is_member:
        return

    user = new.user
    inviter_id = None

    if event.invite_link:
        row = db.execute(
            "SELECT user_id FROM links WHERE invite_link = ?",
            (event.invite_link.invite_link,)
        ).fetchone()

        if row:
            inviter_id = row[0]

    db.execute("""
        INSERT OR IGNORE INTO members
        (user_id, username, first_name, inviter_id)
        VALUES (?, ?, ?, ?)
    """, (user.id, user.username, user.first_name, inviter_id))

    db.commit()


def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("link", link))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("referrals", referrals))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(
        ChatMemberHandler(track_join, ChatMemberHandler.CHAT_MEMBER)
    )

    base_url = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
    port = int(os.environ.get("PORT", 10000))

    app.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path="telegram",
        webhook_url=f"{base_url}/telegram",
        allowed_updates=Update.ALL_TYPES,
    )


if __name__ == "__main__":
    main()
