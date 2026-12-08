import logging, sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from database import init_db, add_user, get_user, check_and_use_credit, set_vip, add_credits, get_all_users, add_promo, get_active_promo
from ai import ask_ai

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)

TOKEN = "9264242640:AAFnYk_UmV5AinkYPcqNrroFzxNZzrJ8jHg"
ADMIN_ID = 7908448692
REF_BONUS = 2
KURaimi_ACC = "773630456"
UC_PACK = "80 شدة"
UC_POINTS = 60
UC_USD = "1.10$"
UC_YER_SANAA = "585 ريال"
UC_YER_ADEN = "1,735 ريال"
AD_VIDEO_POINTS = 10
DB_FILE = "bot_data.db"

def is_admin(uid: int) -> bool:
    return uid == ADMIN_ID

def init_extra_tables():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS referrals (referred_id INTEGER PRIMARY KEY, referrer_id INTEGER NOT NULL)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS uc_orders (
                order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                pay_method TEXT,
                details TEXT,
                status TEXT DEFAULT 'pending_transfer'
            )
        """)
        conn.commit()

def create_uc_order(user_id: int, username: str, pay_method: str, details: str) -> int:
    with sqlite3.connect(DB_FILE) as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO uc_orders (user_id, username, pay_method, details, status) VALUES (?, ?, ?, ?, 'pending_transfer')",
            (user_id, username, pay_method, details)
        )
        conn.commit()
        return cur.lastrowid

def get_uc_order(order_id: int):
    with sqlite3.connect(DB_FILE) as conn:
        cur = conn.cursor()
        cur.execute("SELECT order_id, user_id, username, pay_method, details, status FROM uc_orders WHERE order_id = ?", (order_id,))
        return cur.fetchone()

def set_uc_order_status(order_id: int, status: str) -> bool:
    with sqlite3.connect(DB_FILE) as conn:
        cur = conn.cursor()
        cur.execute("UPDATE uc_orders SET status = ? WHERE order_id = ?", (status, order_id))
        conn.commit()
        return cur.rowcount > 0

def record_referral(new_uid: int, ref_uid: int) -> bool:
    if not ref_uid or ref_uid == new_uid or not get_user(ref_uid):
        return False
    with sqlite3.connect(DB_FILE) as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM referrals WHERE referred_id = ?", (new_uid,))
        if cur.fetchone():
            return False
        cur.execute("INSERT INTO referrals (referred_id, referrer_id) VALUES (?, ?)", (new_uid, ref_uid))
        conn.commit()
    add_credits(ref_uid, REF_BONUS)
    return True

def use_points(uid: int, cost: int):
    u = get_user(uid)
    if not u:
        return False, "حسابك غير مسجل، أرسل /start."
    vip = bool(u[3])
    pts = int(u[2] or 0)
    if vip:
        return True, "استخدام مجاني (عضوية VIP 💎)"
    if pts < cost:
        return False, f"رصيدك الحالي ({pts} نقطة) غير كافٍ. المطلوب: {cost} نقطة."
    for _ in range(cost):
        ok, _ = check_and_use_credit(uid)
        if not ok:
            return False, "تعذر خصم النقاط."
    new_u = get_user(uid)
    rem = int(new_u[2] or 0) if new_u else max(0, pts - cost)
    return True, f"تم خصم {cost} نقاط. المتبقي: {rem}"

def main_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🤖 محادثة (مجاني)", callback_data="m_chat")],
        [InlineKeyboardButton("🌐 ترجمة (مجاني)", callback_data="m_trans")],
        [InlineKeyboardButton(f"🎬 فيديو إعلاني ({AD_VIDEO_POINTS} نقاط)", callback_data="m_ad_vid")],
        [InlineKeyboardButton(f"🎮 شدات ببجي {UC_PACK} ({UC_POINTS}ن / {UC_USD})", callback_data="m_uc")],
        [InlineKeyboardButton(f"🔗 رابط الدعوة (+{REF_BONUS} نقطة)", callback_data="m_ref")],
    ])

def promo_footer():
    promo = get_active_promo()
    if not promo:
        return "", None
    _, pt, pu = promo
    txt = f"\n\n📢 *إعلان:* {pt}"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔗 رابط العرض", url=pu)]]) if pu else None
    return txt, kb

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    existed = get_user(u.id) is not None
    add_user(u.id, u.username or "")
    context.user_data["mode"] = "chat"

    ref_uid = None
    if context.args and context.args[0].startswith("ref_"):
        try:
            ref_uid = int(context.args[0].replace("ref_", "", 1))
        except ValueError:
            ref_uid = None

    ref_awarded = False
    if not existed and ref_uid and record_referral(u.id, ref_uid):
        ref_awarded = True
        try:
            await context.bot.send_message(
                ref_uid,
                f"🎉 مبروك! انضم مستخدم جديد عبر رابط دعوتك وحصلت على *{REF_BONUS} نقاط*.",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    if not existed:
        uname = f"@{u.username}" if u.username else "بدون معرف"
        ref_line = f"\n• تمت دعوته بواسطة: `{ref_uid}`" + (" (+2 نقطة)" if ref_awarded else "") if ref_uid else ""
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"🆕 *دخول عضو جديد إلى البوت*\n"
                f"• الاسم: *{u.first_name}*\n"
                f"• الآيدي: `{u.id}`\n"
                f"• المعرف: {uname}{ref_line}",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    d = get_user(u.id)
    cr = d[2] if d else 0
    ptxt, pkb = promo_footer()

    await update.message.reply_text(
        f"أهلاً وسهلاً بك *{u.first_name}* 👋\n"
        f"نورت البوت، يسعدنا خدمتك في أي وقت!\n\n"
        f"• رصيد نقاطك: *{cr}*\n"
        f"• *المحادثة* و*الترجمة*: *مجاني*\n"
        f"• *صناعة فيديو إعلاني*: *{AD_VIDEO_POINTS} نقاط*\n"
        f"• شحن *{UC_PACK}*: *{UC_POINTS} نقطة* أو *{UC_USD}* (~{UC_YER_SANAA} صنعاء / ~{UC_YER_ADEN} عدن — الكريمي: `{KURaimi_ACC}`)\n"
        f"• رابط الدعوة: *+{REF_BONUS} نقطة* لكل مستخدم جديد.{ptxt}",
        parse_mode="Markdown", reply_markup=pkb or main_kb()
    )
    if pkb:
        await update.message.reply_text("القائمة الرئيسية:", reply_markup=main_kb())

async def cb_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    add_user(uid, q.from_user.username or "")
    if q.data == "m_trans":
        context.user_data["mode"] = "trans"
        await q.edit_message_text("🌐 تم تفعيل وضع *الترجمة (مجاني)*. أرسل النص الآن.", parse_mode="Markdown")
    elif q.data == "m_ad_vid":
        context.user_data["mode"] = "ad_vid"
        await q.edit_message_text(
            f"🎬 *صناعة فيديو إعلاني ({AD_VIDEO_POINTS} نقاط)*\n"
            f"أرسل فكرة الإعلان أو المنتج أو الخدمة، وسيتم تجهيز سيناريو إعلاني + برومبت إنجليزي للفيديو + تعليق صوتي جذاب.",
            parse_mode="Markdown"
        )
    elif q.data == "m_uc":
        context.user_data["mode"] = "uc"
        await q.edit_message_text(
            f"🎮 *طلب شحن {UC_PACK}*\n"
            f"• بالنقاط: *{UC_POINTS} نقطة* (اكتب كلمة `نقاط` مع ID اللعبة)\n"
            f"• بالدولار / تحويل خارجي: *{UC_USD}* (~{UC_YER_SANAA} صنعاء / ~{UC_YER_ADEN} عدن) عبر الكريمي رقم: `{KURaimi_ACC}`\n\n"
            f"⚠️ *ملاحظة هامة:* لا يتم تنفيذ الطلب إلا بعد تأكيد التحويل.\n"
            f"أرسل الآن ID اللعبة ورقم/تفاصيل التحويل:",
            parse_mode="Markdown"
        )
    elif q.data == "m_ref":
        bot_user = await context.bot.get_me()
        ref_link = f"https://t.me/{bot_user.username}?start=ref_{uid}"
        d = get_user(uid)
        cr = d[2] if d else 0
        await q.edit_message_text(
            f"🔗 *رابط الدعوة الخاص بك:*\n`{ref_link}`\n\n• كل شخص يدخل لأول مرة عبر رابطك يحصل صاحب الرابط على *{REF_BONUS} نقطة*.\n• رصيدك الحالي: *{cr} نقطة*.",
            parse_mode="Markdown", reply_markup=main_kb()
        )
    else:
        context.user_data["mode"] = "chat"
        await q.edit_message_text("🤖 تم تفعيل وضع *المحادثة (مجاني)*. أرسل سؤالك الآن.", parse_mode="Markdown")

async def msg_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text or update.message.text.startswith("/"):
        return
    u = update.effective_user
    add_user(u.id, u.username or "")
    txt = update.message.text.strip()
    mode = context.user_data.get("mode", "chat")
    ptxt, pkb = promo_footer()

    if mode == "uc":
        context.user_data["mode"] = "chat"
        uname = f"@{u.username}" if u.username else "بدون معرف"
        if "نقاط" in txt.lower() or "points" in txt.lower():
            ok, info = use_points(u.id, UC_POINTS)
            if not ok:
                await update.message.reply_text(f"⚠️ {info}")
                return
            oid = create_uc_order(u.id, uname, f"{UC_POINTS} نقطة", txt)
            await context.bot.send_message(
                ADMIN_ID,
                f"🎮 *طلب شحن #{oid} ({UC_PACK} بالنقاط)*\n"
                f"• الحالة: *بانتظار التنفيذ بعد التحقق*\n"
                f"• الاسم: *{u.first_name}*\n"
                f"• الآيدي: `{u.id}` ({uname})\n"
                f"• الدفع: *{UC_POINTS} نقطة*\n"
                f"• التفاصيل: `{txt}`\n\n"
                f"لتأكيد التنفيذ: `/confirm_uc {oid}`\nللرفض: `/reject_uc {oid}`",
                parse_mode="Markdown"
            )
            await update.message.reply_text(
                f"✅ تم تسجيل طلبك رقم *#{oid}* ({info}).\n"
                f"⏳ لن يتم تنفيذ الطلب إلا بعد مراجعة وتأكيد الإدارة.{ptxt}",
                parse_mode="Markdown", reply_markup=pkb
            )
        else:
            oid = create_uc_order(u.id, uname, f"{UC_USD} / الكريمي", txt)
            await context.bot.send_message(
                ADMIN_ID,
                f"🎮 *طلب شحن #{oid} ({UC_PACK} — {UC_USD} / الكريمي)*\n"
                f"• الحالة: *بانتظار التحويل والتأكيد — لا يُنفّذ قبل التحويل*\n"
                f"• الاسم: *{u.first_name}*\n"
                f"• الآيدي: `{u.id}` ({uname})\n"
                f"• الكريمي: `{KURaimi_ACC}` (~{UC_YER_SANAA} صنعاء / ~{UC_YER_ADEN} عدن)\n"
                f"• التفاصيل: `{txt}`\n\n"
                f"بعد وصول التحويل للتنفيذ: `/confirm_uc {oid}`\nللرفض: `/reject_uc {oid}`",
                parse_mode="Markdown"
            )
            await update.message.reply_text(
                f"⏳ تم تسجيل طلبك رقم *#{oid}* لشحن *{UC_PACK}* (*{UC_USD}* / الكريمي `{KURaimi_ACC}`).\n"
                f"⚠️ *لن يتم تنفيذ الطلب إلا بعد وصول وتأكيد التحويل فعلياً.*{ptxt}",
                parse_mode="Markdown", reply_markup=pkb
            )
        return

    if mode == "ad_vid":
        context.user_data["mode"] = "chat"
        ok, info = use_points(u.id, AD_VIDEO_POINTS)
        if not ok:
            await update.message.reply_text(f"⚠️ {info}")
            return
        w = await update.message.reply_text("⏳ جاري إعداد الفيديو الإعلاني...")
        prompt = (
            f"اكتب خطة فيديو إعلاني قصير واحترافي (15-20 ثانية) للفكرة التالية:\n{txt}\n"
            f"قسّم الرد بوضوح إلى:\n"
            f"1) فكرة وسيناريو المشاهد (عربي)\n"
            f"2) برومبت إنجليزي دقيق لتوليد الفيديو بالذكاء الاصطناعي\n"
            f"3) نص التعليق الصوتي (Voiceover) وعبارة الختام الدعائية (CTA)."
        )
        ans = ask_ai(prompt)
        out = f"🎬 *فيديو إعلاني جاهز:*\n\n{ans}\n\n📌 {info}{ptxt}"
        try:
            await w.edit_text(out, parse_mode="Markdown", reply_markup=pkb)
        except Exception:
            await w.edit_text(out, reply_markup=pkb)
        return

    prompt = f"ترجم النص التالي بدقة واحترافية:\n{txt}" if mode == "trans" else txt
    w = await update.message.reply_text("⏳ جاري الرد...")
    ans = ask_ai(prompt)
    out = f"{ans}{ptxt}"
    try:
        await w.edit_text(out, parse_mode="Markdown", reply_markup=pkb)
    except Exception:
        await w.edit_text(out, reply_markup=pkb)

async def msg_user_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) < 2:
        await update.message.reply_text("الاستخدام: /msg <آيدي_المستخدم> <الرسالة>")
        return
    try:
        target_id = int(context.args[0])
        body = " ".join(context.args[1:])
        await context.bot.send_message(
            target_id,
            f"📩 *رسالة من الإدارة:*\n\n{body}",
            parse_mode="Markdown"
        )
        await update.message.reply_text(f"✅ تم إرسال رسالتك إلى `{target_id}`.", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"⚠️ تعذر الإرسال: {e}")

async def confirm_uc_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id) or not context.args:
        return
    try:
        oid = int(context.args[0])
        order = get_uc_order(oid)
        if not order:
            await update.message.reply_text("⚠️ رقم الطلب غير موجود.")
            return
        _, uid, _, method, details, status = order
        if status == "confirmed":
            await update.message.reply_text("ℹ️ هذا الطلب مؤكد مسبقاً.")
            return
        set_uc_order_status(oid, "confirmed")
        try:
            await context.bot.send_message(
                uid,
                f"✅ *تم تأكيد التحويل وتنفيذ طلب الشحن #{oid}* ({UC_PACK} — {method}).\n• التفاصيل: `{details}`",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        await update.message.reply_text(f"✅ تم تأكيد الطلب #{oid} وإبلاغ المستخدم `{uid}`.", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"⚠️ خطأ: {e}")

async def reject_uc_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id) or not context.args:
        return
    try:
        oid = int(context.args[0])
        order = get_uc_order(oid)
        if not order:
            await update.message.reply_text("⚠️ رقم الطلب غير موجود.")
            return
        _, uid, _, _, _, _ = order
        set_uc_order_status(oid, "rejected")
        try:
            await context.bot.send_message(
                uid,
                f"⚠️ *لم يتم تنفيذ الطلب #{oid}* لعدم وصول/تأكيد التحويل. يرجى مراجعة الإدارة وإرسال إشعار التحويل الصحيح.",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        await update.message.reply_text(f"🚫 تم رفض الطلب #{oid} وإبلاغ المستخدم `{uid}`.", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"⚠️ خطأ: {e}")

async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    await update.message.reply_text(
        f"🛡️ *لوحة الأدمن*\n• المستخدمون: *{len(get_all_users())}*\n• الكريمي: `{KURaimi_ACC}`\n• {UC_PACK}: *{UC_POINTS}ن / {UC_USD}* (~{UC_YER_SANAA} صنعاء / ~{UC_YER_ADEN} عدن)\n• فيديو إعلاني: *{AD_VIDEO_POINTS}ن*\n• مكافأة الدعوة: *{REF_BONUS} نقطة*\n\n"
        f"الأوامر:\n/msg <id> <نص> (مراسلة شخص)\n/confirm_uc <رقم_الطلب>\n/reject_uc <رقم_الطلب>\n/addpromo <عنوان|نص|رابط>\n/broadcast <نص>\n/addcredits <id> <amt>\n/setvip <id> [days]",
        parse_mode="Markdown"
    )

async def addcr_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    try:
        add_credits(int(context.args[0]), int(context.args[1]))
        await update.message.reply_text("✅ تمت إضافة النقاط.")
    except Exception:
        await update.message.reply_text("الاستخدام: /addcredits <id> <amount>")

async def vip_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    try:
        set_vip(int(context.args[0]), int(context.args[1]) if len(context.args) > 1 else 30)
        await update.message.reply_text("✅ تم تفعيل VIP.")
    except Exception:
        await update.message.reply_text("الاستخدام: /setvip <id> [days]")

async def promo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    parts = [x.strip() for x in " ".join(context.args).split("|")]
    if len(parts) < 2:
        await update.message.reply_text("الاستخدام: /addpromo عنوان | نص | رابط")
        return
    add_promo(parts[0], parts[1], parts[2] if len(parts) > 2 else "")
    await update.message.reply_text("✅ تم حفظ الإعلان.")

async def bcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id) or not context.args:
        return
    msg = " ".join(context.args)
    n = 0
    for uid in get_all_users():
        try:
            await context.bot.send_message(uid, f"📣 *إعلان:*\n\n{msg}", parse_mode="Markdown")
            n += 1
        except Exception:
            pass
    await update.message.reply_text(f"✅ أُرسل إلى {n} مستخدم.")

def main():
    init_db()
    init_extra_tables()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("msg", msg_user_cmd))
    app.add_handler(CommandHandler("confirm_uc", confirm_uc_cmd))
    app.add_handler(CommandHandler("reject_uc", reject_uc_cmd))
    app.add_handler(CommandHandler("addcredits", addcr_cmd))
    app.add_handler(CommandHandler("setvip", vip_cmd))
    app.add_handler(CommandHandler("addpromo", promo_cmd))
    app.add_handler(CommandHandler("broadcast", bcast_cmd))
    app.add_handler(CallbackQueryHandler(cb_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, msg_handler))
    print("البوت الذكي يعمل الآن...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
