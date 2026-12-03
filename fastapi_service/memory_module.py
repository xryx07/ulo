"""
Ulo — Memory Module
Gives Ulo persistent memory across sessions, inspired by Vellum's memory
system but kept simple: two kinds of memory instead of eight.

- "facts": durable things worth remembering (name, preferences, ongoing
  projects, recurring contacts) — extracted from conversations over time.
- "history": a rolling log of recent exchanges, used to give the LLM
  short-term context so it doesn't feel like every message starts fresh.

Stored locally in SQLite — never leaves the machine, same as everything
else in this system.
"""

import sqlite3
import json
import os
from datetime import datetime

DB_PATH = "/app/session_data/ulo_memory.db"


def _get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE,
            value TEXT,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT,
            content TEXT,
            timestamp TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT,
            done INTEGER DEFAULT 0,
            created TEXT
        )
    """)
    return conn


def remember_fact(key: str, value: str):
    """Store or update a durable fact, e.g. remember_fact('name', 'Shivam')."""
    conn = _get_connection()
    conn.execute(
        "INSERT INTO facts (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (key, value, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()


def get_all_facts() -> dict:
    """Returns all stored facts as a dict, e.g. {"name": "Shivam", "city": "Mumbai"}."""
    conn = _get_connection()
    rows = conn.execute("SELECT key, value FROM facts").fetchall()
    conn.close()
    return {key: value for key, value in rows}


def log_exchange(role: str, content: str):
    """Appends one turn to the conversation history (role is 'user' or 'ulo')."""
    conn = _get_connection()
    conn.execute(
        "INSERT INTO history (role, content, timestamp) VALUES (?, ?, ?)",
        (role, content, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()


def get_recent_history(limit: int = 10) -> list:
    """Returns the last `limit` exchanges, oldest first, for use as context."""
    conn = _get_connection()
    rows = conn.execute(
        "SELECT role, content FROM history ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [{"role": role, "content": content} for role, content in reversed(rows)]


def build_context_block() -> str:
    """
    Builds a short text block summarizing what Ulo knows, to prepend to
    prompts so responses feel continuous instead of starting fresh every time.
    """
    facts = get_all_facts()
    history = get_recent_history(limit=4)

    parts = []
    if facts:
        facts_str = ", ".join(f"{k}: {v}" for k, v in facts.items())
        parts.append(f"Known facts about the user: {facts_str}")
    if history:
        history_str = "\n".join(f"{h['role']}: {h['content'][:300]}" for h in history)
        parts.append(f"Recent conversation:\n{history_str}")

    return "\n\n".join(parts) if parts else "No prior context yet."


# ---------------------------------------------------------------- notes / todo
def add_note(text: str) -> int:
    conn = _get_connection()
    cur = conn.execute("INSERT INTO notes (text, done, created) VALUES (?, 0, ?)", (text, datetime.utcnow().isoformat()))
    conn.commit()
    note_id = cur.lastrowid
    conn.close()
    return note_id


def list_notes() -> list:
    conn = _get_connection()
    rows = conn.execute("SELECT id, text, done FROM notes ORDER BY done ASC, id ASC").fetchall()
    conn.close()
    return [{"id": r[0], "text": r[1], "done": bool(r[2])} for r in rows]


def set_note_done(note_id: int, done: bool = True) -> bool:
    conn = _get_connection()
    cur = conn.execute("UPDATE notes SET done=? WHERE id=?", (1 if done else 0, note_id))
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    return changed


def delete_note(note_id: int) -> bool:
    conn = _get_connection()
    cur = conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    return changed
