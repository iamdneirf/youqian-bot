import sqlite3
from datetime import datetime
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
