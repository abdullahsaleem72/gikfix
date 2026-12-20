"""
GIKFix Authentication, Session & RBAC Module
Implements:
  - Per-user salted PBKDF2-HMAC-SHA256 verification with constant-time compare
  - Strictly parameterized SQL queries (`?` placeholders)
  - Bearer token sessions with server-side logout/revocation
  - Role-based access control helpers for all 5 roles:
    Student, Faculty, Staff, Worker, Admin
Zero external dependencies (pure Python standard library).
"""

import datetime
import hmac
import secrets
import time
from typing import Any, Dict, Iterable, Optional

from .db import get_db_connection, hash_password, make_salted_hash

VALID_ROLES = ("Student", "Faculty", "Staff", "Worker", "Admin")
REPORTER_ROLES = ("Student", "Faculty", "Staff")
SELF_REGISTER_ROLES = {
    "student": "Student",
    "admin": "Admin",
}

# In-memory session store: token -> session dict
SESSIONS: Dict[str, Dict[str, Any]] = {}
SESSION_TTL_SECONDS = 86400 * 7  # 7 days


def normalize_role(role: Optional[str]) -> Optional[str]:
    if not role:
        return None
    cleaned = str(role).strip().lower()
    mapping = {r.lower(): r for r in VALID_ROLES}
    return mapping.get(cleaned)


def build_default_location(user: Dict[str, Any]) -> Dict[str, Any]:
    """Returns a structured summary of the user's saved default location."""
    role = user.get("role", "Student")
    hostel = (user.get("hostel") or "").strip() or None
    room_number = (user.get("room_number") or "").strip() or None
    faculty_building = (user.get("faculty_building") or "").strip() or None
    office_number = (user.get("office_number") or "").strip() or None

    if role == "Student" or (hostel and not faculty_building):
        parts = [p for p in (hostel, f"Room {room_number}" if room_number else None) if p]
        return {
            "scope": "hostel",
            "hostel": hostel,
            "room_number": room_number,
            "faculty_building": faculty_building,
            "office_number": office_number,
            "formatted": ", ".join(parts) if parts else "",
        }
    parts = [p for p in (faculty_building, f"Office {office_number}" if office_number else None) if p]
    return {
        "scope": "faculty",
        "hostel": hostel,
        "room_number": room_number,
        "faculty_building": faculty_building,
        "office_number": office_number,
        "formatted": ", ".join(parts) if parts else "",
    }


def format_user_profile(user: Dict[str, Any]) -> Dict[str, Any]:
    """Canonical public user representation exposed by auth & profile endpoints."""
    uid = user.get("id") if user.get("id") is not None else user.get("user_id")
    profile = {
        "id": uid,
        "user_id": uid,
        "reg_no": user.get("reg_no"),
        "name": user.get("name"),
        "email": user.get("email"),
        "role": user.get("role"),
        "department": user.get("department"),
        "hostel": user.get("hostel"),
        "room_number": user.get("room_number"),
        "faculty_building": user.get("faculty_building"),
        "office_number": user.get("office_number"),
        "created_at": user.get("created_at"),
    }
    profile["default_location"] = build_default_location(profile)
    return profile


def create_session(user: Dict[str, Any]) -> str:
    token = secrets.token_hex(24)
    now = time.time()
    profile = format_user_profile(user)
    SESSIONS[token] = {
        **profile,
        "created_at": now,
        "expires_at": now + SESSION_TTL_SECONDS,
    }
    return token


def sync_user_sessions(user: Dict[str, Any]) -> None:
    """Propagates updated profile fields into any active sessions for that user."""
    uid = user.get("id") if user.get("id") is not None else user.get("user_id")
    profile = format_user_profile(user)
    for sess in SESSIONS.values():
        if sess.get("user_id") == uid:
            sess.update({
                "name": profile["name"],
                "department": profile["department"],
                "hostel": profile["hostel"],
                "room_number": profile["room_number"],
                "faculty_building": profile["faculty_building"],
                "office_number": profile["office_number"],
                "default_location": profile["default_location"],
            })


def get_session(token: str) -> Optional[Dict[str, Any]]:
    if not token or token not in SESSIONS:
        return None
    session = SESSIONS[token]
    if time.time() > session["expires_at"]:
        del SESSIONS[token]
        return None
    return session


def delete_session(token: str) -> bool:
    """Revokes a bearer session token server-side (Logout)."""
    if token and token in SESSIONS:
        del SESSIONS[token]
        return True
    return False


def clear_all_sessions() -> None:
    SESSIONS.clear()


def require_auth(current_user: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Returns a 401 response dict if unauthenticated, otherwise None."""
    if not current_user:
        return {"status": 401, "body": {"error": "Authentication required"}}
    return None


def require_role(
    current_user: Optional[Dict[str, Any]],
    allowed_roles: Iterable[str],
) -> Optional[Dict[str, Any]]:
    """Returns 401 if unauthenticated or 403 if role is not permitted."""
    unauth = require_auth(current_user)
    if unauth:
        return unauth
    allowed = set(allowed_roles)
    if current_user.get("role") not in allowed:
        return {
            "status": 403,
            "body": {"error": "Access denied for your role"},
        }
    return None


def authenticate_user(identifier: str, password: str) -> Optional[Dict[str, Any]]:
    """
    Authenticates by registration/login ID (e.g. 2024471, ADMIN-01) or email.
    Always uses parameterized SQL and constant-time digest comparison.
    """
    ident = str(identifier or "").strip()
    pwd = str(password or "")
    if not ident or not pwd:
        return None

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, reg_no, name, email, role, department,
               hostel, room_number, faculty_building, office_number,
               password_hash, salt, created_at
        FROM users
        WHERE UPPER(reg_no) = UPPER(?) OR LOWER(email) = LOWER(?)
        LIMIT 1
        """,
        (ident, ident),
    )
    user = cur.fetchone()
    conn.close()

    if not user:
        # Constant-work dummy hash to reduce timing side-channel
        hash_password(pwd, "0" * 32)
        return None

    computed = hash_password(pwd, user["salt"])
    if not hmac.compare_digest(computed, user["password_hash"]):
        return None

    return dict(user)


def register_user(
    reg_no: str,
    name: str,
    email: str,
    password: str,
    role: str = "Student",
    department: Optional[str] = None,
    hostel: Optional[str] = None,
    room_number: Optional[str] = None,
    faculty_building: Optional[str] = None,
    office_number: Optional[str] = None,
    require_location: bool = False,
) -> Dict[str, Any]:
    """Registers a new student or admin user with default location metadata."""
    clean_reg = str(reg_no or "").strip()
    clean_name = str(name or "").strip()
    clean_email = str(email or "").strip().lower()
    clean_pwd = str(password or "")
    clean_hostel = str(hostel or "").strip() or None
    clean_room = str(room_number or "").strip() or None
    clean_building = str(faculty_building or "").strip() or None
    clean_office = str(office_number or "").strip() or None

    normalized = normalize_role(role)
    if not normalized:
        return {"success": False, "error": "Invalid role. Choose 'student' or 'admin'."}

    if not clean_reg or not clean_name or not clean_email or len(clean_pwd) < 6:
        return {
            "success": False,
            "error": "ID/reg_no, full name, email, and a password of at least 6 characters are required.",
        }

    if require_location:
        if normalized == "Student":
            if not clean_hostel or not clean_room:
                return {
                    "success": False,
                    "error": "Students must provide their default Hostel and Room Number.",
                }
            clean_building = None
            clean_office = None
        elif normalized == "Admin":
            if not clean_building or not clean_office:
                return {
                    "success": False,
                    "error": "Admins must provide their default Faculty/Admin Building and Office Number.",
                }
            clean_hostel = None
            clean_room = None
            if not department:
                department = clean_building

    pw_hash, salt = make_salted_hash(clean_pwd)
    now_iso = datetime.datetime.now().isoformat()

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO users (
                reg_no, name, email, role, department,
                hostel, room_number, faculty_building, office_number,
                password_hash, salt, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_reg, clean_name, clean_email, normalized, department,
                clean_hostel, clean_room, clean_building, clean_office,
                pw_hash, salt, now_iso,
            ),
        )
        conn.commit()
        user_id = cur.lastrowid
        cur.execute(
            """
            SELECT id, reg_no, name, email, role, department,
                   hostel, room_number, faculty_building, office_number, created_at
            FROM users WHERE id = ?
            """,
            (user_id,),
        )
        created = dict(cur.fetchone())
        conn.close()
        profile = format_user_profile(created)
        return {
            "success": True,
            "user_id": user_id,
            "reg_no": clean_reg,
            "name": clean_name,
            "role": normalized,
            "user": profile,
        }
    except Exception:
        conn.close()
        return {"success": False, "error": "An account with that ID or email already exists."}


def update_user_profile(
    user_id: int,
    name: Optional[str] = None,
    hostel: Optional[str] = None,
    room_number: Optional[str] = None,
    faculty_building: Optional[str] = None,
    office_number: Optional[str] = None,
) -> Dict[str, Any]:
    """Updates an authenticated user's profile & default location metadata."""
    existing = get_user_by_id(user_id)
    if not existing:
        return {"success": False, "error": "User not found."}

    role = existing["role"]
    new_name = str(name).strip() if name is not None and str(name).strip() else existing["name"]
    new_hostel = existing.get("hostel")
    new_room = existing.get("room_number")
    new_building = existing.get("faculty_building")
    new_office = existing.get("office_number")

    if role == "Student":
        if hostel is not None:
            new_hostel = str(hostel).strip() or None
        if room_number is not None:
            new_room = str(room_number).strip() or None
        if not new_hostel or not new_room:
            return {"success": False, "error": "Both Hostel and Room Number are required for Student profiles."}
    else:
        if faculty_building is not None:
            new_building = str(faculty_building).strip() or None
        if office_number is not None:
            new_office = str(office_number).strip() or None
        if hostel is not None:
            new_hostel = str(hostel).strip() or None
        if room_number is not None:
            new_room = str(room_number).strip() or None
        if role == "Admin" and (not new_building or not new_office):
            return {"success": False, "error": "Both Faculty/Admin Building and Office Number are required for Admin profiles."}

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET name = ?, hostel = ?, room_number = ?, faculty_building = ?, office_number = ?
        WHERE id = ?
        """,
        (new_name, new_hostel, new_room, new_building, new_office, user_id),
    )
    conn.commit()
    conn.close()

    updated = get_user_by_id(user_id)
    if updated:
        sync_user_sessions(updated)
        return {"success": True, "user": format_user_profile(updated)}
    return {"success": False, "error": "Failed to reload updated profile."}


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, reg_no, name, email, role, department,
               hostel, room_number, faculty_building, office_number, created_at
        FROM users WHERE id = ?
        """,
        (user_id,),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None
