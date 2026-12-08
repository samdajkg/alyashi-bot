import sqlite3
from datetime import datetime, timedelta

DB_NAME = "bot_profit.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            credits INTEGER DEFAULT 5,
            is_vip INTEGER DEFAULT 0,
            vip_until TEXT,
            joined_at TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS promos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            text TEXT,
            url TEXT,
            active INTEGER DEFAULT 1
        )
    """)
    conn.commit()
    conn.close()

def add_user(user_id: int, username: str = ""):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    if not cur.fetchone():
        joined = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "INSERT INTO users (user_id, username, credits, joined_at) VALUES (?, ?, 5, ?)",
            (user_id, username, joined)
        )
        conn.commit()
    conn.close()

def get_user(user_id: int):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT user_id, username, credits, is_vip, vip_until FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return row

def check_and_use_credit(user_id: int) -> tuple[bool, str]:
    user = get_user(user_id)
    if not user:
        return False, "المستخدم غير مسجل."
    _, _, credits, is_vip, vip_until = user
    if is_vip and vip_until:
        try:
            expiry = datetime.strptime(vip_until, "%Y-%m-%d %H:%M:%S")
            if datetime.now() < expiry:
                return True, "مستخدم مميز (VIP) - استخدام مفتوح."
        except ValueError:
            pass
    if credits > 0:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("UPDATE users SET credits = credits - 1 WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        return True, f"تم خصم نقطة. المتبقي: {credits - 1}"
    return False, "انتهت نقاطك! راسل الإدارة للترقية."

def set_vip(user_id: int, days: int = 30):
    expiry_str = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("UPDATE users SET is_vip = 1, vip_until = ? WHERE user_id = ?", (expiry_str, user_id))
    conn.commit()
    conn.close()

def add_credits(user_id: int, amount: int):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("UPDATE users SET credits = credits + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def get_all_users() -> list[int]:
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users")
    rows = [r[0] for r in cur.fetchall()]
    conn.close()
    return rows

def add_promo(title: str, text: str, url: str):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("INSERT INTO promos (title, text, url, active) VALUES (?, ?, ?, 1)", (title, text, url))
    conn.commit()
    conn.close()

def get_active_promo():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT title, text, url FROM promos WHERE active = 1 ORDER BY id DESC LIMIT 1")
    row = cur.fetchone()
    conn.close()
    return row
