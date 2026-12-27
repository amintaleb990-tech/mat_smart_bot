
import os
import sqlite3
import logging
import asyncio
from urllib.parse import quote

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)
from telegram.error import TelegramError, Forbidden, RetryAfter
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ChatMemberHandler,
    MessageHandler,
    ContextTypes,
    ApplicationHandlerStop,
    filters,
)


# ==================================================
# تنظیمات
# ==================================================

TOKEN = (
    os.getenv("BOT_TOKEN")
    or os.getenv("TELEGRAM_BOT_TOKEN")
    or os.getenv("TELEGRAM_TOKEN")
    or os.getenv("TOKEN")
)

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
CHANNEL_ID = os.getenv("CHANNEL_ID", "@smart_irani1405")
CHANNEL_POST_ID = int(os.getenv("CHANNEL_POST_ID", "1"))

SUPPORT_USERNAME = os.getenv(
    "SUPPORT_USERNAME",
    "p_mat_smartworld"
)

DB_PATH = os.getenv("DB_PATH", "referrals.db")

if not TOKEN:
    raise RuntimeError("توکن ربات تنظیم نشده است.")

if ADMIN_ID == 0:
    raise RuntimeError("ADMIN_ID تنظیم نشده است.")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


# ==================================================
# متن خوشامدگویی
# ==================================================

WELCOME_TEXT = """👑 سلام رفیق! به دنیای MAT SMART WORLD خوش اومدی! 💎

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
👑"""


PROMO_TEXT = """😍🚀 ببین من چه چیزی پیدا کردم!

من اتفاقی با کانال MAT SMART WORLD آشنا شدم و واقعاً فکر نمی‌کردم توی کمتر از یک ساعت این‌همه چیز درباره دنیای ارز دیجیتال یاد بگیرم! 🤯💎

با چندتا ویس و کلیپ کوتاه و خیلی ساده فهمیدم:
🔥 بلاکچین اصلاً چیه؟
💰 ارزهای دیجیتال چطور کار می‌کنن؟
🧠 قرارداد هوشمند یعنی چی؟
📊 چطور فرصت‌های این بازار رو بررسی کنیم؟

تازه کلی نکته و پیشنهاد جذاب هم یاد گرفتم که قبلاً حتی اسمشون رو نشنیده بودم! 😍

گفتم تو هم از دستش ندی، بیا یه نگاهی بنداز؛ ضرر نداره یه چیز جدید یاد بگیری! ❤️👇

🔗 لینک اختصاصی من:
"""


# ==================================================
# منوها
# ==================================================

USER_MENU = [
    ["👥 لیست دعوت‌شدگان من", "🔗 دریافت لینک دعوت"],
    ["📊 آمار دعوت‌های من", "🎁 جوایز من"],
    ["💬 تماس با پشتیبانی"],
]

ADMIN_MENU = [
    ["📢 ارسال پیام همگانی", "👥 تعداد اعضای ربات"],
    ["📊 آمار دعوت کاربران", "🔍 جزئیات دعوت‌ها"],
    ["🔙 منوی اصلی"],
]


def main_keyboard(user_id):
    rows = list(USER_MENU)

    if user_id == ADMIN_ID:
        rows.append(["👑 پنل مدیریت"])

    return ReplyKeyboardMarkup(
        rows,
        resize_keyboard=True,
        is_persistent=True,
    )


def admin_keyboard():
    return ReplyKeyboardMarkup(
        ADMIN_MENU,
        resize_keyboard=True,
        is_persistent=True,
    )


# ==================================================
# دیتابیس
# ==================================================

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS members (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                inviter_id INTEGER,
                pending_inviter_id INTEGER,
                ever_joined INTEGER DEFAULT 0
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS links (
                user_id INTEGER UNIQUE,
                invite_link TEXT UNIQUE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS reward_claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL DEFAULT 1,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                paid_at TIMESTAMP
            )
        """)

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(members)"
            ).fetchall()
        }

        if "pending_inviter_id" not in columns:
            conn.execute(
                "ALTER TABLE members "
                "ADD COLUMN pending_inviter_id INTEGER"
            )

        if "ever_joined" not in columns:
            conn.execute(
                "ALTER TABLE members "
                "ADD COLUMN ever_joined INTEGER DEFAULT 0"
            )


def register_member(user):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO members(user_id, username, first_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name
        """, (
            user.id,
            user.username,
            user.first_name,
        ))


def get_member(user_id):
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM members WHERE user_id = ?",
            (user_id,),
        ).fetchone()


def get_referral_count(user_id):
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM members
            WHERE inviter_id = ?
            """,
            (user_id,),
        ).fetchone()

        return row["total"]


def get_total_members():
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total FROM members"
        ).fetchone()

        return row["total"]


def set_pending_inviter(user_id, inviter_id):

    if user_id == inviter_id:
        return False

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT inviter_id, ever_joined, pending_inviter_id
            FROM members
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        if not row:
            return False

        if row["inviter_id"] is not None:
            return False

        if row["ever_joined"]:
            return False

        if row["pending_inviter_id"] is not None:
            return False

        cursor = conn.execute(
            """
            UPDATE members
            SET pending_inviter_id = ?
            WHERE user_id = ?
              AND inviter_id IS NULL
              AND ever_joined = 0
              AND pending_inviter_id IS NULL
            """,
            (inviter_id, user_id),
        )

        return cursor.rowcount > 0


# ==================================================
# بررسی عضویت کانال
# ==================================================

def is_member_status(member):

    if member.status in (
        "creator",
        "administrator",
        "member",
    ):
        return True

    if member.status == "restricted":
        return bool(
            getattr(member, "is_member", False)
        )

    return False


async def check_channel_membership(context, user_id):

    try:

        member = await context.bot.get_chat_member(
            CHANNEL_ID,
            user_id,
        )

        return is_member_status(member)

    except TelegramError:

        logger.exception(
            "خطا در بررسی عضویت کاربر %s",
            user_id,
        )

        return None


# ==================================================
# لینک اختصاصی کانال برای هر دعوت‌کننده
# ==================================================

def find_inviter_by_link(invite_link):

    if not invite_link:
        return None

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT user_id
            FROM links
            WHERE invite_link = ?
            """,
            (invite_link,),
        ).fetchone()

        return row["user_id"] if row else None


async def get_or_create_invite(context, inviter_id):

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT invite_link
            FROM links
            WHERE user_id = ?
            """,
            (inviter_id,),
        ).fetchone()

        if row:
            return row["invite_link"]

    invite = await context.bot.create_chat_invite_link(
        chat_id=CHANNEL_ID,
        name=f"ref-{inviter_id}",
    )

    with get_db() as conn:

        conn.execute("""
            INSERT INTO links(user_id, invite_link)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO NOTHING
        """, (
            inviter_id,
            invite.invite_link,
        ))

        row = conn.execute(
            """
            SELECT invite_link
            FROM links
            WHERE user_id = ?
            """,
            (inviter_id,),
        ).fetchone()

        return row["invite_link"]


# ==================================================
# تکمیل عضویت و ثبت دعوت
# ==================================================

async def complete_membership(
    context,
    user_id,
    invite_link=None,
):

    linked_inviter = find_inviter_by_link(
        invite_link
    )

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT inviter_id, pending_inviter_id, ever_joined
            FROM members
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        if not row:
            return False

        if row["ever_joined"]:
            return False

        inviter_id = linked_inviter

        if inviter_id is None:
            inviter_id = row["pending_inviter_id"]

        if inviter_id == user_id:
            inviter_id = None

        cursor = conn.execute(
            """
            UPDATE members
            SET inviter_id = COALESCE(inviter_id, ?),
                pending_inviter_id = NULL,
                ever_joined = 1
            WHERE user_id = ?
              AND ever_joined = 0
            """,
            (inviter_id, user_id),
        )

        if cursor.rowcount == 0:
            return False

    # ارسال اولین پست کانال
    try:

        await context.bot.copy_message(
            chat_id=user_id,
            from_chat_id=CHANNEL_ID,
            message_id=CHANNEL_POST_ID,
        )

    except TelegramError:

        logger.exception(
            "ارسال پست اول کانال برای کاربر %s ناموفق بود.",
            user_id,
        )

    # ارسال پیام خوشامدگویی فعلی
    try:

        await context.bot.send_message(
            chat_id=user_id,
            text=(
                "🎉 به کانال MAT SMART WORLD خوش اومدی!\n\n"
                "برای شروع آموزش از لینک زیر استفاده کن:\n"
                "https://t.me/smart_irani1405/184"
            ),
            disable_web_page_preview=True,
        )

    
    except TelegramError:

        logger.info(
            "امکان ارسال پیام خصوصی به کاربر %s وجود نداشت.",
            user_id,
        )

    # ==========================================
    # اطلاع‌رسانی ورود عضو جدید به معرف و مدیر
    # ==========================================

    if inviter_id:

        joined_member = get_member(user_id)
        inviter_member = get_member(int(inviter_id))

        if joined_member and inviter_member:

            joined_name = (
                joined_member["first_name"] or "بدون نام"
            )

            inviter_name = (
                inviter_member["first_name"] or "بدون نام"
            )

            joined_username = (
                "@" + joined_member["username"]
                if joined_member["username"]
                else "ندارد"
            )

            inviter_username = (
                "@" + inviter_member["username"]
                if inviter_member["username"]
                else "ندارد"
            )

            # پیام تبریک برای معرف
            inviter_message = (
                "🎉 تبریک! یک دعوت موفق داشتی!\n\n"
                "👤 عضو جدید با لینک اختصاصی تو وارد کانال شد.\n\n"
                f"📛 نام عضو: {joined_name}\n"
                f"🆔 آیدی عددی: {user_id}\n"
                f"🔹 یوزرنیم: {joined_username}\n\n"
                "💎 این دعوت با موفقیت برای شما ثبت شد.\n"
                "موفق باشی! 🚀"
            )

            try:
                await context.bot.send_message(
                    chat_id=int(inviter_id),
                    text=inviter_message,
                )

            except TelegramError:
                logger.exception(
                    "ارسال پیام تبریک به معرف %s ناموفق بود.",
                    inviter_id,
                )

            # گزارش ورود عضو جدید برای مدیر اصلی
            admin_message = (
                "🔔 ورود عضو جدید با لینک دعوت\n\n"
                f"👤 نام عضو جدید: {joined_name}\n"
                f"🆔 آیدی عضو جدید: {user_id}\n"
                f"🔹 یوزرنیم عضو: {joined_username}\n\n"
                "━━━━━━━━━━━━━━━━\n\n"
                f"👥 معرف: {inviter_name}\n"
                f"🆔 آیدی معرف: {inviter_id}\n"
                f"🔹 یوزرنیم معرف: {inviter_username}\n\n"
                "✅ دعوت با موفقیت ثبت شد."
            )

            try:
                await context.bot.send_message(
                    chat_id=ADMIN_ID,
                    text=admin_message,
                )

            except TelegramError:
                logger.exception(
                    "ارسال گزارش ورود به مدیر ناموفق بود."
                )

    return True



# ==================================================
# شروع ربات
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = update.effective_user

    if not user:
        return

    register_member(user)

    # ثبت دعوت‌کننده از طریق لینک اختصاصی ربات
    if context.args:

        argument = context.args[0]

        if argument.startswith("ref_"):

            try:

                inviter_id = int(
                    argument.replace("ref_", "", 1)
                )

                if inviter_id != user.id:
                    set_pending_inviter(
                        user.id,
                        inviter_id,
                    )

            except ValueError:
                logger.warning(
                    "لینک دعوت نامعتبر برای کاربر %s",
                    user.id,
                )

    # بررسی عضویت فعلی
    membership = await check_channel_membership(
        context,
        user.id,
    )

    if membership is True:

        await complete_membership(
            context,
            user.id,
        )

    await update.effective_message.reply_text(
        WELCOME_TEXT,
        reply_markup=main_keyboard(user.id),
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🚀 شروع آموزش",
                callback_data="start_training",
            )
        ]
    ])

    await update.effective_message.reply_text(
        "برای شروع آموزش روی دکمه زیر بزن:",
        reply_markup=keyboard,
    )


# ==================================================
# دکمه شروع آموزش
# ==================================================

async def start_training(update, context):

    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id
    member = get_member(user_id)

    inviter_id = (
        member["pending_inviter_id"]
        if member else None
    )

    try:

        if inviter_id:

            channel_link = await get_or_create_invite(
                context,
                int(inviter_id),
            )

        else:

            channel_link = (
                "https://t.me/"
                + str(CHANNEL_ID).replace("@", "")
            )

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "📢 ورود به کانال",
                    url=channel_link,
                )
            ]
        ])

        await query.message.reply_text(
            "برای ورود به کانال و شروع آموزش روی دکمه زیر بزن 👇",
            reply_markup=keyboard,
        )

    except TelegramError:

        logger.exception(
            "خطا در ساخت لینک کانال"
        )

        await query.message.reply_text(
            "ساخت لینک دعوت انجام نشد!\n"
            "مطمئن شو ربات در کانال ادمین است و اجازه ساخت لینک دعوت دارد."
        )


# ==================================================
# لینک دعوت ربات
# ==================================================

async def send_referral_link(update, context):

    user = update.effective_user

    if not user:
        return

    register_member(user)

    bot = await context.bot.get_me()

    referral_url = (
        f"https://t.me/{bot.username}?start=ref_{user.id}"
    )

    # فقط یک پیام؛ بدون دکمه اضافه
    await update.effective_message.reply_text(
        f"{PROMO_TEXT}{referral_url}",
        disable_web_page_preview=True,
    )


# ==================================================
# آمار دعوت‌ها
# ==================================================

async def show_stats(update, context):

    user_id = update.effective_user.id

    count = get_referral_count(user_id)

    rewards = count // 50
    remaining = 50 - (count % 50)

    if remaining == 0:
        remaining = 50

    await update.effective_message.reply_text(
        f"📊 آمار دعوت‌های شما\n\n"
        f"👥 دعوت‌های موفق: {count}\n"
        f"💰 پاداش کسب‌شده: ${rewards}\n"
        f"🎯 تا پاداش بعدی: {remaining} دعوت"
    )


# ==================================================
# لیست دعوت‌شدگان
# ==================================================

async def show_referrals(update, context):

    user_id = update.effective_user.id

    with get_db() as conn:

        rows = conn.execute("""
            SELECT first_name, username, user_id
            FROM members
            WHERE inviter_id = ?
            ORDER BY user_id DESC
            LIMIT 100
        """, (user_id,)).fetchall()

    if not rows:

        await update.effective_message.reply_text(
            "هنوز کسی با لینک شما عضو کانال نشده است."
        )

        return

    lines = ["👥 دعوت‌شدگان شما:\n"]

    for number, row in enumerate(rows, 1):

        name = row["first_name"] or "بدون نام"

        username = (
            "@" + row["username"]
            if row["username"]
            else "بدون یوزرنیم"
        )

        lines.append(
            f"{number}. {name} | {username} | ID: {row['user_id']}"
        )

    await update.effective_message.reply_text(
        "\n".join(lines)
    )


# ==================================================
# جوایز کاربران
# ==================================================

async def show_rewards(update, context):

    user_id = update.effective_user.id

    count = get_referral_count(user_id)

    eligible = count // 50

    with get_db() as conn:

        claims = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM reward_claims
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()["total"]

        pending = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM reward_claims
            WHERE user_id = ?
              AND status = 'pending'
            """,
            (user_id,),
        ).fetchone()["total"]

        paid = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM reward_claims
            WHERE user_id = ?
              AND status = 'paid'
            """,
            (user_id,),
        ).fetchone()["total"]

        missing = max(0, eligible - claims)

        for _ in range(missing):

            conn.execute(
                """
                INSERT INTO reward_claims(user_id, amount, status)
                VALUES (?, 1, 'pending')
                """,
                (user_id,),
            )

    if count < 50:

        await update.effective_message.reply_text(
            f"🎁 جوایز من\n\n"
            f"دعوت‌های موفق: {count}\n"
            f"برای دریافت اولین پاداش یک‌دلاری باید ۵۰ دعوت موفق داشته باشی.\n"
            f"تعداد باقی‌مانده: {50 - count}"
        )

        return

    await update.effective_message.reply_text(
        f"🎉 تبریک! شما واجد شرایط دریافت ${eligible} پاداش هستید.\n\n"
        f"🕓 درخواست‌های در انتظار پرداخت: {pending + missing}\n"
        f"✅ درخواست‌های پرداخت‌شده: {paid}\n\n"
        f"برای دریافت پاداش، آدرس کیف پول خود را به پشتیبانی بفرست:\n"
        f"@{SUPPORT_USERNAME}"
    )


# ==================================================
# پنل مدیریت
# ==================================================

async def admin_panel(update, context):

    if update.effective_user.id != ADMIN_ID:

        await update.effective_message.reply_text(
            "⛔️ شما اجازه دسترسی ندارید."
        )

        return

    context.user_data.pop("admin_action", None)

    await update.effective_message.reply_text(
        "👑 پنل مدیریت",
        reply_markup=admin_keyboard(),
    )


async def admin_member_count(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    await update.effective_message.reply_text(
        f"👥 تعداد اعضای ثبت‌شده ربات: {get_total_members()}"
    )


async def admin_referral_stats(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    with get_db() as conn:

        rows = conn.execute("""
             SELECT
                m.user_id,
                m.first_name,
                m.username,
                COUNT(r.user_id) AS total
            FROM members m
            LEFT JOIN members r
                ON r.inviter_id = m.user_id
            GROUP BY m.user_id
            HAVING total > 0
            ORDER BY total DESC
            LIMIT 100
        """).fetchall()

    if not rows:

        await update.effective_message.reply_text(
            "هنوز دعوت موفقی ثبت نشده است."
        )

        return

    lines = ["📊 آمار دعوت کاربران:\n"]

    for row in rows:

        name = row["first_name"] or "بدون نام"

        username = (
            "@" + row["username"]
            if row["username"]
            else "بدون یوزرنیم"
        )

        lines.append(
            f"{name} | {username} | "
            f"ID: {row['user_id']} | دعوت: {row['total']}"
        )

    await update.effective_message.reply_text(
        "\n".join(lines)
    )


async def admin_details_start(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    context.user_data["admin_action"] = "details"

    await update.effective_message.reply_text(
        "شناسه عددی کاربر را ارسال کن:"
    )


async def admin_broadcast_start(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    context.user_data["admin_action"] = "broadcast"

    await update.effective_message.reply_text(
        "پیام یا رسانه‌ای را که می‌خواهی برای همه اعضا ارسال شود بفرست.\n\n"
        "برای لغو، دکمه منوی اصلی را بزن."
    )


# ==================================================
# مدیریت پیام‌های ورودی ادمین
# ==================================================

def retry_seconds(error):

    value = error.retry_after

    if hasattr(value, "total_seconds"):
        value = value.total_seconds()

    return max(float(value), 1.0)


async def broadcast_to_user(
    context,
    user_id,
    source_chat_id,
    message_id,
):

    while True:

        try:

            await context.bot.copy_message(
                chat_id=user_id,
                from_chat_id=source_chat_id,
                message_id=message_id,
            )

            return True

        except RetryAfter as error:

            delay = retry_seconds(error)

            logger.warning(
                "محدودیت سرعت تلگرام برای کاربر %s؛ انتظار %.2f ثانیه",
                user_id,
                delay,
            )

            await asyncio.sleep(delay)

        except Forbidden:

            logger.warning(
                "کاربر %s دسترسی ارسال پیام را مسدود کرده است.",
                user_id,
            )

            return False

        except TelegramError:

            logger.exception(
                "خطای تلگرام هنگام ارسال به کاربر %s",
                user_id,
            )

            return False

        except Exception:

            logger.exception(
                "خطای غیرمنتظره هنگام ارسال به کاربر %s",
                user_id,
            )

            return False


async def admin_input_handler(update, context):

    message = update.effective_message
    user = update.effective_user

    if not message or not user or user.id != ADMIN_ID:
        return

    action = context.user_data.get("admin_action")

    if not action:
        return

    if message.text == "🔙 منوی اصلی":

        context.user_data.pop("admin_action", None)

        await message.reply_text(
            "منوی اصلی",
            reply_markup=main_keyboard(ADMIN_ID),
        )

        raise ApplicationHandlerStop

    # جزئیات دعوت‌های یک کاربر
    if action == "details":

        try:

            target_id = int(message.text.strip())

        except (ValueError, AttributeError):

            await message.reply_text(
                "لطفاً فقط شناسه عددی ارسال کن."
            )

            raise ApplicationHandlerStop

        context.user_data.pop("admin_action", None)

        with get_db() as conn:

            rows = conn.execute("""
                SELECT first_name, username, user_id
                FROM members
                WHERE inviter_id = ?
                ORDER BY user_id DESC
                LIMIT 100
            """, (target_id,)).fetchall()

        if not rows:

            await message.reply_text(
                "برای این کاربر دعوت‌شده‌ای ثبت نشده است."
            )

        else:

            lines = [
                f"جزئیات دعوت‌های کاربر {target_id}:\n"
            ]

            for row in rows:

                username = (
                    "@" + row["username"]
                    if row["username"]
                    else "بدون یوزرنیم"
                )

                lines.append(
                    f"{row['first_name'] or 'بدون نام'} | "
                    f"{username} | ID: {row['user_id']}"
                )

            await message.reply_text(
                "\n".join(lines)
            )

        raise ApplicationHandlerStop

    # ارسال همگانی
    if action == "broadcast":

        context.user_data.pop("admin_action", None)

        with get_db() as conn:

            user_ids = [
                row["user_id"]
                for row in conn.execute(
                    "SELECT user_id FROM members"
                ).fetchall()
            ]

        success = 0
        failed = 0

        await message.reply_text(
            f"📢 ارسال پیام به {len(user_ids)} عضو شروع شد..."
        )

        for user_id in user_ids:

            result = await broadcast_to_user(
                context,
                user_id,
                message.chat_id,
                message.message_id,
            )

            if result:
                success += 1
            else:
                failed += 1

            await asyncio.sleep(0.05)

        await message.reply_text(
            f"✅ ارسال همگانی تمام شد.\n\n"
            f"موفق: {success}\n"
            f"ناموفق: {failed}",
            reply_markup=admin_keyboard(),
        )

        raise ApplicationHandlerStop


# ==================================================
# ثبت پرداخت جایزه توسط ادمین
# ==================================================

async def reward_paid(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    if not context.args:

        await update.effective_message.reply_text(
            "روش استفاده:\n/reward_paid USER_ID"
        )

        return

    try:

        target_id = int(context.args[0])

    except ValueError:

        await update.effective_message.reply_text(
            "شناسه کاربر باید عددی باشد."
        )

        return

    with get_db() as conn:

        row = conn.execute("""
            SELECT id
            FROM reward_claims
            WHERE user_id = ?
              AND status = 'pending'
            ORDER BY id
            LIMIT 1
        """, (target_id,)).fetchone()

        if not row:

            await update.effective_message.reply_text(
                "درخواست پرداخت در انتظار برای این کاربر پیدا نشد."
            )

            return

        conn.execute("""
            UPDATE reward_claims
            SET status = 'paid',
                paid_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (row["id"],))

    await update.effective_message.reply_text(
        f"✅ یک پاداش برای کاربر {target_id} پرداخت‌شده ثبت شد."
    )

    try:

        await context.bot.send_message(
            target_id,
            "🎉 پاداش شما توسط مدیریت پرداخت‌شده ثبت شد. ممنون از همراهی شما!"
        )

    except TelegramError:

        logger.info(
            "امکان اطلاع‌رسانی پرداخت به کاربر %s وجود نداشت.",
            target_id,
        )


# ==================================================
# ردیابی ورود اعضا به کانال
# ==================================================

async def track_join(update, context):

    event = update.chat_member

    if not event:
        return

    was_member = is_member_status(
        event.old_chat_member
    )

    is_member = is_member_status(
        event.new_chat_member
    )

    if was_member or not is_member:
        return

    user = event.new_chat_member.user

    if user.is_bot:
        return

    # بررسی دقیق کانال هدف
    try:

        target_chat = await context.bot.get_chat(
            CHANNEL_ID
        )

        if event.chat.id != target_chat.id:
            return

    except TelegramError:

        logger.exception(
            "خطا در بررسی کانال رویداد عضویت"
        )

        return

    register_member(user)

    invite_link = None

    if event.invite_link:
        invite_link = event.invite_link.invite_link

    await complete_membership(
        context,
        user.id,
        invite_link=invite_link,
    )


# ==================================================
# منوی اصلی کاربران
# ==================================================

async def text_menu_handler(update, context):

    message = update.effective_message
    user = update.effective_user

    if not message or not message.text or not user:
        return

    text = message.text.strip()

    register_member(user)

    if text == "🔗 دریافت لینک دعوت":

        await send_referral_link(update, context)

    elif text == "📊 آمار دعوت‌های من":

        await show_stats(update, context)

    elif text == "👥 لیست دعوت‌شدگان من":

        await show_referrals(update, context)

    elif text == "🎁 جوایز من":

        await show_rewards(update, context)

    elif text == "💬 تماس با پشتیبانی":

        await message.reply_text(
            f"💬 برای ارتباط با پشتیبانی پیام بده:\n"
            f"@{SUPPORT_USERNAME}"
        )

    elif text == "👑 پنل مدیریت":

        await admin_panel(update, context)

    elif text == "📢 ارسال پیام همگانی" and user.id == ADMIN_ID:

        await admin_broadcast_start(update, context)

    elif text == "👥 تعداد اعضای ربات" and user.id == ADMIN_ID:

        await admin_member_count(update, context)

    elif text == "📊 آمار دعوت کاربران" and user.id == ADMIN_ID:

        await admin_referral_stats(update, context)

    elif text == "🔍 جزئیات دعوت‌ها" and user.id == ADMIN_ID:

        await admin_details_start(update, context)

    elif text == "🔙 منوی اصلی" and user.id == ADMIN_ID:

        context.user_data.pop("admin_action", None)

        await message.reply_text(
            "منوی اصلی",
            reply_markup=main_keyboard(user.id),
        )


# ==================================================
# دستورهای کمکی
# ==================================================

async def stats_command(update, context):
    await show_stats(update, context)


async def referrals_command(update, context):
    await show_referrals(update, context)


async def error_handler(update, context):

    logger.error(
        "خطای پیش‌بینی‌نشده:",
        exc_info=context.error,
    )


# ==================================================
# اجرای ربات
# ==================================================

def main():

    init_db()

    application = (
        Application.builder()
        .token(TOKEN)
        .build()
    )

    application.add_handler(
        CommandHandler("start", start)
    )

    application.add_handler(
        CommandHandler("link", send_referral_link)
    )

    application.add_handler(
        CommandHandler("stats", stats_command)
    )

    application.add_handler(
        CommandHandler("referrals", referrals_command)
    )

    application.add_handler(
        CommandHandler("admin", admin_panel)
    )

    application.add_handler(
        CommandHandler("reward_paid", reward_paid)
    )

    application.add_handler(
        CallbackQueryHandler(
            start_training,
            pattern="^start_training$",
        )
    )

    # پیام‌های در انتظار پنل مدیریت
    application.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            admin_input_handler,
        ),
        group=0,
    )

    # منوی کاربران
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_menu_handler,
        ),
        group=1,
    )

    # ردیابی عضویت کانال
    application.add_handler(
        ChatMemberHandler(
            track_join,
            ChatMemberHandler.CHAT_MEMBER,
        )
    )

    application.add_error_handler(
        error_handler
    )

    logger.info("ربات در حال اجراست...")

    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=False,
    )


if __name__ == "__main__":
    main()
