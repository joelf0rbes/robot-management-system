import sqlite3
import os
from datetime import datetime, timezone

DB_PATH = os.getenv("AUDIT_DB_PATH", "audit_log.db")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            user_role TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def log_event(user_role, action, details=""):
    timestamp = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO audit_log (timestamp, user_role, action, details) VALUES (?, ?, ?, ?)",
        (timestamp, user_role, action, details),
    )
    conn.commit()
    conn.close()
