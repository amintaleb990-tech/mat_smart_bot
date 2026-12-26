
import os
import sys
import asyncio
import sqlite3
import logging
from urllib.parse import quote

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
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
    MessageHandler,
    ContextTypes,
    filters,
)

# ==================================================
# CONFIG
# ==================================================

TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN is not configured")

ADMIN_ID = int(os.environ["ADMIN_ID"])
CHANNEL_ID = os.getenv("CHANNEL_ID", "@smart_irani1405")

SUPPORT_USERNAME = "p_mat_smartworld"
CHANNEL_POST_URL = "https://t.me/smart_irani1405/184"

DB_PATH = "referrals.db"
REWARD_TARGET = 50
REWARD_AMOUNT = 1

# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# ==================================================
# DATABASE
# ==================================================

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA foreign_keys=ON")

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

# Migration for existing databases
member_columns = {
    row[1] for row in db.execute("PRAGMA table_info(members)").fetchall()
}

if "pending_inviter_id" not in member_columns:
    db.execute(
        "ALTER TABLE members ADD COLUMN pending_inviter_id INTEGER"
    )

if "ever_joined" not in member_columns:
    db.execute(
        "ALTER TABLE members ADD COLUMN ever_joined INTEGER DEFAULT 0"
    )

db.execute("""
CREATE TABLE IF NOT EXISTS reward_claims (
    user_id INTEGER PRIMARY KEY,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

db.commit()


def register_member(user):
    db.execute("""
        INSERT INTO members (
            user_id, username, first_name
        )
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            username = excluded.username,
            first_name = excluded.first_name
    """, (user.id, user.username, user.first_name))

    db.commit()


def get_referral_count(user_id):
    return db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id = ?",
        (user_id,)
    ).fetchone()[0]


def get_total_members():
    return db.execute(
        "SELECT COUNT(*) FROM members"
    ).fetchone()[0]


# ==================================================
# KEYBOARDS
# ==================================================

def main_menu(user_id):
    keyboard = [
        [
            "👥 لیست دعوت‌شدگان من",
            "🔗 دریافت لینک دعوت",
        ],
        [
            "📊 آمار دعوت‌های من",
            "🎁 جوایز من",
        ],
        [
            "💬 تماس با پشتیبانی",
        ],
    ]

    if user_id == ADMIN_ID:
        keyboard.append(["👑 پنل مدیریت"])

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
        is_persistent=True,
    )


def admin_menu():
    keyboard = [
        [
            "📢 ارسال پیام همگانی",
            "👥 تعداد اعضای ربات",
        ],
        [
            "📊 آمار دعوت کاربران",
            "🔍 جزئیات دعوت‌ها",
        ],
        [
            "🔙 منوی اصلی",
        ],
    ]

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
        is_persistent=True,
    )


# ==================================================
# CHANNEL MEMBERSHIP
# ==================================================

async def check_channel_membership(bot, user_id):
    """
    Returns:
        True  = user is already a member
        False = user is not a member
        None  = membership could not be checked
    """
    try:
        member = await bot.get_chat_member(
            chat_id=CHANNEL_ID,
            user_id=user_id,
        )

        return (
            member.status in ("member", "administrator", "creator")
            or (
                member.status == "restricted"
                and getattr(member, "is_member", False)
            )
        )

    except TelegramError:
        logger.exception(
            "Could not check channel membership for %s",
            user_id
        )
        return None


# ==================================================
# WELCOME / START
# ==================================================

WELCOME_TEXT = """
👑 سلام رفیق! به دنیای MAT SMART WORLD خوش اومدی! 💎

🧠 یه پیشنهاد متفاوت برات دارم...

قبل از هر چیزی، فقط چند دقیقه برای خودت و یادگیریت وقت بذار!

🎧 قراره به چند ویس کوتاه و جذاب، حدوداً یک‌دقیقه‌ای گوش بدی؛ ویس‌هایی که می‌تونن دیدت رو نسبت به دنیای ارزهای دیجیتال تغییر بدن.

💠 قراره با یک پروژه متفاوت آشنا بشی:

🔥 اولین ارز دیجیتال غیرکاهشی تاریخ!

📊 اما جذابیت ماجرا فقط آشنایی با یک پروژه نیست!

قراره نکاتی یاد بگیری که در بررسی پروژه‌ها و ارزهای دیجیتال مختلف بهت کمک می‌کنن مثل یک فرد آگاه و حرفه‌ای، دقیق‌تر تحقیق و ارزیابی کنی.

🎯 پیشنهاد من بهت خیلی ساده‌ست:

⏳ چند دقیقه زمان بذار...
🎧 ویس‌ها رو با دقت گوش کن...
🧠 اول یاد بگیر، بعد تصمیم بگیر!

━━━━━━━━━━━━━━━━

🔥 خب رفیق، آماده‌ای؟

فقط چند دقیقه با من همراه شو...

اولین ویس رو پخش کن و قدم‌به‌قدم وارد دنیایی شو که شاید تا امروز از زاویه متفاوتی بهش نگاه نکرده باشی! 🎧💎

🚀 از همین‌جا شروع کن؛ اولین قدم برای شناختن، فقط یک دقیقه زمان می‌بره!

━━━━━━━━━━━━━━━━

💎 MAT SMART WORLD
👑
"""


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    register_member(user)

    # Check whether this user has already joined the channel.
    membership = await check_channel_membership(
        context.bot,
        user.id
    )

    if membership is True:
        db.execute(
            "UPDATE members SET ever_joined = 1 WHERE user_id = ?",
            (user.id,)
        )
        db.commit()

    # Process referral deep link: /start ref_123456
    if context.args:
        argument = context.args[0]

        if argument.startswith("ref_"):
            try:
                inviter_id = int(argument.replace("ref_", "", 1))

                if inviter_id != user.id:
                    inviter_exists = db.execute(
                        "SELECT user_id FROM members WHERE user_id = ?",
                        (inviter_id,)
                    ).fetchone()

                    current = db.execute("""
                        SELECT inviter_id, pending_inviter_id, ever_joined
                        FROM members
                        WHERE user_id = ?
                    """, (user.id,)).fetchone()

                    if (
                        inviter_exists
                        and current
                        and current[0] is None
                        and current[1] is None
                        and not current[2]
                        and membership is False
                    ):
                        db.execute("""
                            UPDATE members
                            SET pending_inviter_id = ?
                            WHERE user_id = ?
                        """, (inviter_id, user.id))

                        db.commit()

            except (ValueError, TypeError):
                logger.warning("Invalid referral start parameter")

    training_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🚀 شروع آموزش",
                callback_data="start_training"
            )
        ]
    ])

    await update.message.reply_text(
        WELCOME_TEXT,
        reply_markup=main_menu(user.id),
    )

    await update.message.reply_text(
        "👇 برای ورود به کانال و شروع مسیر آموزشی روی دکمه زیر بزن:",
        reply_markup=training_keyboard,
    )


# ==================================================
# CHANNEL INVITE LINKS
# ==================================================

async def get_or_create_channel_invite(bot, inviter_id):
    row = db.execute(
        "SELECT invite_link FROM links WHERE user_id = ?",
        (inviter_id,)
    ).fetchone()

    if row:
        return row[0]

    invite = await bot.create_chat_invite_link(
        chat_id=CHANNEL_ID,
        name=f"ref-{inviter_id}",
    )

    link_url = invite.invite_link

    db.execute("""
        INSERT INTO links (user_id, invite_link)
        VALUES (?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            invite_link = excluded.invite_link
    """, (inviter_id, link_url))

    db.commit()

    return link_url


# ==================================================
# START TRAINING
# ==================================================

async def start_training(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user = query.from_user

    row = db.execute("""
        SELECT pending_inviter_id, inviter_id, ever_joined
        FROM members
        WHERE user_id = ?
    """, (user.id,)).fetchone()

    pending_inviter = row[0] if row else None

    membership = await check_channel_membership(
        context.bot,
        user.id
    )

    if membership is True:
        db.execute(
            "UPDATE members SET ever_joined = 1 WHERE user_id = ?",
            (user.id,)
        )
        db.commit()

        await query.message.reply_text(
            "✅ شما از قبل عضو کانال هستید!\n\n"
            "برای شروع آموزش از اولین پیام کانال استفاده کنید:",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "🎧 مشاهده اولین پیام کانال",
                        url=CHANNEL_POST_URL,
                    )
                ]
            ])
        )
        return

    if pending_inviter:
        try:
            invite_url = await get_or_create_channel_invite(
                context.bot,
                pending_inviter
            )

        except TelegramError:
            logger.exception("Could not create inviter channel link")

            await query.message.reply_text(
                "❌ ساخت لینک عضویت انجام نشد!\n\n"
                "لطفاً مطمئن شوید ربات در کانال ادمین است "
                "و اجازه ساخت لینک دعوت دارد."
            )
            return

    else:
        invite_url = "https://t.me/smart_irani1405"

    await query.message.reply_text(
        "🚀 برای شروع آموزش، ابتدا عضو کانال MAT SMART WORLD شو.\n\n"
        "🎧 بعد از عضویت، لینک اولین پیام آموزشی به‌صورت خودکار برایت ارسال می‌شود.",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "💎 عضویت در کانال",
                    url=invite_url,
                )
            ]
        ])
    )


# ==================================================
# PERSONAL REFERRAL LINK
# ==================================================

async def send_invite_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    try:
        bot_info = await context.bot.get_me()
        bot_username = bot_info.username

        referral_url = (
            f"https://t.me/{bot_username}?start=ref_{user.id}"
        )

        promotional_text = (
            "😍🚀 ببین من چه چیزی پیدا کردم!\n\n"
            "من اتفاقی با کانال MAT SMART WORLD آشنا شدم "
            "و واقعاً فکر نمی‌کردم توی کمتر از یک ساعت "
            "این‌همه چیز درباره دنیای ارز دیجیتال یاد بگیرم! 🤯💎\n\n"
            "با چندتا ویس و کلیپ کوتاه و خیلی ساده فهمیدم:\n"
            "🔥 بلاکچین اصلاً چیه؟\n"
            "💰 ارزهای دیجیتال چطور کار می‌کنن؟\n"
            "🧠 قرارداد هوشمند یعنی چی؟\n"
            "📊 چطور فرصت‌های این بازار رو بررسی کنیم؟\n\n"
            "تازه کلی نکته و پیشنهاد جذاب هم یاد گرفتم "
            "که قبلاً حتی اسمشون رو نشنیده بودم! 😍\n\n"
            "گفتم تو هم از دستش ندی، بیا یه نگاهی بنداز؛ "
            "ضرر نداره یه چیز جدید یاد بگیری! ❤️👇"
        )

        share_url = (
            "https://t.me/share/url?"
            f"url={quote(referral_url)}"
            f"&text={quote(promotional_text)}"
        )

        text = (
            "🎉 لینک دعوت اختصاصی شما آماده است!\n\n"
            f"🔗 {referral_url}\n\n"
            "📢 این لینک را برای دوستانتان ارسال کنید.\n"
            "وقتی دوستتان از طریق این لینک وارد ربات شود "
            "و سپس از لینک اختصاصی شما عضو کانال شود، "
            "دعوت او برای شما ثبت خواهد شد.\n\n"
            "🎁 با ۵۰ دعوت موفق، یک دلار جایزه دریافت می‌کنید!"
        )

        await update.effective_message.reply_text(
            text,
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "📤 اشتراک‌گذاری لینک دعوت",
                        url=share_url,
                    )
                ]
            ])
        )

    except TelegramError:
        logger.exception("Could not generate referral link")

        await update.effective_message.reply_text(
            "❌ دریافت لینک دعوت انجام نشد.\n\n"
            "لطفاً کمی بعد دوباره تلاش کنید."
        )


# ==================================================
# USER STATS
# ==================================================

async def send_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    total = get_referral_count(user.id)

    remaining = max(0, REWARD_TARGET - total)

    text = (
        "📊 آمار دعوت‌های شما\n\n"
        f"👥 تعداد دعوت‌های موفق: {total} نفر\n"
        f"🎯 هدف دریافت جایزه: {REWARD_TARGET} نفر\n"
        f"📌 تعداد باقی‌مانده: {remaining} نفر\n\n"
    )

    if total >= REWARD_TARGET:
        text += "🎉 تبریک! شما به حد نصاب جایزه رسیده‌اید.\n"

    text += "\n💎 MAT SMART WORLD"

    await update.effective_message.reply_text(text)


# ==================================================
# USER REFERRALS
# ==================================================

async def send_referrals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    rows = db.execute("""
        SELECT user_id, first_name, username
        FROM members
        WHERE inviter_id = ?
        ORDER BY rowid DESC
        LIMIT 50
    """, (user.id,)).fetchall()

    total = get_referral_count(user.id)

    if not rows:
        text = (
            "👥📋 لیست دعوت‌شدگان من\n\n"
            "هنوز کسی با لینک اختصاصی شما عضو کانال نشده است."
        )

    else:
        text = "👥📋 لیست دعوت‌شدگان شما\n\n"

        for index, row in enumerate(rows, start=1):
            user_id, first_name, username = row

            name = first_name or "کاربر"

            if username:
                text += f"{index}. {name} (@{username})\n"
            else:
                text += f"{index}. {name}\n"

        text += f"\n📊 تعداد کل دعوت‌های موفق: {total} نفر"

        if total > len(rows):
            text += "\nفقط ۵۰ نفر اول نمایش داده شده‌اند."

    await update.effective_message.reply_text(text)


# ==================================================
# REWARDS
# ==================================================

async def rewards(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    total = get_referral_count(user.id)
    remaining = max(0, REWARD_TARGET - total)

    claim = db.execute(
        "SELECT status FROM reward_claims WHERE user_id = ?",
        (user.id,)
    ).fetchone()

    text = (
        "🎁 جوایز MAT SMART WORLD\n\n"
        "🏆 جایزه شما برای دعوت ۵۰ نفر:\n"
        "💵 یک دلار\n\n"
        f"👥 دعوت‌های موفق شما: {total} از {REWARD_TARGET}\n"
        f"📌 تعداد باقی‌مانده: {remaining}\n\n"
    )

    if total < REWARD_TARGET:
        text += (
            f"🔥 فقط {remaining} دعوت موفق دیگر نیاز دارید "
            "تا واجد شرایط دریافت جایزه شوید."
        )

    elif claim and claim[0] == "pending":
        text += (
            "✅ درخواست جایزه شما قبلاً ثبت شده است.\n\n"
            "برای پیگیری پرداخت، با پشتیبانی در ارتباط باشید."
        )

    elif claim and claim[0] == "paid":
        text += "🎉 جایزه شما قبلاً پرداخت شده است."

    else:
        db.execute("""
            INSERT OR IGNORE INTO reward_claims (user_id, status)
            VALUES (?, 'pending')
        """, (user.id,))
        db.commit()

        text += (
            "🎉 تبریک! شما واجد شرایط دریافت جایزه هستید.\n\n"
            "برای دریافت یک دلار، آدرس کیف پول خود را "
            "برای پشتیبانی ارسال کنید."
        )

    await update.effective_message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "💬 ارسال آدرس کیف پول به پشتیبانی",
                    url=f"https://t.me/{SUPPORT_USERNAME}",
                )
            ]
        ])
    )


# ==================================================
# ADMIN PANEL
# ==================================================

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.effective_message.reply_text(
            "⛔ شما اجازه دسترسی به پنل مدیریت را ندارید."
        )
        return

    await update.effective_message.reply_text(
        "👑 پنل مدیریت MAT SMART WORLD\n\n"
        "یکی از گزینه‌های زیر را انتخاب کنید:",
        reply_markup=admin_menu(),
    )


async def admin_member_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    total = get_total_members()

    joined = db.execute(
        "SELECT COUNT(*) FROM members WHERE ever_joined = 1"
    ).fetchone()[0]

    referrals_total = db.execute(
        "SELECT COUNT(*) FROM members WHERE inviter_id IS NOT NULL"
    ).fetchone()[0]

    await update.effective_message.reply_text(
        "👑 آمار کلی ربات\n\n"
        f"👥 کل کاربران ثبت‌شده در ربات: {total}\n"
        f"💎 اعضای ثبت‌شده کانال: {joined}\n"
        f"🎯 دعوت‌های موفق ثبت‌شده: {referrals_total}"
    )


async def admin_referral_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    rows = db.execute("""
        SELECT
            m.user_id,
            m.first_name,
            m.username,
            COUNT(r.user_id) AS total
        FROM members m
        LEFT JOIN members r ON r.inviter_id = m.user_id
        GROUP BY m.user_id
        ORDER BY total DESC
        LIMIT 50
    """).fetchall()

    text = "📊 آمار دعوت کاربران\n\n"

    for index, row in enumerate(rows, start=1):
        user_id, first_name, username, total = row

        name = first_name or "کاربر"

        text += (
            f"{index}. {name}\n"
            f"   🆔 شناسه: {user_id}\n"
            f"   👥 تعداد دعوت: {total} نفر\n\n"
        )

    if not rows:
        text += "هنوز کاربری ثبت نشده است."

    text += "\nبرای مشاهده اسامی دعوت‌شدگان، گزینه جزئیات دعوت‌ها را انتخاب کنید."

    await update.effective_message.reply_text(text)


async def admin_referral_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    context.user_data["awaiting_referral_user_id"] = True

    await update.effective_message.reply_text(
        "🔍 شناسه عددی کاربری را که می‌خواهید دعوت‌شدگانش را ببینید ارسال کنید.\n\n"
        "برای لغو، دکمه بازگشت به منوی اصلی را بزنید."
    )


async def show_admin_referrals(update: Update, user_id: int):
    inviter = db.execute(
        "SELECT first_name, username FROM members WHERE user
