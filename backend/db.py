import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "effigov.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                userID INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                phone_number TEXT,
                cases TEXT NOT NULL DEFAULT '[]'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cases (
                caseID INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'new',
                timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                userID INTEGER NOT NULL,
                FOREIGN KEY (userID) REFERENCES users(userID)
            )
            """
        )
        columns = conn.execute("PRAGMA table_info(cases)").fetchall()
        column_names = {column["name"] for column in columns}
        if "status" not in column_names:
            conn.execute("ALTER TABLE cases ADD COLUMN status TEXT NOT NULL DEFAULT 'new'")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                conversationID INTEGER PRIMARY KEY AUTOINCREMENT,
                userID INTEGER NOT NULL,
                conversation TEXT NOT NULL,
                timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                action TEXT NOT NULL,
                FOREIGN KEY (userID) REFERENCES users(userID)
            )
            """
        )


def parse_json_array(value: str | None) -> list:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []
    return parsed if isinstance(parsed, list) else []


def user_from_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {
        "userID": row["userID"],
        "name": row["name"],
        "phone_number": row["phone_number"],
        "cases": parse_json_array(row["cases"]),
    }


def case_from_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {
        "caseID": row["caseID"],
        "name": row["name"],
        "description": parse_json_array(row["description"]),
        "status": row["status"],
        "timestamp": row["timestamp"],
        "userID": row["userID"],
    }


def conversation_from_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {
        "conversationID": row["conversationID"],
        "userID": row["userID"],
        "conversation": parse_json_array(row["conversation"]),
        "timestamp": row["timestamp"],
        "action": row["action"],
    }
