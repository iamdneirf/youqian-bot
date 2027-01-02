import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def save(kind, name, amount):
    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records "
        "(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, amount REAL, date TEXT)"
    )
    now = datetime.now(ZoneInfo("Asia/Bangkok")).isoformat()
    db.execute(
        "INSERT INTO records (kind, name, amount, date) VALUES (?, ?, ?, ?)",
        (kind, name, amount, now),
    )
    db.commit()
    db.close()


def fetch(period):
    now = datetime.now(ZoneInfo("Asia/Bangkok"))
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "week":
        start -= timedelta(days=start.weekday())
    elif period == "month":
        start = start.replace(day=1)
    elif period == "year":
        start = start.replace(month=1, day=1)

    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records "
        "(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, amount REAL, date TEXT)"
    )
    rows = db.execute(
        "SELECT kind, name, amount FROM records WHERE date >= ?",
        (start.isoformat(),),
    ).fetchall()
    db.close()
    return rows


def delete_last(kind):
    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records "
        "(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, amount REAL, date TEXT)"
    )
    row = db.execute(
        "SELECT id, name, amount FROM records WHERE kind = ? ORDER BY id DESC LIMIT 1",
        (kind,),
    ).fetchone()
    if row:
        db.execute("DELETE FROM records WHERE id = ?", (row[0],))
        db.commit()
    db.close()
    return row


def edit_last(kind, name, amount):
    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records "
        "(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, amount REAL, date TEXT)"
    )
    row = db.execute(
        "SELECT id, name, amount FROM records WHERE kind = ? ORDER BY id DESC LIMIT 1",
        (kind,),
    ).fetchone()
    if row:
        db.execute(
            "UPDATE records SET name = ?, amount = ? WHERE id = ?",
            (name, amount, row[0]),
        )
        db.commit()
    db.close()
    return row


def open_categories():
    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS categories (keyword TEXT PRIMARY KEY, name TEXT)"
    )
    columns = [column[1] for column in db.execute("PRAGMA table_info(categories)")]
    if "emoji" not in columns:
        db.execute("ALTER TABLE categories ADD COLUMN emoji TEXT")
    return db


def add_category(name, keywords, emoji=""):
    db = open_categories()
    existing = ["Food", "Other"]
    existing += [row[0] for row in db.execute("SELECT DISTINCT name FROM categories")]
    name = next((item for item in existing if item.lower() == name.lower()), name)
    for keyword in keywords:
        db.execute(
            "INSERT OR REPLACE INTO categories (keyword, name, emoji) "
            "VALUES (?, ?, (SELECT emoji FROM categories WHERE name = ? AND emoji != '' LIMIT 1))",
            (keyword, name, name),
        )
    if emoji:
        db.execute("UPDATE categories SET emoji = ? WHERE name = ?", (emoji, name))
    db.commit()
    db.close()


def get_categories():
    db = open_categories()
    rows = db.execute("SELECT keyword, name FROM categories").fetchall()
    db.close()
    return rows


def history(kind):
    now = datetime.now(ZoneInfo("Asia/Bangkok"))
    year, month = now.year, now.month - 2
    if month < 1:
        year, month = year - 1, month + 12
    start = now.replace(year=year, month=month, day=1, hour=0, minute=0, second=0, microsecond=0)

    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records "
        "(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, amount REAL, date TEXT)"
    )
    rows = db.execute(
        "SELECT (SELECT COUNT(*) FROM records AS r WHERE r.kind = records.kind AND r.id <= records.id), "
        "name, amount, date FROM records WHERE kind = ? AND date >= ? ORDER BY id DESC",
        (kind, start.isoformat()),
    ).fetchall()
    db.close()
    return rows


def delete_by_number(kind, number):
    db = sqlite3.connect("expenses.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS records "
        "(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, amount REAL, date TEXT)"
    )
    row = db.execute(
        "SELECT id, name, amount FROM records WHERE kind = ? ORDER BY id LIMIT 1 OFFSET ?",
        (kind, number - 1),
    ).fetchone()
    if row:
        db.execute("DELETE FROM records WHERE id = ?", (row[0],))
        db.commit()
    db.close()
    return row


def get_emojis():
    db = open_categories()
    rows = db.execute("SELECT name, emoji FROM categories WHERE emoji != ''").fetchall()
    db.close()
    return dict(rows)


def delete_category(name):
    db = open_categories()
    names = [row[0] for row in db.execute("SELECT DISTINCT name FROM categories")]
    matches = [stored for stored in names if stored.lower() == name.lower()]
    for stored in matches:
        db.execute("DELETE FROM categories WHERE name = ?", (stored,))
    db.commit()
    db.close()
    return matches

