"""Lightweight Supabase PostgREST client using Python stdlib (no extra packages required)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional


def _load_env_file() -> None:
    root_env = Path(__file__).resolve().parents[3] / ".env"
    if not root_env.exists():
        return
    for line in root_env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_supabase_config() -> tuple[str, str]:
    _load_env_file()
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or ""
    if "paste_your_" in key:
        key = ""
    return url, key


def is_configured() -> bool:
    url, key = get_supabase_config()
    return bool(url and key)


def _request(
    method: str,
    table: str,
    params: Optional[Dict[str, str]] = None,
    payload: Optional[Any] = None,
    prefer: str = "return=representation",
) -> Any:
    url, key = get_supabase_config()
    if not url or not key:
        raise RuntimeError("Supabase credentials not configured")

    qs = f"?{urllib.parse.urlencode(params)}" if params else ""
    endpoint = f"{url}/rest/v1/{table}{qs}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        endpoint,
        data=data,
        method=method,
        headers={
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": prefer,
        },
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else None


def health_check() -> Dict[str, Any]:
    if not is_configured():
        return {"connected": False, "reason": "Missing SUPABASE_SERVICE_ROLE_KEY in .env"}
    try:
        _request("GET", "users", params={"select": "id", "limit": "1"})
        return {"connected": True, "url": get_supabase_config()[0]}
    except Exception as exc:
        return {"connected": False, "reason": str(exc)}


def insert_user(email: str, password_hash: str, full_name: str, role: str) -> Dict[str, Any]:
    rows = _request(
        "POST",
        "users",
        payload={
            "email": email,
            "password_hash": password_hash,
            "full_name": full_name,
            "role": role,
        },
    )
    return rows[0] if rows else {}


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    rows = _request(
        "GET",
        "users",
        params={"email": f"eq.{email}", "select": "*", "limit": "1"},
    )
    return rows[0] if rows else None


def upsert_student(student_code: str, full_name: str, user_id: Optional[str] = None) -> None:
    payload: Dict[str, Any] = {"student_code": student_code, "full_name": full_name}
    if user_id:
        payload["user_id"] = user_id
    _request("POST", "students", params={"on_conflict": "student_code"}, payload=payload)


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
    norm_email = email.strip().lower()
    norm_role = role.strip().lower()
    if norm_role not in {"student", "teacher", "parent"}:
        raise ValueError("Role must be student, teacher, or parent")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters")

    if get_user_by_email(norm_email):
        raise ValueError("An account with this email already exists")

    assigned_student_id = student_id.strip() if student_id else None
    if norm_role == "student" and not assigned_student_id:
        assigned_student_id = f"stu-{secrets.token_hex(3)}"

    pw_hash = _hash_password(password)
    sb_user = insert_user(norm_email, pw_hash, full_name.strip(), norm_role)
    if norm_role == "student" and assigned_student_id:
        upsert_student(assigned_student_id, full_name.strip(), user_id=sb_user.get("id"))

    return {
        "token": secrets.token_urlsafe(24),
        "email": norm_email,
        "role": norm_role,
        "name": full_name.strip(),
        "student_id": assigned_student_id,
    }


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    norm_email = email.strip().lower()
    row = get_user_by_email(norm_email)
    if not row or not _verify_password(password, row.get("password_hash", "")):
        return None
    student_id = None
    if row.get("role") == "student":
        students = _request(
            "GET",
            "students",
            params={"user_id": f"eq.{row['id']}", "select": "student_code", "limit": "1"},
        )
        if students:
            student_id = students[0].get("student_code")
    elif row.get("role") == "parent":
        students = _request(
            "GET",
            "students",
            params={"parent_id": f"eq.{row['id']}", "select": "student_code", "limit": "1"},
        )
        if students:
            student_id = students[0].get("student_code")
    return {
        "token": secrets.token_urlsafe(24),
        "email": row["email"],
        "role": row["role"],
        "name": row["full_name"],
        "student_id": student_id,
        "age": str(row["age"]) if row.get("age") is not None else "",
        "dob": row.get("dob") or "",
        "sensoryMode": row.get("sensory_mode") or "calm",
        "alertThreshold": str(row["alert_threshold"]) if row.get("alert_threshold") is not None else "50",
    }


def get_student_report(student_code: str) -> Dict[str, Any]:
    if not is_configured():
        return {"student_id": student_code, "student_name": student_code, "logs": []}
    try:
        students = _request(
            "GET",
            "students",
            params={"student_code": f"eq.{student_code}", "select": "id,student_code,full_name,diagnosis_profile", "limit": "1"},
        )
        if not students:
            return {"student_id": student_code, "student_name": student_code, "logs": []}
        st = students[0]
        logs = (
            _request(
                "GET",
                "telemetry_logs",
                params={"student_id": f"eq.{st['id']}", "select": "*", "order": "created_at.desc", "limit": "50"},
            )
            or []
        )
        total = len(logs)
        avg_att = round(sum(float(l.get("attention_score", 0)) for l in logs) / total, 1) if total else 0.0
        avg_eng = round(sum(float(l.get("engagement_score", 0)) for l in logs) / total, 1) if total else 0.0
        emotions: Dict[str, int] = {}
        for l in logs:
            em = l.get("emotion_state") or "Neutral"
            emotions[em] = emotions.get(em, 0) + 1
        return {
            "student_id": st["student_code"],
            "student_name": st["full_name"],
            "diagnosis_profile": st.get("diagnosis_profile") or "ASD",
            "frames_analyzed": total,
            "avg_attention_score": avg_att,
            "avg_engagement_score": avg_eng,
            "latest_gaze_state": logs[0].get("gaze_state", "Sensor Idle") if logs else "No telemetry yet",
            "latest_emotion": logs[0].get("emotion_state", "Neutral") if logs else "—",
            "emotion_counts": emotions,
            "recent_logs": logs[:10],
        }
    except Exception:
        return {"student_id": student_code, "student_name": student_code, "logs": []}


def list_students() -> List[Dict[str, str]]:
    if not is_configured():
        return []
    try:
        rows = _request(
            "GET",
            "students",
            params={"select": "student_code,full_name", "order": "created_at.desc"},
        )
        return [
            {"student_id": r["student_code"], "student_name": r["full_name"]}
            for r in (rows or [])
            if r.get("student_code") and r.get("full_name")
        ]
    except Exception:
        return []


def list_schedules(student_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if not is_configured():
        return []
    params: Dict[str, str] = {"select": "*", "order": "created_at.desc"}
    if student_id:
        params["or"] = f"(target_student_id.eq.all,target_student_id.eq.{student_id})"
    rows = _request("GET", "scheduled_meetings", params=params) or []
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "target_student_id": r["target_student_id"],
            "target_label": "All Students" if r["target_student_id"] == "all" else r["target_student_id"],
            "scheduled_for": r["scheduled_for"],
            "ends_at": r.get("ends_at") or "",
            "meeting_type": r["meeting_type"],
            "notes": r.get("notes") or "",
        }
        for r in rows
    ]


def create_schedule(
    title: str,
    target_student_id: str,
    scheduled_for: str,
    ends_at: str = "",
    meeting_type: str = "Live Class",
    notes: str = "",
) -> Dict[str, Any]:
    rows = _request(
        "POST",
        "scheduled_meetings",
        payload={
            "title": title.strip(),
            "target_student_id": target_student_id,
            "scheduled_for": scheduled_for,
            "meeting_type": meeting_type,
            "notes": notes.strip(),
        },
    )
    r = rows[0] if rows else {}
    return {
        "id": r.get("id", ""),
        "title": r.get("title", title.strip()),
        "target_student_id": r.get("target_student_id", target_student_id),
        "target_label": "All Students" if target_student_id == "all" else target_student_id,
        "scheduled_for": r.get("scheduled_for", scheduled_for),
        "ends_at": ends_at,
        "meeting_type": r.get("meeting_type", meeting_type),
        "notes": r.get("notes", notes.strip()),
    }


def delete_schedule(schedule_id: str) -> None:
    _request("DELETE", "scheduled_meetings", params={"id": f"eq.{schedule_id}"}, prefer="return=minimal")
    if not is_configured():
        return []
    try:
        rows = _request(
            "GET",
            "students",
            params={"select": "student_code,full_name", "order": "created_at.desc"},
        )
        return [
            {"student_id": r["student_code"], "student_name": r["full_name"]}
            for r in (rows or [])
            if r.get("student_code") and r.get("full_name")
        ]
    except Exception:
        return []


def update_user_profile(
    email: str,
    full_name: str,
    age: Optional[str] = None,
    dob: Optional[str] = None,
    sensory_mode: Optional[str] = None,
    alert_threshold: Optional[str] = None,
) -> Dict[str, Any]:
    if not is_configured():
        return {"status": "skipped"}
    payload: Dict[str, Any] = {"full_name": full_name.strip()}
    if age is not None and str(age).strip() != "":
        payload["age"] = int(age)
    if dob is not None and dob.strip() != "":
        payload["dob"] = dob.strip()
    if sensory_mode:
        payload["sensory_mode"] = sensory_mode
    if alert_threshold:
        payload["alert_threshold"] = int(alert_threshold)
    rows = _request(
        "PATCH",
        "users",
        params={"email": f"eq.{email.strip().lower()}"},
        payload=payload,
    )
    return rows[0] if rows else payload


def log_intervention(
    student_code: str,
    intervention_code: str,
    intervention_type: str,
    trigger_emotion: str,
    trigger_engagement: float,
    status: str = "ACTIVE",
) -> None:
    if not is_configured():
        return
    try:
        students = _request(
            "GET",
            "students",
            params={"student_code": f"eq.{student_code}", "select": "id", "limit": "1"},
        )
        if not students:
            return
        _request(
            "POST",
            "interventions",
            payload={
                "intervention_code": intervention_code,
                "student_id": students[0]["id"],
                "intervention_type": intervention_type,
                "trigger_emotion": trigger_emotion,
                "trigger_engagement": round(trigger_engagement, 2),
                "status": status,
            },
            prefer="return=minimal",
        )
    except Exception:
        pass


def log_telemetry(
    student_code: str,
    attention_score: float,
    ocular_score: float,
    pose_score: float,
    gaze_state: str,
    is_looking_away: bool,
    ear: float,
    pitch: float,
    yaw: float,
    emotion_state: str,
    emotion_confidence: float,
    engagement_score: float,
    engagement_band: str,
    latency_ms: float,
) -> None:
    if not is_configured():
        return
    try:
        students = _request(
            "GET",
            "students",
            params={"student_code": f"eq.{student_code}", "select": "id", "limit": "1"},
        )
        if not students:
            return
        student_uuid = students[0]["id"]
        _request(
            "POST",
            "telemetry_logs",
            payload={
                "student_id": student_uuid,
                "attention_score": round(attention_score, 2),
                "ocular_score": round(ocular_score, 2),
                "pose_score": round(pose_score, 2),
                "gaze_state": gaze_state,
                "is_looking_away": is_looking_away,
                "ear": round(ear, 4),
                "pitch": round(pitch, 2),
                "yaw": round(yaw, 2),
                "emotion_state": emotion_state,
                "emotion_confidence": round(emotion_confidence, 4),
                "engagement_score": round(engagement_score, 2),
                "engagement_band": engagement_band,
                "pipeline_latency_ms": round(latency_ms, 2),
            },
            prefer="return=minimal",
        )
    except Exception:
        pass
