"""
GIKFix Unified Tool Calling Registry
Provides structured JSON-Schema tool definitions compatible with BOTH:
  - Google Gemini `functionDeclarations` (live tool calling loop)
  - Model Context Protocol (`tools/list` & `tools/call`)
  - Local REST API (`GET /api/tools`, `POST /api/tools/call`)
Zero external dependencies.
"""

import datetime
from typing import Any, Callable, Dict, List, Optional


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, Dict[str, Any]] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        handler: Callable[[Dict[str, Any]], Dict[str, Any]],
    ) -> None:
        self._tools[name] = {
            "name": name,
            "description": description,
            "inputSchema": input_schema,
            "handler": handler,
        }

    def list_tools(self) -> List[Dict[str, Any]]:
        """MCP-compatible tool definitions."""
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "inputSchema": t["inputSchema"],
            }
            for t in self._tools.values()
        ]

    def get_gemini_declarations(self) -> List[Dict[str, Any]]:
        """Gemini `tools: [{functionDeclarations: [...]}]` format."""
        decls = []
        for t in self._tools.values():
            decls.append({
                "name": t["name"],
                "description": t["description"],
                "parameters": t["inputSchema"],
            })
        return decls

    def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        tool = self._tools.get(name)
        if not tool:
            return {"ok": False, "tool": name, "error": f"Unknown tool '{name}'"}
        args = arguments or {}
        try:
            result = tool["handler"](args)
            return {"ok": True, "tool": name, "arguments": args, "result": result}
        except Exception as e:
            return {"ok": False, "tool": name, "arguments": args, "error": str(e)}


def _tool_classify_complaint(args: Dict[str, Any]) -> Dict[str, Any]:
    from .nlp_router import global_router
    text = str(args.get("text", "")).strip()
    return global_router.predict(text)


def _tool_prioritize_complaint(args: Dict[str, Any]) -> Dict[str, Any]:
    from .prioritization import global_prioritizer
    return global_prioritizer.evaluate(
        text=str(args.get("text", "")).strip(),
        location_type=str(args.get("location_type", "Hostel Student Room")),
        people_affected=str(args.get("people_affected", "1")),
        is_recurring=bool(args.get("is_recurring", False)),
    )


def _tool_search_knowledge_base(args: Dict[str, Any]) -> Dict[str, Any]:
    from .rag import query_rag
    query = str(args.get("query", "")).strip()
    top_k = max(1, min(6, int(args.get("top_k", 3))))
    return query_rag(query, top_k=top_k)


def _tool_lookup_ticket(args: Dict[str, Any]) -> Dict[str, Any]:
    from backend.db import get_db_connection
    ref = str(args.get("ticket_ref", "")).strip().upper()
    if not ref:
        return {"found": False, "error": "ticket_ref is required"}
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, ticket_code, title, department, status, priority, priority_score, "
        "assigned_worker_name, location_details, resolution_notes, updated_at "
        "FROM tickets WHERE UPPER(ticket_code) = ? OR CAST(id AS TEXT) = ?",
        (ref, ref),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return {"found": False, "ticket_ref": ref}
    return {"found": True, "ticket": dict(row)}


def _tool_list_available_workers(args: Dict[str, Any]) -> Dict[str, Any]:
    from backend.db import get_db_connection
    dept = str(args.get("department", "")).strip()
    conn = get_db_connection()
    cur = conn.cursor()
    if dept:
        cur.execute(
            "SELECT id, name, department, phone, status, active_tickets_count "
            "FROM workers WHERE LOWER(department) = LOWER(?) ORDER BY active_tickets_count ASC",
            (dept,),
        )
    else:
        cur.execute(
            "SELECT id, name, department, phone, status, active_tickets_count "
            "FROM workers ORDER BY department, active_tickets_count ASC"
        )
    workers = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"department_filter": dept or "All", "workers": workers, "count": len(workers)}


def _tool_get_campus_analytics(args: Dict[str, Any]) -> Dict[str, Any]:
    from backend.routes import APIHandler
    return APIHandler.get_analytics({"role": "Admin", "user_id": 0})["body"]


def _tool_create_ticket(args: Dict[str, Any]) -> Dict[str, Any]:
    from backend.db import get_db_connection
    from .nlp_router import global_router
    from .prioritization import global_prioritizer

    title = str(args.get("title", "")).strip()
    description = str(args.get("description", "")).strip()
    location_details = str(args.get("location_details", "Campus General")).strip()
    location_type = str(args.get("location_type", "Hostel Student Room")).strip()
    people_affected = str(args.get("people_affected", "1")).strip()

    if not title or not description:
        return {"created": False, "error": "Both 'title' and 'description' are required."}

    full_text = f"{title}. {description}"
    routing = global_router.predict(full_text)
    prio = global_prioritizer.evaluate(full_text, location_type, people_affected)
    dept = str(args.get("department") or routing["department"]).strip()
    now_iso = datetime.datetime.now().isoformat()

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, role FROM users ORDER BY id ASC LIMIT 1")
    reporter = cur.fetchone()
    reporter_id = reporter["id"] if reporter else 1
    reporter_name = reporter["name"] if reporter else "AI Agent Demo User"
    reporter_role = reporter["role"] if reporter else "Student"

    cur.execute("SELECT MAX(id) as max_id FROM tickets")
    max_id = cur.fetchone()["max_id"] or 0
    ticket_code = f"GIK-2026-{(max_id + 1):04d}"

    cur.execute(
        """
        INSERT INTO tickets (
            ticket_code, title, description, category, location_type, location_details,
            people_affected, photo_url, reported_by_id, reporter_name, reporter_role,
            department, priority, priority_score, ai_confidence, flagged_for_review,
            review_notes, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Submitted', ?, ?)
        """,
        (
            ticket_code, title, description, "AI Tool Dispatch", location_type, location_details,
            people_affected, reporter_id, reporter_name, reporter_role,
            dept, prio["priority"], prio["priority_score"], routing["confidence"],
            1 if routing["flagged_for_review"] else 0, routing["review_reason"],
            now_iso, now_iso,
        ),
    )
    ticket_id = cur.lastrowid
    cur.execute(
        """
        INSERT INTO ticket_history (ticket_id, actor_name, action, old_status, new_status, remarks, timestamp)
        VALUES (?, 'GIKFix Agent Tool', 'Created', NULL, 'Submitted', ?, ?)
        """,
        (ticket_id, f"Created via tool call `create_ticket` ({dept}, {prio['priority']}).", now_iso),
    )
    conn.commit()
    conn.close()
    return {
        "created": True,
        "ticket_id": ticket_id,
        "ticket_code": ticket_code,
        "department": dept,
        "priority": prio["priority"],
        "priority_score": prio["priority_score"],
        "sla_hours": prio["sla_hours"],
    }


def _tool_detect_image_objects(args: Dict[str, Any]) -> Dict[str, Any]:
    from vision.yolo_detector import detect_objects
    image_path = str(args.get("image_path", "")).strip()
    return detect_objects(image_path)


def _tool_run_skill(args: Dict[str, Any]) -> Dict[str, Any]:
    from .skills import global_skills
    name = str(args.get("skill_name", "")).strip()
    user_input = str(args.get("user_input", "")).strip()
    return global_skills.execute_skill(name, user_input)


def build_default_registry() -> ToolRegistry:
    reg = ToolRegistry()

    reg.register(
        name="classify_complaint",
        description="Classifies a GIKI campus maintenance complaint into IT, Electrical, Plumbing, or Hostel.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "text": {"type": "STRING", "description": "Complaint title and/or description"},
            },
            "required": ["text"],
        },
        handler=_tool_classify_complaint,
    )

    reg.register(
        name="prioritize_complaint",
        description="Computes urgency score (10-100), priority tier (Critical/High/Medium/Low), and SLA hours.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "text": {"type": "STRING", "description": "Complaint description"},
                "location_type": {"type": "STRING", "description": "Campus venue type"},
                "people_affected": {"type": "STRING", "description": "1, 2-5, 6-25, 26-100, or 100+"},
                "is_recurring": {"type": "BOOLEAN", "description": "True if this issue happened before"},
            },
            "required": ["text"],
        },
        handler=_tool_prioritize_complaint,
    )

    reg.register(
        name="search_knowledge_base",
        description="Queries the GIKFix TF-IDF RAG pipeline for campus SOPs, troubleshooting steps, and resolved ticket lessons.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "Search query"},
                "top_k": {"type": "INTEGER", "description": "Number of top chunks to return (1-6)"},
            },
            "required": ["query"],
        },
        handler=_tool_search_knowledge_base,
    )

    reg.register(
        name="lookup_ticket",
        description="Looks up live status, department, priority, and assigned worker for a ticket code (e.g. GIK-2026-0001) or ID.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "ticket_ref": {"type": "STRING", "description": "Ticket code like GIK-2026-0001 or numeric ID"},
            },
            "required": ["ticket_ref"],
        },
        handler=_tool_lookup_ticket,
    )

    reg.register(
        name="list_available_workers",
        description="Lists maintenance technicians and their active ticket counts, optionally filtered by department.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "department": {"type": "STRING", "description": "Optional filter: IT, Electrical, Plumbing, or Hostel"},
            },
        },
        handler=_tool_list_available_workers,
    )

    reg.register(
        name="get_campus_analytics",
        description="Retrieves live campus maintenance KPIs, priority breakdown, department distribution, and chatbot deflection rate.",
        input_schema={
            "type": "OBJECT",
            "properties": {},
        },
        handler=_tool_get_campus_analytics,
    )

    reg.register(
        name="create_ticket",
        description="Creates a formal GIKFix maintenance ticket in SQLite with automated routing and priority scoring.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING", "description": "Short issue summary"},
                "description": {"type": "STRING", "description": "Detailed maintenance description"},
                "location_details": {"type": "STRING", "description": "Hostel/room or lab location"},
                "location_type": {"type": "STRING", "description": "Venue category"},
                "department": {"type": "STRING", "description": "Optional department override"},
                "people_affected": {"type": "STRING", "description": "1, 2-5, 6-25, 26-100, or 100+"},
            },
            "required": ["title", "description"],
        },
        handler=_tool_create_ticket,
    )

    reg.register(
        name="detect_image_objects",
        description="Runs the lazy-loaded YOLO object detector on an uploaded image file path.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "image_path": {"type": "STRING", "description": "Absolute path to an uploaded image file"},
            },
            "required": ["image_path"],
        },
        handler=_tool_detect_image_objects,
    )

    reg.register(
        name="run_skill",
        description="Executes a declarative GIKFix SKILL.md procedure by skill name.",
        input_schema={
            "type": "OBJECT",
            "properties": {
                "skill_name": {"type": "STRING", "description": "Skill ID, e.g. wifi-triage, electrical-hazard, vision-inspection"},
                "user_input": {"type": "STRING", "description": "User complaint or context text"},
            },
            "required": ["skill_name"],
        },
        handler=_tool_run_skill,
    )

    return reg


global_tools = build_default_registry()
