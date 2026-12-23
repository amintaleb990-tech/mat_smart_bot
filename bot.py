
import os
import sys
import asyncio
import sqlite3
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.error import (
    BadRequest,
    Forbidden,
    RetryAfter,
    TelegramError,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ChatMemberHandler,
    ContextTypes,
)

# ---------------- CONFIG ----------------

TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN is not configured")

ADMIN_ID = int(os.environ["ADMIN_ID"])
CHANNEL_ID = os.getenv("CHANNEL_ID", "@smart_irani1405")
SUPPORT_USERNAME = "p_mat_smartworld"
DB_PATH = "referrals.db"

# ---------------- LOGGING ----------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# ---------------- DATABASE ----------------

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.execute("PRAGMA journal_mode=WAL")

db.execute("""
CREATE TABLE IF NOT EXISTS members (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    inviter_id INTEGER
)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS links (
    user_id INTEGER UNIQUE,
    invite_link TEXT UNIQUE
)
""")

db.commit()


def register_member(user):
    """Register a user who starts the bot."""
    db.execute("""
        INSERT INTO members (user_id, username, first_name)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            username = excluded.username,
            first_name = excluded.first_name
    """, (user.id, user.username, user.first_name))
    db.commit()


# ---------------- MAIN MENU ----------------

def main_menu():
    keyboard = [
        [
            InlineKeyboardButton(
                "🚀🔗 دریافت لینک دعوت اختصاصی",
                callback_data="get_link"
            )
        ],
        [
            InlineKeyboardButton(
                "📊🏆 آمار دعوت‌های من",
                callback_data="my_stats"
            ),
            InlineKeyboardButton(
                "👥📋 لیست دعوت‌شدگان من",
                callback_data="my_referrals"
            )
        ],
        [
            InlineKeyboardButton(
                "🎧💬 تماس با پشتیبانی",
                url=f"https://t.me/{SUPPORT_USERNAME}"
            )
        ],
    ]

    return InlineKeyboardMarkup(keyboard)


# ---------------- WELCOME ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_member(user)

    welcome_text = (
        "🚀 به MAT SMART WORLD خوش آمدید!\n\n"
        "✨ اینجا شروع یک تجربه متفاوت، "
        "هوشمندانه و هیجان‌انگیز است!\n\n"
        "🎯 با لینک دعوت اختصاصی خودتان، "
        "دوستانتان را به MAT SMART WORLD دعوت کنید "
        "و از جوایز و امتیازات ما بهره‌مند شوید! 🎁\n\n"
        "🔥 فرصت را از دست ندهید؛ همین حالا شروع کنید!\n\n"
        "💎 MAT SMART WORLD\n"
        "🌟 هوشمندانه دعوت کن، متفاوت بدرخش!"
    )

    await update.message.reply_text(
        welcome_text,
        reply_markup=main_menu()
    )


# ---------------- CREATE / GET INVITE LINK ----------------

async def send_invite_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    try:
        # First, look for the user's existing link.
        row = db.execute(
            "SELECT invite_link FROM links WHERE user_id = ?",
            (user.id,)
        ).fetchone()

        if row:
            link_url = row[0]

        else:
            # Create a new link only if the user has none.
            invite = await context.bot.create_chat_invite_link(
                chat_id=CHANNEL_ID,
                name=f"ref-{user.id}"
            )

            link_url = invite.invite_link

            # Update an existing record if present; otherwise insert.
            cursor = db.execute(
                "UPDATE links SET invite_link = ? WHERE user_id = ?",
                (link_url, user.id)
            )

            if cursor.rowcount == 0:
                db.execute(
                    "INSERT INTO links (user_id, invite_link) VALUES (?, ?)",
                    (user.id, link_url)
                )

            db.commit()

        text = (
            "🎉 لینک دعوت اختصاصی شما آماده است!\n\n"
            "🔗 لینک دعوت:\n"
            f"{link_url}\n\n"
            "📢 این لینک را برای دوستانتان ارسال کنید.\n"
            "با عضویت آن‌ها از طریق لینک شما، دعوتشان در سیستم ثبت می‌شود. 🌟"
        )

        if update.callback_query:
            await update.callback_query.message.reply_text(text)
        else:
            await update.message.reply_text(text)

    except Exception:
        logger.exception("Could not create or retrieve invite link")

        text = (
            "❌ دریافت لینک دعوت انجام نشد.\n\n"
            "لطفاً کمی بعد دوباره تلاش کنید."
        )

        if update.callback_query:
            await update.callback_query.message.reply_text(text)
        else:
            await update.message.reply_text(text)


async def link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_member(update.effective_user)
    await send_invite_link(update, context)


# ---------------- USER STATS ----------------

async def send_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    total = db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id = ?",
        (user.id,)
    ).fetchone()[0]

    text = (
        "📊 آمار دعوت‌های شما\n\n"
        f"👥 تعداد دعوت‌های موفق: {total} نفر\n\n"
        "💎 MAT SMART WORLD"
    )

    if update.callback_query:
        await update.callback_query.message.reply_text(text)
    else:
        await update.message.reply_text(text)


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_member(update.effective_user)
    await send_stats(update, context)


# ---------------- USER REFERRALS ----------------

async def send_referrals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    rows = db.execute(
        """
        SELECT first_name, username
        FROM members
        WHERE inviter_id = ?
        ORDER BY rowid DESC
        LIMIT 30
        """,
        (user.id,)
    ).fetchall()

    total = db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id = ?",
        (user.id,)
    ).fetchone()[0]

    if not rows:
        text = (
            "👥📋 لیست دعوت‌شدگان من\n\n"
            "هنوز کسی با لینک اختصاصی شما عضو نشده است.\n\n"
            "🚀 لینک دعوت خود را دریافت کنید و دوستانتان را دعوت کنید!"
        )
    else:
        text = "👥📋 لیست دعوت‌شدگان من\n\n"

        for index, row in enumerate(rows, start=1):
            first_name = row[0] or "کاربر"
            username = row[1]

            if username:
                text += f"{index}. {first_name} (@{username})\n"
            else:
                text += f"{index}. {first_name}\n"

        text += f"\n📊 تعداد کل دعوت‌های موفق: {total} نفر"

        if total > len(rows):
            text += "\n\nفقط ۳۰ نفر اول نمایش داده شده‌اند."

    if update.callback_query:
        await update.callback_query.message.reply_text(text)
    else:
        await update.message.reply_text(text)


async def referrals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_member(update.effective_user)
    await send_referrals(update, context)


# ---------------- BUTTON HANDLER ----------------

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query

    # An old callback may have expired. Do not let it crash the bot.
    try:
        await query.answer()
    except BadRequest:
        logger.warning("Expired or invalid callback query")

    if query.data == "get_link":
        await send_invite_link(update, context)

    elif query.data == "my_stats":
        await send_stats(update, context)

    elif query.data == "my_referrals":
        await send_referrals(update, context)


# ---------------- ADMIN PANEL ----------------

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(
            "⛔ شما اجازه دسترسی به پنل مدیریت را ندارید."
        )
        return

    total_members = db.execute(
        "SELECT COUNT(*) FROM members"
    ).fetchone()[0]

    total_links = db.execute(
        "SELECT COUNT(*) FROM links"
    ).fetchone()[0]

    total_referrals = db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id IS NOT NULL"
    ).fetchone()[0]

    text = (
        "👑 پنل مدیریت MAT SMART WORLD\n\n"
        f"👥 کل کاربران ثبت‌شده: {total_members}\n"
        f"🔗 تعداد لینک‌های اختصاصی: {total_links}\n"
        f"🎯 تعداد دعوت‌های موفق: {total_referrals}\n"
    )

    await update.message.reply_text(text)


# ---------------- BROADCAST ----------------

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(
            "⛔ فقط مدیر ربات اجازه ارسال پیام همگانی دارد."
        )
        return

    message = update.message.text.partition(" ")[2].strip()

    if not message:
        await update.message.reply_text(
            "📢 متن پیام را بعد از دستور بنویس.\n\n"
            "مثال:\n"
            "/broadcast سلام به اعضای MAT SMART WORLD 🚀"
        )
        return

    rows = db.execute(
        "SELECT user_id FROM members"
    ).fetchall()

    if not rows:
        await update.message.reply_text("هنوز کاربری در دیتابیس ثبت نشده است.")
        return

    await update.message.reply_text(
        f"📨 ارسال پیام به {len(rows)} کاربر شروع شد..."
    )

    success = 0
    failed = 0

    for row in rows:
        target_id = row[0]

        try:
            await context.bot.send_message(
                chat_id=target_id,
                text=message
            )
            success += 1

        except RetryAfter as error:
            await asyncio.sleep(error.retry_after + 1)

            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text=message
                )
                success += 1
            except TelegramError:
                failed += 1

        except (Forbidden, BadRequest):
            failed += 1

        except TelegramError:
            logger.exception("Broadcast failed for user %s", target_id)
            failed += 1

        await asyncio.sleep(0.05)

    await update.message.reply_text(
        "📢 ارسال همگانی پایان یافت!\n\n"
        f"✅ ارسال موفق: {success}\n"
        f"❌ ارسال ناموفق: {failed}"
    )


# ---------------- RESTART ----------------

async def restart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(
            "⛔ فقط مدیر ربات اجازه راه‌اندازی مجدد را دارد."
        )
        return

    await update.message.reply_text(
        "🔄 ربات MAT SMART WORLD در حال راه‌اندازی مجدد است..."
    )

    await asyncio.sleep(1)

    # Replace the current Python process with a fresh process.
    os.execv(sys.executable, [sys.executable] + sys.argv)


# ---------------- TRACK CHANNEL JOINS ----------------

async def track_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    event = update.chat_member

    if not event:
        return

    # Check configured channel.
    if CHANNEL_ID.startswith("@"):
        if (event.chat.username or "").lower() != CHANNEL_ID[1:].lower():
            return
    else:
        try:
            if event.chat.id != int(CHANNEL_ID):
                return
        except ValueError:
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

    # Identify the inviter from the invite link.
    if event.invite_link:
        row = db.execute(
            "SELECT user_id FROM links WHERE invite_link = ?",
            (event.invite_link.invite_link,)
        ).fetchone()

        if row and row[0] != user.id:
            inviter_id = row[0]

    try:
        db.execute("""
            INSERT INTO members
                (user_id, username, first_name, inviter_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                inviter_id = COALESCE(
                    members.inviter_id,
                    excluded.inviter_id
                )
        """, (
            user.id,
            user.username,
            user.first_name,
            inviter_id
        ))

        db.commit()

    except Exception:
        logger.exception("Could not save new member")


# ---------------- ERROR HANDLER ----------------

async def error_handler(update, context):
    logger.error(
        "An error occurred while processing an update",
        exc_info=context.error
    )


# ---------------- MAIN ----------------

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("link", link))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("referrals", referrals))
    app.add_handler(CommandHandler("admin", admin))

    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CommandHandler("restart", restart_command))

    app.add_handler(
        CallbackQueryHandler(button_handler)
    )

    app.add_handler(
        ChatMemberHandler(
            track_join,
            ChatMemberHandler.CHAT_MEMBER
        )
    )

    app.add_error_handler(error_handler)

    logger.info("MAT SMART WORLD bot is starting...")

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
