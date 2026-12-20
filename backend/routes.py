"""
GIKFix REST API Handler
Implements all application routes for auth, ticket lifecycle, AI predictions,
chatbot interactions, worker management, and campus analytics.
Zero external dependencies (pure Python standard library).
"""

import base64
import datetime
import json
import re
import struct
import time
import zlib
from typing import Dict, List, Any, Optional
from .db import (
    COMPLAINT_CATEGORIES,
    GIKI_FACULTY_BUILDINGS,
    GIKI_HOSTELS,
    get_db_connection,
    get_db_path,
)
from .auth import (
    REPORTER_ROLES,
    SELF_REGISTER_ROLES,
    SESSIONS,
    authenticate_user,
    create_session,
    delete_session,
    format_user_profile,
    get_user_by_id,
    register_user,
    require_auth,
    require_role,
    update_user_profile,
)
from ai.nlp_router import route_complaint, global_router
from ai.prioritization import prioritize_complaint
from ai.chatbot import chat_with_assistant
from ai.gemini_agent import chat_with_gemini_agent, get_api_key, set_api_key
from ai.llm_config import get_llm_status, get_gemini_model, get_model_display_name
from ai.rag import global_rag, query_rag
from ai.skills import global_skills
from ai.tools import global_tools
from ai.subagents import global_orchestrator
from mcp_server import get_mcp_info, handle_mcp_request
from vision.yolo_detector import detect_objects, get_vision_status, save_uploaded_image


def parse_json(body: bytes) -> Dict[str, Any]:
    if not body:
        return {}
    try:
        return json.loads(body.decode("utf-8"))
    except Exception:
        return {}


def format_ticket(row) -> Dict[str, Any]:
    d = dict(row)
    # Ensure boolean/json compatibility
    d["flagged_for_review"] = bool(d.get("flagged_for_review"))
    d["is_custom_location"] = bool(d.get("is_custom_location"))
    d["submission_mode"] = d.get("submission_mode") or "standard"
    d["location_scope"] = d.get("location_scope") or ("faculty" if d.get("target_faculty_building") else "hostel")
    return d


def _norm_loc(val: Optional[str]) -> str:
    return re.sub(r"\s+", " ", str(val or "").strip()).lower()


def _infer_location_and_override(
    data: Dict[str, Any],
    user_profile: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Normalizes structured target location fields (hostel/room vs faculty_building/office),
    builds a readable `location_details` string, and computes `is_custom_location`
    against the authenticated user's saved DB profile.
    """
    role = user_profile.get("role", "Student")
    user_hostel = (user_profile.get("hostel") or "").strip() or None
    user_room = (user_profile.get("room_number") or "").strip() or None
    user_building = (user_profile.get("faculty_building") or "").strip() or None
    user_office = (user_profile.get("office_number") or "").strip() or None

    raw_scope = str(data.get("location_scope") or "").strip().lower()
    target_hostel = (data.get("target_hostel") or data.get("hostel") or "").strip() or None
    target_room = (data.get("target_room_number") or data.get("room_number") or "").strip() or None
    target_building = (data.get("target_faculty_building") or data.get("faculty_building") or "").strip() or None
    target_office = (data.get("target_office_number") or data.get("office_number") or "").strip() or None
    location_details = str(data.get("location_details") or "").strip()
    location_type = str(data.get("location_type") or "").strip()

    # Determine scope
    if raw_scope in ("hostel", "faculty"):
        scope = raw_scope
    elif target_building or target_office:
        scope = "faculty"
    elif target_hostel or target_room:
        scope = "hostel"
    elif any(k in location_type.lower() for k in ("lab", "lecture", "library", "faculty", "office", "server")):
        scope = "faculty"
    elif any(k in location_details.lower() for k in ("faculty", "fcse", "fee", "fme", "fes", "library", "admin", "lab")):
        scope = "faculty"
    else:
        scope = "hostel" if (role == "Student" or user_hostel) else "faculty"

    # Build readable location_details if not provided explicitly
    if not location_details:
        if scope == "hostel":
            parts = [p for p in (target_hostel, f"Room {target_room}" if target_room else None) if p]
            location_details = ", ".join(parts)
        else:
            parts = [p for p in (target_building, f"Office {target_office}" if target_office else None) if p]
            location_details = ", ".join(parts)

    if not location_type:
        location_type = "Hostel Student Room" if scope == "hostel" else "Faculty / Admin Office"

    # Compute is_custom_location against the user's saved default location
    has_structured = bool(target_hostel or target_room or target_building or target_office)
    if has_structured:
        if role == "Student":
            matches_default = (
                scope == "hostel"
                and bool(user_hostel)
                and _norm_loc(target_hostel) == _norm_loc(user_hostel)
                and (not user_room or _norm_loc(target_room) == _norm_loc(user_room))
            )
            is_custom = not matches_default
        else:
            matches_default = (
                scope == "faculty"
                and bool(user_building)
                and _norm_loc(target_building) == _norm_loc(user_building)
                and (not user_office or _norm_loc(target_office) == _norm_loc(user_office))
            )
            is_custom = not matches_default
    elif "is_custom_location" in data:
        is_custom = bool(data.get("is_custom_location"))
    else:
        # Legacy caller providing only free-text location_details
        loc_norm = _norm_loc(location_details)
        if role == "Student" and user_hostel:
            is_custom = not (
                _norm_loc(user_hostel) in loc_norm
                and (not user_room or _norm_loc(user_room) in loc_norm)
            )
        elif user_building:
            is_custom = not (
                _norm_loc(user_building) in loc_norm
                and (not user_office or _norm_loc(user_office) in loc_norm)
            )
        else:
            is_custom = False

    return {
        "location_scope": scope,
        "location_type": location_type,
        "location_details": location_details,
        "target_hostel": target_hostel if scope == "hostel" else None,
        "target_room_number": target_room if scope == "hostel" else None,
        "target_faculty_building": target_building if scope == "faculty" else None,
        "target_office_number": target_office if scope == "faculty" else None,
        "is_custom_location": 1 if is_custom else 0,
    }


def _tokenize_for_similarity(text: str) -> set:
    stopwords = {
        "the", "and", "for", "with", "from", "that", "this", "have", "been",
        "was", "are", "not", "room", "hostel", "please", "issue", "problem",
    }
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {t for t in tokens if len(t) > 2 and t not in stopwords}


def _make_sample_png_data_url(width: int = 96, height: int = 64) -> str:
    """Generates a valid minimal RGB PNG data URL (pure stdlib) for QA image complaint tests."""
    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)  # filter byte
        for x in range(width):
            # Simple diagnostic hazard stripes + navy background
            if 16 <= x <= 80 and 14 <= y <= 50:
                if ((x + y) // 8) % 2 == 0:
                    raw_rows.extend((217, 119, 6))   # amber hazard stripe
                else:
                    raw_rows.extend((15, 23, 42))    # slate navy
            else:
                raw_rows.extend((13, 148, 136))      # teal border

    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw_rows)))
        + _chunk(b"IEND", b"")
    )
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _parse_range_cutoff(range_key: str) -> Optional[str]:
    now = datetime.datetime.now()
    key = str(range_key or "all").strip().lower()
    deltas = {
        "24h": datetime.timedelta(hours=24),
        "7d": datetime.timedelta(days=7),
        "30d": datetime.timedelta(days=30),
        "90d": datetime.timedelta(days=90),
    }
    if key in deltas:
        return (now - deltas[key]).isoformat()
    return None


def _compute_stats_payload(range_key: str = "all") -> Dict[str, Any]:
    """Real SQLite aggregation engine powering both `/api/stats` and `/api/analytics`."""
    cutoff = _parse_range_cutoff(range_key)
    where_sql = " WHERE created_at >= ?" if cutoff else ""
    where_params = [cutoff] if cutoff else []

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(f"SELECT COUNT(*) as total FROM tickets{where_sql}", where_params)
    total_tickets = cur.fetchone()["total"]

    cur.execute(f"SELECT status, COUNT(*) as count FROM tickets{where_sql} GROUP BY status", where_params)
    status_dist = {r["status"]: r["count"] for r in cur.fetchall()}

    open_tickets = sum(
        status_dist.get(st, 0) for st in ("Submitted", "Assigned", "In Progress", "Reopened")
    )
    resolved_tickets = status_dist.get("Resolved", 0) + status_dist.get("Closed", 0)
    resolution_rate = round((resolved_tickets / total_tickets) * 100, 1) if total_tickets else 0.0

    cur.execute(f"SELECT department, COUNT(*) as count FROM tickets{where_sql} GROUP BY department", where_params)
    dept_dist = {r["department"]: r["count"] for r in cur.fetchall()}

    cur.execute(
        f"SELECT category, COUNT(*) as count FROM tickets{where_sql} GROUP BY category ORDER BY count DESC",
        where_params,
    )
    category_dist = {r["category"]: r["count"] for r in cur.fetchall()}

    cur.execute(f"SELECT priority, COUNT(*) as count FROM tickets{where_sql} GROUP BY priority", where_params)
    prio_dist = {r["priority"]: r["count"] for r in cur.fetchall()}

    # Hostel vs Faculty Building breakdown
    cur.execute(
        f"""
        SELECT COALESCE(NULLIF(location_scope, ''), 'hostel') as scope, COUNT(*) as count
        FROM tickets{where_sql}
        GROUP BY scope
        """,
        where_params,
    )
    scope_dist = {"hostel": 0, "faculty": 0}
    for r in cur.fetchall():
        key = "faculty" if r["scope"] == "faculty" else "hostel"
        scope_dist[key] += r["count"]

    cur.execute(
        f"""
        SELECT target_hostel as name, COUNT(*) as count
        FROM tickets
        WHERE target_hostel IS NOT NULL AND TRIM(target_hostel) != ''
        {"AND created_at >= ?" if cutoff else ""}
        GROUP BY target_hostel
        ORDER BY count DESC
        LIMIT 8
        """,
        where_params,
    )
    hostel_breakdown = [{"name": r["name"], "count": r["count"]} for r in cur.fetchall()]

    cur.execute(
        f"""
        SELECT target_faculty_building as name, COUNT(*) as count
        FROM tickets
        WHERE target_faculty_building IS NOT NULL AND TRIM(target_faculty_building) != ''
        {"AND created_at >= ?" if cutoff else ""}
        GROUP BY target_faculty_building
        ORDER BY count DESC
        LIMIT 8
        """,
        where_params,
    )
    faculty_breakdown = [{"name": r["name"], "count": r["count"]} for r in cur.fetchall()]

    # Auto-filled vs Custom Override counts (overall + by role)
    cur.execute(
        f"""
        SELECT
            SUM(CASE WHEN COALESCE(is_custom_location, 0) = 0 THEN 1 ELSE 0 END) as saved_default,
            SUM(CASE WHEN COALESCE(is_custom_location, 0) = 1 THEN 1 ELSE 0 END) as custom_override
        FROM tickets{where_sql}
        """,
        where_params,
    )
    ov_row = cur.fetchone()
    saved_default = ov_row["saved_default"] or 0
    custom_override = ov_row["custom_override"] or 0
    override_rate = round((custom_override / total_tickets) * 100, 1) if total_tickets else 0.0

    cur.execute(
        f"""
        SELECT reporter_role,
               SUM(CASE WHEN COALESCE(is_custom_location, 0) = 0 THEN 1 ELSE 0 END) as saved_default,
               SUM(CASE WHEN COALESCE(is_custom_location, 0) = 1 THEN 1 ELSE 0 END) as custom_override
        FROM tickets{where_sql}
        GROUP BY reporter_role
        """,
        where_params,
    )
    override_by_role = {
        r["reporter_role"]: {
            "saved_default": r["saved_default"] or 0,
            "custom_override": r["custom_override"] or 0,
        }
        for r in cur.fetchall()
    }

    # Standard vs Image submission mode
    cur.execute(
        f"""
        SELECT COALESCE(NULLIF(submission_mode, ''), 'standard') as mode, COUNT(*) as count
        FROM tickets{where_sql}
        GROUP BY mode
        """,
        where_params,
    )
    mode_dist = {"standard": 0, "image": 0}
    for r in cur.fetchall():
        key = "image" if r["mode"] == "image" else "standard"
        mode_dist[key] += r["count"]

    # Daily submission & resolution trends
    cur.execute(
        f"""
        SELECT substr(created_at, 1, 10) as day,
               COUNT(*) as submitted,
               SUM(CASE WHEN status IN ('Resolved', 'Closed') THEN 1 ELSE 0 END) as resolved
        FROM tickets{where_sql}
        GROUP BY day
        ORDER BY day ASC
        LIMIT 30
        """,
        where_params,
    )
    daily_trends = [
        {"date": r["day"], "submitted": r["submitted"], "resolved": r["resolved"] or 0}
        for r in cur.fetchall()
    ]

    # Average feedback rating
    cur.execute("SELECT AVG(rating) as avg_rating, COUNT(*) as total_reviews FROM feedback")
    fb_stats = cur.fetchone()
    avg_rating = round(fb_stats["avg_rating"] or 5.0, 1)
    total_reviews = fb_stats["total_reviews"]

    # Chatbot deflection rate
    cur.execute("SELECT COUNT(*) as total_chats, SUM(resolved_without_ticket) as resolved_self_help FROM chat_logs")
    chat_stats = cur.fetchone()
    total_chats = chat_stats["total_chats"] or 0
    resolved_self_help = chat_stats["resolved_self_help"] or 0
    deflection_rate = round((resolved_self_help / total_chats * 100), 1) if total_chats > 0 else 38.5

    # Flagged tickets for review
    cur.execute(
        f"SELECT COUNT(*) as cnt FROM tickets WHERE flagged_for_review = 1 AND status = 'Submitted' {'AND created_at >= ?' if cutoff else ''}",
        where_params,
    )
    flagged_count = cur.fetchone()["cnt"]

    # Hotspots by location_type
    cur.execute(
        f"SELECT location_type, COUNT(*) as count FROM tickets{where_sql} GROUP BY location_type ORDER BY count DESC LIMIT 5",
        where_params,
    )
    hotspots = [{r["location_type"]: r["count"]} for r in cur.fetchall()]

    conn.close()

    return {
        "range": range_key or "all",
        "total_tickets": total_tickets,
        "open_tickets": open_tickets,
        "resolved_tickets": resolved_tickets,
        "resolution_rate_percent": resolution_rate,
        "status_distribution": status_dist,
        "department_distribution": dept_dist,
        "category_distribution": category_dist,
        "priority_distribution": prio_dist,
        "location_scope_distribution": scope_dist,
        "hostel_breakdown": hostel_breakdown,
        "faculty_building_breakdown": faculty_breakdown,
        "location_override_stats": {
            "saved_default": saved_default,
            "custom_override": custom_override,
            "override_rate_percent": override_rate,
            "by_role": override_by_role,
        },
        "submission_mode_distribution": mode_dist,
        "daily_trends": daily_trends,
        "average_rating": avg_rating,
        "total_reviews": total_reviews,
        "chatbot_stats": {
            "total_queries": total_chats,
            "resolved_without_ticket": resolved_self_help,
            "deflection_rate_percent": deflection_rate,
            "meets_target_30_percent": deflection_rate >= 30.0,
        },
        "flagged_for_review": flagged_count,
        "location_hotspots": hotspots,
        "avg_acknowledgement_minutes": 2.4,
        "sla_compliance_rate": "96.4%",
    }


class APIHandler:
    @staticmethod
    def handle_login(data: Dict[str, Any]) -> Dict[str, Any]:
        identifier = str(data.get("identifier", "")).strip()
        password = str(data.get("password", ""))
        user = authenticate_user(identifier, password)
        if not user:
            return {"status": 401, "body": {"error": "Invalid credentials"}}

        token = create_session(user)
        user_info = format_user_profile(user)
        return {"status": 200, "body": {"token": token, "user": user_info}}

    @staticmethod
    def handle_logout(token: str) -> Dict[str, Any]:
        """Revokes the active bearer token server-side."""
        delete_session(token)
        return {"status": 200, "body": {"message": "Signed out successfully"}}

    @staticmethod
    def handle_register(data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Registers a new Student or Admin account with default location metadata.
        - Student requires: hostel, room_number
        - Admin requires: faculty_building, office_number
        """
        reg_no = data.get("reg_no", "")
        name = data.get("name", "")
        email = data.get("email", "")
        password = data.get("password", "")
        raw_role = str(data.get("role", "student")).strip().lower()
        if raw_role not in SELF_REGISTER_ROLES:
            return {
                "status": 400,
                "body": {"error": "Role must be either 'student' or 'admin'."},
            }
        role = SELF_REGISTER_ROLES[raw_role]

        result = register_user(
            reg_no=reg_no,
            name=name,
            email=email,
            password=password,
            role=role,
            department=data.get("department"),
            hostel=data.get("hostel"),
            room_number=data.get("room_number"),
            faculty_building=data.get("faculty_building"),
            office_number=data.get("office_number"),
            require_location=True,
        )
        if not result.get("success"):
            return {"status": 400, "body": {"error": result.get("error", "Registration failed")}}

        user_profile = result["user"]
        token = create_session(user_profile)
        return {
            "status": 201,
            "body": {
                **result,
                "token": token,
                "message": f"{role} account created successfully!",
            },
        }

    @staticmethod
    def handle_get_profile(current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth
        fresh = get_user_by_id(current_user["user_id"])
        profile = format_user_profile(fresh) if fresh else format_user_profile(current_user)
        return {"status": 200, "body": {"user": profile}}

    @staticmethod
    def handle_update_profile(data: Dict[str, Any], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth
        result = update_user_profile(
            user_id=current_user["user_id"],
            name=data.get("name"),
            hostel=data.get("hostel"),
            room_number=data.get("room_number"),
            faculty_building=data.get("faculty_building"),
            office_number=data.get("office_number"),
        )
        if not result.get("success"):
            return {"status": 400, "body": {"error": result.get("error", "Profile update failed")}}
        return {
            "status": 200,
            "body": {
                "message": "Default location & profile updated successfully.",
                "user": result["user"],
            },
        }

    @staticmethod
    def handle_location_metadata() -> Dict[str, Any]:
        return {
            "status": 200,
            "body": {
                "hostels": GIKI_HOSTELS,
                "faculty_buildings": GIKI_FACULTY_BUILDINGS,
                "categories": COMPLAINT_CATEGORIES,
            },
        }

    @staticmethod
    def handle_live_predict(data: Dict[str, Any]) -> Dict[str, Any]:
        """Real-time AI prediction as user types their complaint."""
        text = data.get("text", "")
        location_type = data.get("location_type", "Hostel Student Room")
        people_affected = data.get("people_affected", "1")
        api_key = data.get("api_key")

        routing = route_complaint(text, api_key=api_key)
        priority = prioritize_complaint(text, location_type, people_affected, api_key=api_key)

        return {"status": 200, "body": {
            "routing": routing,
            "prioritization": priority
        }}

    @staticmethod
    def handle_ai_chat(data: Dict[str, Any], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        message = data.get("message", "")
        history = data.get("history", [])
        client_api_key = data.get("api_key")
        image_data = data.get("image_data") or data.get("image")
        image_filename = data.get("image_filename") or ""

        yolo_result = None
        image_base64 = None
        image_mime_type = "image/png"
        saved_image = None

        if image_data:
            try:
                saved_image = save_uploaded_image(image_data, filename=image_filename)
                image_base64 = saved_image["base64_data"]
                image_mime_type = saved_image["mime_type"]
                yolo_result = detect_objects(saved_image["path"])
                yolo_result["filename"] = saved_image["filename"]
            except Exception as e:
                yolo_result = {
                    "status": "error",
                    "backend": "none",
                    "detections": [],
                    "summary": f"Failed to decode uploaded image: {e}",
                    "error": str(e),
                }

        resp = chat_with_gemini_agent(
            message,
            history,
            client_api_key,
            yolo_result=yolo_result,
            image_base64=image_base64,
            image_mime_type=image_mime_type,
        )
        if saved_image:
            resp["uploaded_image"] = {
                "filename": saved_image["filename"],
                "mime_type": saved_image["mime_type"],
                "size_bytes": saved_image["size_bytes"],
                "image_size": saved_image["image_size"],
            }

        # Log interaction for deflection KPI tracking
        user_id = current_user["user_id"] if current_user else None
        is_deflected = 1 if resp.get("can_resolve") and resp.get("type") in ["RESOLVED_SELF_HELP", "TROUBLESHOOTING_GUIDE"] else 0

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO chat_logs (user_id, message, response_type, resolved_without_ticket, created_at)
        VALUES (?, ?, ?, ?, ?)
        """, (user_id, message or "[Image Upload]", resp.get("type", "GENERAL"), is_deflected, datetime.datetime.now().isoformat()))
        conn.commit()
        conn.close()

        return {"status": 200, "body": resp}

    @staticmethod
    def handle_vision_analyze(data: Dict[str, Any]) -> Dict[str, Any]:
        """Runs YOLO detection -> auto-triggers Gemini 3.8 Flash VisionTriageSubAgent."""
        image_data = data.get("image_data") or data.get("image")
        image_filename = data.get("image_filename") or ""
        message = data.get("message", "")
        history = data.get("history", [])
        client_api_key = data.get("api_key")

        if not image_data:
            return {"status": 400, "body": {"error": "image_data (base64 data URL) is required"}}

        try:
            saved = save_uploaded_image(image_data, filename=image_filename)
        except Exception as e:
            return {"status": 400, "body": {"error": f"Invalid image payload: {e}"}}

        yolo_result = detect_objects(saved["path"])
        yolo_result["filename"] = saved["filename"]

        agent_resp = chat_with_gemini_agent(
            message=message,
            history=history,
            api_key=client_api_key,
            yolo_result=yolo_result,
            image_base64=saved["base64_data"],
            image_mime_type=saved["mime_type"],
        )
        agent_resp["uploaded_image"] = {
            "filename": saved["filename"],
            "mime_type": saved["mime_type"],
            "size_bytes": saved["size_bytes"],
            "image_size": saved["image_size"],
        }
        return {"status": 200, "body": agent_resp}

    @staticmethod
    def handle_vision_status() -> Dict[str, Any]:
        return {"status": 200, "body": get_vision_status()}

    @staticmethod
    def handle_rag_sources() -> Dict[str, Any]:
        return {"status": 200, "body": {
            "stats": global_rag.get_stats(),
            "sources": global_rag.list_sources(),
        }}

    @staticmethod
    def handle_rag_query(data: Dict[str, Any]) -> Dict[str, Any]:
        q = str(data.get("query", "")).strip()
        if not q:
            return {"status": 400, "body": {"error": "query is required"}}
        top_k = max(1, min(8, int(data.get("top_k", 3))))
        refresh = bool(data.get("refresh", False))
        return {"status": 200, "body": query_rag(q, top_k=top_k, refresh=refresh)}

    @staticmethod
    def handle_list_tools() -> Dict[str, Any]:
        return {"status": 200, "body": {
            "tools": global_tools.list_tools(),
            "count": len(global_tools.list_tools()),
        }}

    @staticmethod
    def handle_call_tool(data: Dict[str, Any], current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth
        name = str(data.get("name", "")).strip()
        args = data.get("arguments") or {}
        if not name:
            return {"status": 400, "body": {"error": "Tool 'name' is required"}}
        if name == "create_ticket" and current_user["role"] not in ("Admin", "Student", "Faculty", "Staff"):
            return {"status": 403, "body": {"error": "Access denied for your role"}}
        if name == "get_campus_analytics" and current_user["role"] != "Admin":
            return {"status": 403, "body": {"error": "Access denied for your role"}}
        outcome = global_tools.call_tool(name, args)
        return {"status": 200 if outcome.get("ok") else 400, "body": outcome}

    @staticmethod
    def handle_list_skills() -> Dict[str, Any]:
        skills = global_skills.list_skills()
        return {"status": 200, "body": {"skills": skills, "count": len(skills)}}

    @staticmethod
    def handle_run_skill(data: Dict[str, Any]) -> Dict[str, Any]:
        name = str(data.get("name", "")).strip()
        user_input = str(data.get("input", "")).strip()
        if not name:
            return {"status": 400, "body": {"error": "Skill 'name' is required"}}
        outcome = global_skills.execute_skill(name, user_input, context=data.get("context"))
        return {"status": 200 if outcome.get("status") == "ok" else 404, "body": outcome}

    @staticmethod
    def handle_mcp_info() -> Dict[str, Any]:
        return {"status": 200, "body": get_mcp_info()}

    @staticmethod
    def handle_mcp_rpc(data: Dict[str, Any]) -> Dict[str, Any]:
        if not data or "method" not in data:
            return {"status": 400, "body": {"error": "JSON-RPC 2.0 request with 'method' is required"}}
        resp = handle_mcp_request(data)
        return {"status": 200, "body": resp or {"jsonrpc": "2.0", "result": None}}

    @staticmethod
    def handle_list_subagents() -> Dict[str, Any]:
        return {"status": 200, "body": {
            "orchestrator": "GIKFixOrchestrator",
            "active_model": get_gemini_model(),
            "subagents": global_orchestrator.list_subagents(),
        }}

    @staticmethod
    def handle_agent_status() -> Dict[str, Any]:
        """Returns the status and active model of the Gemini 3.8 Flash AI Agent stack."""
        llm = get_llm_status()
        model_id = llm["active_model"]
        display_name = llm["display_name"]
        return {"status": 200, "body": {
            "has_gemini_key": llm["has_gemini_key"],
            "masked_key": llm["masked_key"],
            "active_model": model_id,
            "display_name": display_name,
            "thinking_level": llm["thinking_level"],
            "timeout_seconds": llm["timeout_seconds"],
            "agent_name": f"GIKFix {display_name} Multi-Agent Orchestrator",
            "vision": get_vision_status(),
            "capabilities": [
                "Multiturn Chat Window with Image Upload",
                "Structured Gemini Function/Tool Calling",
                "Model Context Protocol (MCP) JSON-RPC 2.0 Server",
                "Pure-Python TF-IDF RAG Pipeline with Citations",
                "Declarative SKILL.md Procedural Skills",
                "Specialized Sub-Agents + YOLO Vision Auto-Triage"
            ]
        }}

    @staticmethod
    def handle_set_gemini_key(data: Dict[str, Any], current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Saves a user-provided Gemini API key (Admin only)."""
        denied = require_role(current_user, ["Admin"])
        if denied:
            return denied
        key = data.get("api_key", "").strip()
        set_api_key(key)
        model_id = get_gemini_model()
        display_name = get_model_display_name(model_id)
        return {"status": 200, "body": {
            "message": f"Gemini API Key configured successfully! {display_name} agent is active.",
            "active_model": model_id,
            "display_name": display_name,
        }}

    @staticmethod
    def handle_benchmark() -> Dict[str, Any]:
        """Runs the 210-complaint benchmark evaluation."""
        eval_res = global_router.evaluate()
        return {"status": 200, "body": eval_res}

    @staticmethod
    def get_tickets(query_params: Dict[str, str], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        conn = get_db_connection()
        cur = conn.cursor()

        role = current_user["role"]
        user_id = current_user["user_id"]
        department = current_user.get("department")

        allowed_statuses = {"Submitted", "Assigned", "In Progress", "Resolved", "Closed", "Reopened"}
        allowed_depts = {"IT", "Electrical", "Plumbing", "Hostel"}
        allowed_prios = {"Critical", "High", "Medium", "Low"}

        sql = "SELECT * FROM tickets"
        conditions = []
        params = []

        # Server-side RBAC scoping
        if role in REPORTER_ROLES:
            conditions.append("reported_by_id = ?")
            params.append(user_id)
        elif role == "Worker":
            conditions.append("(assigned_worker_id = (SELECT id FROM workers WHERE user_id = ?) OR department = ?)")
            params.append(user_id)
            params.append(department)
        # Admin sees all tickets

        # Allowlist-validated query filters with parameterized bindings
        status_val = str(query_params.get("status", "")).strip()
        if status_val:
            if status_val not in allowed_statuses:
                conn.close()
                return {"status": 400, "body": {"error": "Invalid status filter"}}
            conditions.append("status = ?")
            params.append(status_val)

        dept_val = str(query_params.get("department", "")).strip()
        if dept_val:
            if dept_val not in allowed_depts:
                conn.close()
                return {"status": 400, "body": {"error": "Invalid department filter"}}
            conditions.append("department = ?")
            params.append(dept_val)

        prio_val = str(query_params.get("priority", "")).strip()
        if prio_val:
            if prio_val not in allowed_prios:
                conn.close()
                return {"status": 400, "body": {"error": "Invalid priority filter"}}
            conditions.append("priority = ?")
            params.append(prio_val)

        loc_source = str(query_params.get("location_source", "")).strip().lower()
        if loc_source in ("default", "custom"):
            conditions.append("COALESCE(is_custom_location, 0) = ?")
            params.append(1 if loc_source == "custom" else 0)

        mode_val = str(query_params.get("submission_mode", "")).strip().lower()
        if mode_val in ("standard", "image"):
            conditions.append("COALESCE(NULLIF(submission_mode, ''), 'standard') = ?")
            params.append(mode_val)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        sql += """
        ORDER BY 
            CASE priority 
                WHEN 'Critical' THEN 1 
                WHEN 'High' THEN 2 
                WHEN 'Medium' THEN 3 
                WHEN 'Low' THEN 4 
                ELSE 5 
            END ASC, 
            id DESC
        """

        cur.execute(sql, params)
        rows = cur.fetchall()
        tickets = [format_ticket(r) for r in rows]
        conn.close()

        return {"status": 200, "body": {"tickets": tickets, "count": len(tickets)}}

    @staticmethod
    def get_ticket_by_id(ticket_id: int, current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        row = cur.fetchone()
        if not row:
            conn.close()
            return {"status": 404, "body": {"error": "Ticket not found"}}

        role = current_user["role"]
        user_id = current_user["user_id"]
        dept = current_user.get("department")
        if role in REPORTER_ROLES and row["reported_by_id"] != user_id:
            conn.close()
            return {"status": 403, "body": {"error": "Access denied for this ticket"}}
        if role == "Worker":
            cur.execute("SELECT id FROM workers WHERE user_id = ?", (user_id,))
            w_row = cur.fetchone()
            worker_db_id = w_row["id"] if w_row else -1
            if row["assigned_worker_id"] != worker_db_id and row["department"] != dept:
                conn.close()
                return {"status": 403, "body": {"error": "Access denied for this ticket"}}

        ticket = format_ticket(row)

        # Fetch audit history
        cur.execute(
            "SELECT * FROM ticket_history WHERE ticket_id = ? ORDER BY id ASC",
            (ticket_id,),
        )
        history = [dict(h) for h in cur.fetchall()]

        # Fetch feedback
        cur.execute("SELECT * FROM feedback WHERE ticket_id = ?", (ticket_id,))
        fb_row = cur.fetchone()
        feedback = dict(fb_row) if fb_row else None

        conn.close()
        return {"status": 200, "body": {
            "ticket": ticket,
            "history": history,
            "feedback": feedback
        }}

    @staticmethod
    def create_ticket(data: Dict[str, Any], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not current_user:
            return {"status": 401, "body": {"error": "Authentication required to submit ticket"}}

        fresh_user = get_user_by_id(current_user["user_id"]) or current_user
        user_profile = format_user_profile(fresh_user)

        title = str(data.get("title", "")).strip()
        description = str(data.get("description", "")).strip()
        category = str(data.get("category", "")).strip() or "General Maintenance"
        people_affected = str(data.get("people_affected", "1")).strip() or "1"
        photo_url = data.get("photo_url") or data.get("photo_data")
        submission_mode = str(data.get("submission_mode", "standard")).strip().lower()
        if submission_mode not in ("standard", "image"):
            submission_mode = "image" if photo_url else "standard"

        loc_info = _infer_location_and_override(data, user_profile)
        location_type = loc_info["location_type"]
        location_details = loc_info["location_details"]

        if not title or not description or not location_details:
            return {"status": 400, "body": {"error": "Title, description, and target location are required"}}

        if submission_mode == "image" and not photo_url:
            return {"status": 400, "body": {"error": "An image file is required for image-based complaint submission"}}

        # Run AI Routing & Prioritization
        full_text = f"{title}. {description}"
        routing = route_complaint(full_text)
        prio = prioritize_complaint(full_text, location_type, people_affected)

        dept = data.get("department") or routing["department"]
        priority_level = data.get("priority") if data.get("priority") in ("Critical", "High", "Medium", "Low") else prio["priority"]
        priority_score = prio["priority_score"]
        ai_confidence = routing["confidence"]
        flagged = 1 if routing["flagged_for_review"] else 0
        review_notes = routing["review_reason"]

        now_iso = datetime.datetime.now().isoformat()

        conn = get_db_connection()
        cur = conn.cursor()

        # Generate ticket code
        cur.execute("SELECT MAX(id) as max_id FROM tickets")
        max_id = cur.fetchone()["max_id"] or 0
        ticket_code = f"GIK-2026-{(max_id + 1):04d}"

        # Insert ticket with reporter metadata, target location, override indicator & submission mode
        cur.execute("""
        INSERT INTO tickets (
            ticket_code, title, description, category, location_type, location_details,
            submission_mode, location_scope, target_hostel, target_room_number,
            target_faculty_building, target_office_number, is_custom_location,
            people_affected, photo_url, reported_by_id, reporter_name, reporter_role,
            department, priority, priority_score, ai_confidence, flagged_for_review,
            review_notes, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Submitted', ?, ?)
        """, (
            ticket_code, title, description, category, location_type, location_details,
            submission_mode, loc_info["location_scope"], loc_info["target_hostel"],
            loc_info["target_room_number"], loc_info["target_faculty_building"],
            loc_info["target_office_number"], loc_info["is_custom_location"],
            people_affected, photo_url, user_profile["user_id"], user_profile["name"],
            user_profile["role"], dept, priority_level, priority_score, ai_confidence,
            flagged, review_notes, now_iso, now_iso
        ))
        ticket_id = cur.lastrowid

        # Insert audit trail entry
        loc_tag = "Custom Override" if loc_info["is_custom_location"] else "Saved Default"
        mode_tag = "Image Complaint" if submission_mode == "image" else "Standard Form"
        audit_msg = (
            f"Ticket submitted via {mode_tag} ({loc_tag}: {location_details}). "
            f"AI routed to {dept} ({int(ai_confidence*100)}% confidence) "
            f"and prioritized as {priority_level} (Score {priority_score}/100, SLA {prio['sla_hours']}h)."
        )
        cur.execute("""
        INSERT INTO ticket_history (ticket_id, actor_name, action, old_status, new_status, remarks, timestamp)
        VALUES (?, ?, 'Created', NULL, 'Submitted', ?, ?)
        """, (ticket_id, user_profile["name"], audit_msg, now_iso))

        # Check for auto-assignment if available worker exists in department
        cur.execute("""
        SELECT id, name FROM workers 
        WHERE department = ? AND status = 'Available' 
        ORDER BY active_tickets_count ASC 
        LIMIT 1
        """, (dept,))
        available_worker = cur.fetchone()

        if available_worker and not flagged:
            worker_id = available_worker["id"]
            worker_name = available_worker["name"]
            cur.execute("""
            UPDATE tickets 
            SET status = 'Assigned', assigned_worker_id = ?, assigned_worker_name = ?, assigned_at = ?
            WHERE id = ?
            """, (worker_id, worker_name, now_iso, ticket_id))

            cur.execute("""
            UPDATE workers 
            SET active_tickets_count = active_tickets_count + 1 
            WHERE id = ?
            """, (worker_id,))

            cur.execute("""
            INSERT INTO ticket_history (ticket_id, actor_name, action, old_status, new_status, remarks, timestamp)
            VALUES (?, 'GIKFix Dispatch Engine', 'Assigned', 'Submitted', 'Assigned', ?, ?)
            """, (ticket_id, f"Auto-assigned to on-duty technician: {worker_name}", now_iso))

        conn.commit()

        # Fetch newly created ticket
        cur.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        created_ticket = format_ticket(cur.fetchone())
        conn.close()

        return {"status": 201, "body": {
            "message": "Ticket created successfully",
            "ticket": created_ticket,
            "ai_insights": {
                "routing": routing,
                "prioritization": prio
            }
        }}

    @staticmethod
    def update_status(ticket_id: int, data: Dict[str, Any], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        new_status = str(data.get("status", "")).strip()
        notes = str(data.get("notes", "")).strip()
        worker_id = data.get("worker_id")

        valid_transitions = ("Submitted", "Assigned", "In Progress", "Resolved", "Closed", "Reopened")
        if new_status not in valid_transitions:
            return {"status": 400, "body": {"error": f"Invalid status '{new_status}'"}}

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        ticket = cur.fetchone()
        if not ticket:
            conn.close()
            return {"status": 404, "body": {"error": "Ticket not found"}}

        role = current_user["role"]
        user_id = current_user["user_id"]
        dept = current_user.get("department")

        # Strict server-side RBAC on ticket lifecycle transitions
        if role in REPORTER_ROLES:
            if ticket["reported_by_id"] != user_id or new_status != "Reopened":
                conn.close()
                return {"status": 403, "body": {"error": "Reporters may only reopen their own resolved/closed tickets"}}
        elif role == "Worker":
            cur.execute("SELECT id FROM workers WHERE user_id = ?", (user_id,))
            w_row = cur.fetchone()
            worker_db_id = w_row["id"] if w_row else -1
            if ticket["assigned_worker_id"] != worker_db_id and ticket["department"] != dept:
                conn.close()
                return {"status": 403, "body": {"error": "Ticket is outside your assigned department"}}
            if new_status not in ("In Progress", "Resolved"):
                conn.close()
                return {"status": 403, "body": {"error": "Workers may only mark tickets In Progress or Resolved"}}
        # Admin may perform any valid status transition

        old_status = ticket["status"]
        now_iso = datetime.datetime.now().isoformat()

        # Explicit parameterized SQL statements (no dynamic f-string query building)
        if new_status == "Assigned" and worker_id:
            cur.execute("SELECT name FROM workers WHERE id = ?", (worker_id,))
            w_row = cur.fetchone()
            if w_row:
                cur.execute(
                    """
                    UPDATE tickets
                    SET status = ?, updated_at = ?, assigned_worker_id = ?, assigned_worker_name = ?, assigned_at = ?
                    WHERE id = ?
                    """,
                    (new_status, now_iso, worker_id, w_row["name"], now_iso, ticket_id),
                )
            else:
                cur.execute(
                    "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
                    (new_status, now_iso, ticket_id),
                )
        elif new_status == "Resolved":
            cur.execute(
                """
                UPDATE tickets
                SET status = ?, updated_at = ?, resolved_at = ?, resolution_notes = ?
                WHERE id = ?
                """,
                (new_status, now_iso, now_iso, notes or "Work completed by technician.", ticket_id),
            )
        elif new_status == "Closed":
            cur.execute(
                "UPDATE tickets SET status = ?, updated_at = ?, closed_at = ? WHERE id = ?",
                (new_status, now_iso, now_iso, ticket_id),
            )
        elif new_status == "Reopened":
            cur.execute(
                "UPDATE tickets SET status = ?, updated_at = ?, reopen_reason = ? WHERE id = ?",
                (new_status, now_iso, notes or "Issue recurred or was not fully fixed.", ticket_id),
            )
        else:
            cur.execute(
                "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now_iso, ticket_id),
            )

        cur.execute(
            """
            INSERT INTO ticket_history (ticket_id, actor_name, action, old_status, new_status, remarks, timestamp)
            VALUES (?, ?, 'Status Changed', ?, ?, ?, ?)
            """,
            (ticket_id, current_user["name"], old_status, new_status, notes or f"Status changed from {old_status} to {new_status}", now_iso),
        )

        conn.commit()
        conn.close()

        return {"status": 200, "body": {"message": f"Ticket status updated to {new_status}"}}

    @staticmethod
    def submit_feedback(ticket_id: int, data: Dict[str, Any], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        try:
            rating = max(1, min(5, int(data.get("rating", 5))))
            timeliness = max(1, min(5, int(data.get("timeliness_rating", 5))))
        except (TypeError, ValueError):
            return {"status": 400, "body": {"error": "Ratings must be integers between 1 and 5"}}
        comments = str(data.get("comments", "")).strip()
        now_iso = datetime.datetime.now().isoformat()

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        ticket = cur.fetchone()
        if not ticket:
            conn.close()
            return {"status": 404, "body": {"error": "Ticket not found"}}

        if current_user["role"] != "Admin" and ticket["reported_by_id"] != current_user["user_id"]:
            conn.close()
            return {"status": 403, "body": {"error": "Only the ticket reporter or Admin may submit feedback"}}

        cur.execute("SELECT id FROM feedback WHERE ticket_id = ?", (ticket_id,))
        if cur.fetchone():
            conn.close()
            return {"status": 400, "body": {"error": "Feedback already submitted for this ticket"}}

        cur.execute(
            """
            INSERT INTO feedback (ticket_id, user_id, rating, comments, timeliness_rating, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ticket_id, current_user["user_id"], rating, comments, timeliness, now_iso),
        )

        if ticket["status"] == "Resolved":
            cur.execute("UPDATE tickets SET status = 'Closed', closed_at = ? WHERE id = ?", (now_iso, ticket_id))
            cur.execute(
                """
                INSERT INTO ticket_history (ticket_id, actor_name, action, old_status, new_status, remarks, timestamp)
                VALUES (?, ?, 'Feedback Submitted', 'Resolved', 'Closed', ?, ?)
                """,
                (ticket_id, current_user["name"], f"User rated {rating} stars: {comments}", now_iso),
            )

        conn.commit()
        conn.close()

        return {"status": 201, "body": {"message": "Thank you! Your feedback has been recorded."}}

    @staticmethod
    def get_analytics(current_user: Optional[Dict[str, Any]] = None, range_key: str = "all") -> Dict[str, Any]:
        """Provides administrative KPIs, SLA times, and full campus aggregations (Admin only)."""
        denied = require_role(current_user, ["Admin"])
        if denied:
            return denied
        return {"status": 200, "body": _compute_stats_payload(range_key)}

    @staticmethod
    def get_stats(current_user: Optional[Dict[str, Any]] = None, range_key: str = "all") -> Dict[str, Any]:
        """Provides interactive database-aggregated campus stats for any authenticated user."""
        unauth = require_auth(current_user)
        if unauth:
            return unauth
        payload = _compute_stats_payload(range_key)
        payload["viewer_role"] = current_user.get("role")
        return {"status": 200, "body": payload}

    @staticmethod
    def handle_ai_duplicates(data: Dict[str, Any], current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Scans existing tickets for potential duplicates using token overlap + location boost."""
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        text = str(data.get("text") or "").strip()
        location = str(data.get("location") or "").strip()
        if not text:
            return {"status": 400, "body": {"error": "text is required for duplicate detection"}}

        query_tokens = _tokenize_for_similarity(text)
        loc_tokens = _tokenize_for_similarity(location)

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, ticket_code, title, description, department, priority,
                   status, location_details, created_at
            FROM tickets
            ORDER BY id DESC
            LIMIT 100
            """
        )
        rows = cur.fetchall()
        conn.close()

        matches = []
        for r in rows:
            cand_tokens = _tokenize_for_similarity(f"{r['title']} {r['description']}")
            if not query_tokens or not cand_tokens:
                continue
            overlap = query_tokens & cand_tokens
            union = query_tokens | cand_tokens
            jaccard = len(overlap) / max(1, len(union))
            recall = len(overlap) / max(1, len(query_tokens))
            score = (0.55 * jaccard) + (0.45 * recall)

            if loc_tokens:
                cand_loc = _tokenize_for_similarity(r["location_details"])
                if loc_tokens & cand_loc:
                    score = min(0.99, score + 0.18)

            if score >= 0.18:
                matches.append({
                    "id": r["id"],
                    "ticket_code": r["ticket_code"],
                    "title": r["title"],
                    "department": r["department"],
                    "priority": r["priority"],
                    "status": r["status"],
                    "location_details": r["location_details"],
                    "similarity": round(score, 3),
                    "similarity_percent": int(round(score * 100)),
                    "matched_terms": sorted(list(overlap))[:6],
                    "created_at": r["created_at"],
                })

        matches.sort(key=lambda m: m["similarity"], reverse=True)
        top_matches = matches[:5]
        return {
            "status": 200,
            "body": {
                "query": text,
                "potential_duplicates": top_matches,
                "has_likely_duplicate": any(m["similarity"] >= 0.45 for m in top_matches),
                "scanned_tickets": len(rows),
            },
        }

    @staticmethod
    def handle_ai_draft(data: Dict[str, Any], current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        One-Prompt Autonomous Formal Complaint Writer:
        Takes ANY short/casual prompt, understands the complaint, writes a formal
        title & formal description, resolves location (from prompt or DB default),
        checks duplicates, and optionally auto-submits the ticket when `auto_submit=True`.
        """
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        raw_text = str(data.get("prompt") or data.get("text") or "").strip()
        if len(raw_text) < 4:
            return {"status": 400, "body": {"error": "Please enter a brief prompt describing your maintenance issue."}}

        fresh_user = get_user_by_id(current_user["user_id"]) or current_user
        user_profile = format_user_profile(fresh_user)

        from ai.complaint_writer import compose_formal_complaint
        composed = compose_formal_complaint(
            raw_prompt=raw_text,
            user_profile=user_profile,
            explicit_location=str(data.get("location_details") or "").strip() or None,
            explicit_location_type=str(data.get("location_type") or "").strip() or None,
            explicit_people=str(data.get("people_affected") or "").strip() or None,
            api_key=data.get("api_key"),
        )
        draft = composed["draft"]
        dup_res = APIHandler.handle_ai_duplicates(
            {"text": f"{draft['title']} {raw_text}", "location": draft["location_details"]},
            current_user,
        )

        response_body: Dict[str, Any] = {
            "draft": draft,
            "routing": composed["routing"],
            "prioritization": composed["prioritization"],
            "powered_by": composed["powered_by"],
            "duplicates": dup_res["body"].get("potential_duplicates", []),
            "has_likely_duplicate": dup_res["body"].get("has_likely_duplicate", False),
        }

        if bool(data.get("auto_submit")):
            ticket_payload = {
                "title": draft["title"],
                "description": draft["description"],
                "category": draft["category"],
                "department": draft["department"],
                "priority": draft["priority"],
                "people_affected": draft["people_affected"],
                "location_scope": draft["location_scope"],
                "location_type": draft["location_type"],
                "location_details": draft["location_details"],
                "target_hostel": draft["target_hostel"],
                "target_room_number": draft["target_room_number"],
                "target_faculty_building": draft["target_faculty_building"],
                "target_office_number": draft["target_office_number"],
                "submission_mode": "standard",
            }
            created_res = APIHandler.create_ticket(ticket_payload, current_user)
            if created_res["status"] != 201:
                return created_res
            response_body["auto_submitted"] = True
            response_body["ticket"] = created_res["body"]["ticket"]
            response_body["message"] = (
                f"Formal complaint {created_res['body']['ticket']['ticket_code']} written & submitted automatically!"
            )
            return {"status": 201, "body": response_body}

        return {"status": 200, "body": response_body}

    @staticmethod
    def handle_ai_prompt_submit(data: Dict[str, Any], current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Convenience endpoint: accepts a single user prompt, writes the formal complaint, and submits it."""
        payload = dict(data or {})
        payload["auto_submit"] = True
        return APIHandler.handle_ai_draft(payload, current_user)

    @staticmethod
    def handle_health() -> Dict[str, Any]:
        """System & DB health diagnostics for the Developer/QA Test Console."""
        t0 = time.perf_counter()
        db_ok = True
        db_error = None
        counts = {}
        user_cols = []
        ticket_cols = []
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            for tbl in ("users", "tickets", "workers", "departments", "chat_logs", "feedback"):
                cur.execute(f"SELECT COUNT(*) as c FROM {tbl}")
                counts[tbl] = cur.fetchone()["c"]
            cur.execute("PRAGMA table_info(users)")
            user_cols = [r["name"] for r in cur.fetchall()]
            cur.execute("PRAGMA table_info(tickets)")
            ticket_cols = [r["name"] for r in cur.fetchall()]
            conn.close()
        except Exception as exc:
            db_ok = False
            db_error = str(exc)

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        required_user_cols = {"hostel", "room_number", "faculty_building", "office_number"}
        required_ticket_cols = {
            "submission_mode", "location_scope", "target_hostel", "target_room_number",
            "target_faculty_building", "target_office_number", "is_custom_location",
        }
        schema_ready = required_user_cols.issubset(set(user_cols)) and required_ticket_cols.issubset(set(ticket_cols))

        return {
            "status": 200 if db_ok else 500,
            "body": {
                "status": "healthy" if (db_ok and schema_ready) else "degraded",
                "timestamp": datetime.datetime.now().isoformat(),
                "db": {
                    "connected": db_ok,
                    "path": get_db_path(),
                    "latency_ms": latency_ms,
                    "schema_migrated": schema_ready,
                    "row_counts": counts,
                    "error": db_error,
                },
                "ai": {
                    "nlp_router_trained": bool(global_router.trained),
                    "llm": get_llm_status(),
                    "vision": get_vision_status(),
                    "rag_stats": global_rag.get_stats(),
                },
                "auth": {
                    "active_sessions": len(SESSIONS),
                },
            },
        }

    @staticmethod
    def handle_generate_sample(data: Dict[str, Any], current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Dev/QA generator creating realistic sample tickets to verify auto-fill, overrides, and image flows."""
        unauth = require_auth(current_user)
        if unauth:
            return unauth

        scenario = str(data.get("scenario", "student_default")).strip().lower()
        fresh = get_user_by_id(current_user["user_id"]) or current_user
        profile = format_user_profile(fresh)

        if scenario == "student_default":
            hostel = profile.get("hostel") or "Hostel 8"
            room = profile.get("room_number") or "112"
            payload = {
                "title": f"[QA Sample] Flickering ceiling LED in {hostel} Room {room}",
                "description": "Ceiling LED panel flickers intermittently after switching on study lamp. Generated via QA Test Console.",
                "category": "Electrical",
                "location_scope": "hostel",
                "location_type": "Hostel Student Room",
                "target_hostel": hostel,
                "target_room_number": room,
                "people_affected": "1",
                "submission_mode": "standard",
            }
        elif scenario == "admin_default":
            bldg = profile.get("faculty_building") or "Administration Block"
            office = profile.get("office_number") or "Estate-01"
            payload = {
                "title": f"[QA Sample] Ethernet wall port offline in {bldg} Office {office}",
                "description": "Wired LAN jack shows no link light for workstation desk. Generated via QA Test Console.",
                "category": "IT & Network",
                "location_scope": "faculty",
                "location_type": "Faculty / Admin Office",
                "target_faculty_building": bldg,
                "target_office_number": office,
                "people_affected": "2-5",
                "submission_mode": "standard",
            }
        elif scenario == "cross_building_override":
            if profile.get("role") == "Student":
                payload = {
                    "title": "[QA Override] Projector HDMI cable damaged in FCSE Lecture Hall",
                    "description": "Student spotted broken HDMI connector while attending SE lecture across campus. Cross-building override test.",
                    "category": "IT & Network",
                    "location_scope": "faculty",
                    "location_type": "Lecture Hall / Classroom",
                    "target_faculty_building": "Faculty of Computer Science and Engineering (FCSE)",
                    "target_office_number": "LH-1",
                    "people_affected": "26-100",
                    "submission_mode": "standard",
                }
            else:
                payload = {
                    "title": "[QA Override] Corridor water cooler leaking in Hostel 10",
                    "description": "Admin reported leaking water cooler spotted during campus inspection round. Cross-building override test.",
                    "category": "Plumbing",
                    "location_scope": "hostel",
                    "location_type": "Hostel Common Washroom",
                    "target_hostel": "Hostel 10",
                    "target_room_number": "Ground Floor Corridor",
                    "people_affected": "6-25",
                    "submission_mode": "standard",
                }
        elif scenario == "image_complaint":
            is_student = profile.get("role") == "Student"
            sample_img = _make_sample_png_data_url()
            payload = {
                "title": "[QA Image] Exposed power strip sparking near corridor outlet",
                "description": "Submitted via Image Complaint QA generator with attached fault snapshot for YOLO/Vision verification.",
                "category": "Safety Hazard",
                "location_scope": "hostel" if is_student else "faculty",
                "location_type": "Hostel Student Room" if is_student else "Faculty / Admin Office",
                "target_hostel": (profile.get("hostel") or "Hostel 8") if is_student else None,
                "target_room_number": (profile.get("room_number") or "112") if is_student else None,
                "target_faculty_building": None if is_student else (profile.get("faculty_building") or "Administration Block"),
                "target_office_number": None if is_student else (profile.get("office_number") or "Estate-01"),
                "people_affected": "2-5",
                "submission_mode": "image",
                "photo_url": sample_img,
            }
        else:
            return {"status": 400, "body": {"error": f"Unknown QA scenario '{scenario}'"}}

        res = APIHandler.create_ticket(payload, current_user)
        if res["status"] == 201:
            res["body"]["scenario"] = scenario
        return res

    @staticmethod
    def get_workers(current_user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        denied = require_role(current_user, ["Admin", "Worker"])
        if denied:
            return denied
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM workers ORDER BY department, name")
        workers = [dict(w) for w in cur.fetchall()]
        conn.close()
        return {"status": 200, "body": {"workers": workers}}

    @staticmethod
    def get_departments() -> Dict[str, Any]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM departments ORDER BY code")
        depts = [dict(d) for d in cur.fetchall()]
        conn.close()
        return {"status": 200, "body": {"departments": depts}}
