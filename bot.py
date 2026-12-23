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
    user = update.effective_user
    await update.message.reply_text(
        f"سلام {user.first_name}!\n\n"
        "به MAT SMART BOT خوش آمدی.\n"
        "برای دریافت لینک اختصاصی دعوت، /link را بزن.\n"
        "برای آمار دعوت‌ها، /stats را بزن."
    )


async def link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    row = db.execute(
        "SELECT invite_link FROM links WHERE user_id=?",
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
                "ساخت لینک ناموفق بود. لطفاً بعداً دوباره تلاش کن."
            )
            return

    await update.message.reply_text(
        f"لینک اختصاصی دعوت تو:\n{invite}"
    )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    count = db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id=?",
        (user_id,)
    ).fetchone()[0]

    await update.message.reply_text(
        f"تعداد اعضایی که با لینک تو آمده‌اند: {count}"
    )


async def referrals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    rows = db.execute(
        "SELECT first_name, username FROM members WHERE inviter_id=?",
        (user_id,)
    ).fetchall()

    if not rows:
        await update.message.reply_text("هنوز کسی با لینک تو عضو نشده.")
        return

    result = "افرادی که دعوت کرده‌ای:\n"
    for name, username in rows:
        result += f"\n{name} (@{username})" if username else f"\n{name}"

    await update.message.reply_text(result)


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("این دستور مخصوص مدیر است.")
        return

    rows = db.execute("""
        SELECT inviter_id, COUNT(*)
        FROM members
        WHERE inviter_id IS NOT NULL
        GROUP BY inviter_id
        ORDER BY COUNT(*) DESC
    """).fetchall()

    total = db.execute(
        "SELECT COUNT(*) FROM members"
    ).fetchone()[0]

    result = f"تعداد اعضای ثبت‌شده: {total}\n\nآمار دعوت‌ها:\n"

    for inviter, count in rows:
        result += f"\nشناسه {inviter}: {count} دعوت"

    await update.message.reply_text(result)


async def track_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    event = update.chat_member

    if event.chat.id != (
        await context.bot.get_chat(CHANNEL_ID)
    ).id:
        return

    old_status = event.old_chat_member.status
    new_status = event.new_chat_member.status

    was_member = old_status in ("member", "administrator", "creator")
    is_member = new_status in ("member", "administrator", "creator")

    if was_member or not is_member:
        return

    user = event.new_chat_member.user
    inviter_id = None

    if event.invite_link:
        row = db.execute(
            "SELECT user_id FROM links WHERE invite_link=?",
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

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
