"""Local SQLite persistence for FocusLearn users, students, and scheduled meetings."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path(__file__).resolve().parents[3] / "data" / "focuslearn.db"


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('student', 'teacher', 'parent')),
                student_id TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                diagnosis_profile TEXT DEFAULT 'ASD',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS scheduled_meetings (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                target_student_id TEXT NOT NULL DEFAULT 'all',
                target_label TEXT NOT NULL,
                scheduled_for TEXT NOT NULL,
                ends_at TEXT DEFAULT '',
                meeting_type TEXT NOT NULL DEFAULT 'Live Class',
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        try:
            conn.execute("ALTER TABLE scheduled_meetings ADD COLUMN ends_at TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_hex = salt or os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120_000)
    return f"{salt_hex}${dk.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk.hex(), expected_hex)


def create_user(
    email: str,
    password: str,
    full_name: str,
    role: str,
    student_id: Optional[str] = None,
) -> Dict[str, Any]:
    init_db()
    norm_email = email.strip().lower()
    norm_role = role.strip().lower()
    if norm_role not in {"student", "teacher", "parent"}:
        raise ValueError("Role must be student, teacher, or parent")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters")

    assigned_student_id = student_id.strip() if student_id else None
    if norm_role == "student" and not assigned_student_id:
        assigned_student_id = f"stu-{secrets.token_hex(3)}"

    pw_hash = _hash_password(password)
    with _get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (norm_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists")

        conn.execute(
            "INSERT INTO users (email, password_hash, full_name, role, student_id) VALUES (?, ?, ?, ?, ?)",
            (norm_email, pw_hash, full_name.strip(), norm_role, assigned_student_id),
        )
        if norm_role == "student" and assigned_student_id:
            conn.execute(
                "INSERT OR IGNORE INTO students (student_id, student_name) VALUES (?, ?)",
                (assigned_student_id, full_name.strip()),
            )
        conn.commit()

    # Sync to Supabase if configured in .env
    try:
        from app.db import supabase_store
        if supabase_store.is_configured():
            sb_user = supabase_store.insert_user(norm_email, pw_hash, full_name.strip(), norm_role)
            if norm_role == "student" and assigned_student_id:
                supabase_store.upsert_student(assigned_student_id, full_name.strip(), user_id=sb_user.get("id"))
    except Exception:
        pass

    return {
        "token": secrets.token_urlsafe(24),
        "email": norm_email,
        "role": norm_role,
        "name": full_name.strip(),
        "student_id": assigned_student_id,
    }


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    init_db()
    norm_email = email.strip().lower()
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        return None
    return {
        "token": secrets.token_urlsafe(24),
        "email": row["email"],
        "role": row["role"],
        "name": row["full_name"],
        "student_id": row["student_id"],
    }


def list_registered_students() -> List[Dict[str, str]]:
    init_db()
    with _get_conn() as conn:
        rows = conn.execute("SELECT student_id, student_name FROM students ORDER BY created_at DESC").fetchall()
    return [{"student_id": r["student_id"], "student_name": r["student_name"]} for r in rows]


def list_schedules(student_id: Optional[str] = None) -> List[Dict[str, Any]]:
    init_db()
    with _get_conn() as conn:
        if not student_id:
            rows = conn.execute("SELECT * FROM scheduled_meetings ORDER BY created_at DESC").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM scheduled_meetings WHERE target_student_id = 'all' OR target_student_id = ? ORDER BY created_at DESC",
                (student_id,),
            ).fetchall()
    return [dict(r) for r in rows]


def create_schedule(
    title: str,
    target_student_id: str,
    target_label: str,
    scheduled_for: str,
    ends_at: str = "",
    meeting_type: str = "Live Class",
    notes: str = "",
) -> Dict[str, Any]:
    init_db()
    sched_id = f"sched-{secrets.token_hex(3)}"
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO scheduled_meetings (id, title, target_student_id, target_label, scheduled_for, ends_at, meeting_type, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sched_id, title.strip(), target_student_id, target_label, scheduled_for, ends_at, meeting_type, notes.strip()),
        )
        conn.commit()
    return {
        "id": sched_id,
        "title": title.strip(),
        "target_student_id": target_student_id,
        "target_label": target_label,
        "scheduled_for": scheduled_for,
        "ends_at": ends_at,
        "meeting_type": meeting_type,
        "notes": notes.strip(),
    }


def delete_schedule(schedule_id: str) -> None:
    init_db()
    with _get_conn() as conn:
        conn.execute("DELETE FROM scheduled_meetings WHERE id = ?", (schedule_id,))
        conn.commit()
