"""
GIKFix Model Context Protocol (MCP) Server — JSON-RPC 2.0
Zero external dependencies (pure Python standard library).

Supports:
  - `initialize`
  - `tools/list` and `tools/call` (reusing `ai.tools.global_tools`)
  - `resources/list` and `resources/read` (campus KB, skills, live tickets, analytics)
  - `prompts/list` and `prompts/get` (reusable triage & inspection prompts)

Usage:
  1. Standalone stdio transport (for MCP clients like Claude/Cursor/Antigravity):
       python mcp_server.py
  2. In-app HTTP bridge (for live CS325 web demo):
       POST /api/mcp  with a JSON-RPC 2.0 payload
       GET  /api/mcp/info
"""

import json
import os
import sys
from typing import Any, Dict, List, Optional

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ai.llm_config import get_gemini_model
from ai.rag import global_rag
from ai.skills import global_skills
from ai.tools import global_tools

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {
    "name": "gikfix-mcp-server",
    "version": "1.0.0",
    "description": "GIKFix Campus Maintenance MCP Server (tools, RAG resources, skills, and YOLO vision).",
}

MCP_RESOURCES = [
    {
        "uri": "gikfix://knowledge-base/sources",
        "name": "GIKFix RAG Indexed Sources",
        "description": "All campus KB articles, SOP policies, skill docs, and resolved ticket lessons.",
        "mimeType": "application/json",
    },
    {
        "uri": "gikfix://skills/catalog",
        "name": "GIKFix Skills Catalog",
        "description": "All declarative SKILL.md procedures available to sub-agents.",
        "mimeType": "application/json",
    },
    {
        "uri": "gikfix://campus/analytics",
        "name": "Campus Maintenance Analytics",
        "description": "Live ticket counts, priority breakdown, and chatbot deflection metrics.",
        "mimeType": "application/json",
    },
    {
        "uri": "gikfix://vision/status",
        "name": "YOLO Vision Pipeline Status",
        "description": "Availability and configuration of the optional CPU YOLO detector.",
        "mimeType": "application/json",
    },
]

MCP_PROMPTS = [
    {
        "name": "campus_triage",
        "description": "Triage a GIKI student complaint into department, priority tier, SLA, and self-help steps.",
        "arguments": [{"name": "complaint", "description": "Complaint text", "required": True}],
    },
    {
        "name": "vision_hazard_check",
        "description": "Analyze YOLO bounding-box detections from an uploaded maintenance photo.",
        "arguments": [{"name": "detections_summary", "description": "YOLO detection summary", "required": True}],
    },
]


def _read_resource(uri: str) -> Dict[str, Any]:
    if uri == "gikfix://knowledge-base/sources":
        data = {"sources": global_rag.list_sources(), "stats": global_rag.get_stats()}
    elif uri == "gikfix://skills/catalog":
        data = {"skills": global_skills.list_skills()}
    elif uri == "gikfix://campus/analytics":
        from backend.routes import APIHandler
        data = APIHandler.get_analytics({"role": "Admin", "user_id": 0})["body"]
    elif uri == "gikfix://vision/status":
        from vision.yolo_detector import get_vision_status
        data = get_vision_status()
    else:
        raise ValueError(f"Unknown resource URI: {uri}")

    return {
        "contents": [
            {
                "uri": uri,
                "mimeType": "application/json",
                "text": json.dumps(data, indent=2),
            }
        ]
    }


def _get_prompt(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    if name == "campus_triage":
        complaint = str(arguments.get("complaint", "")).strip()
        return {
            "description": "Structured GIKFix complaint triage prompt",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Triage this GIKI maintenance complaint using {get_gemini_model()}. "
                            f"Use `classify_complaint`, `prioritize_complaint`, and `search_knowledge_base` tools:\n\n"
                            f"{complaint}"
                        ),
                    },
                }
            ],
        }
    if name == "vision_hazard_check":
        summary = str(arguments.get("detections_summary", "")).strip()
        return {
            "description": "YOLO + Gemini multimodal hazard inspection prompt",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Inspect these YOLO detections for campus maintenance hazards and draft a ticket if needed:\n\n"
                            f"{summary}"
                        ),
                    },
                }
            ],
        }
    raise ValueError(f"Unknown prompt: {name}")


def get_mcp_info() -> Dict[str, Any]:
    """Summary metadata for the HTTP bridge and CS325 demo UI."""
    return {
        "protocol_version": MCP_PROTOCOL_VERSION,
        "server": SERVER_INFO,
        "transports": ["stdio (python mcp_server.py)", "http (POST /api/mcp)"],
        "tools_count": len(global_tools.list_tools()),
        "resources_count": len(MCP_RESOURCES),
        "prompts_count": len(MCP_PROMPTS),
        "tools": [t["name"] for t in global_tools.list_tools()],
        "resources": [r["uri"] for r in MCP_RESOURCES],
        "prompts": [p["name"] for p in MCP_PROMPTS],
        "llm_model": get_gemini_model(),
    }


def _jsonrpc_error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _jsonrpc_result(req_id: Any, result: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _to_mcp_schema(schema: Dict[str, Any]) -> Dict[str, Any]:
    """Converts uppercase Gemini schema types ('OBJECT', 'STRING') to standard JSON Schema lowercase."""
    out = dict(schema)
    if "type" in out and isinstance(out["type"], str):
        out["type"] = out["type"].lower()
    if "properties" in out and isinstance(out["properties"], dict):
        out["properties"] = {k: _to_mcp_schema(v) for k, v in out["properties"].items()}
    return out


def handle_mcp_request(request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Processes a single JSON-RPC 2.0 MCP message."""
    if not isinstance(request, dict):
        return _jsonrpc_error(None, -32600, "Invalid Request")

    req_id = request.get("id")
    method = request.get("method", "")
    params = request.get("params") or {}

    if method == "notifications/initialized":
        return None

    try:
        if method == "initialize":
            return _jsonrpc_result(req_id, {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {},
                    "resources": {},
                    "prompts": {},
                },
                "serverInfo": SERVER_INFO,
            })

        if method == "ping":
            return _jsonrpc_result(req_id, {})

        if method == "tools/list":
            tools = [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "inputSchema": _to_mcp_schema(t["inputSchema"]),
                }
                for t in global_tools.list_tools()
            ]
            return _jsonrpc_result(req_id, {"tools": tools})

        if method == "tools/call":
            tool_name = params.get("name", "")
            tool_args = params.get("arguments") or {}
            outcome = global_tools.call_tool(tool_name, tool_args)
            is_error = not outcome.get("ok", False)
            payload_text = json.dumps(outcome.get("result") if not is_error else outcome, indent=2)
            return _jsonrpc_result(req_id, {
                "content": [{"type": "text", "text": payload_text}],
                "isError": is_error,
            })

        if method == "resources/list":
            return _jsonrpc_result(req_id, {"resources": MCP_RESOURCES})

        if method == "resources/read":
            uri = params.get("uri", "")
            return _jsonrpc_result(req_id, _read_resource(uri))

        if method == "prompts/list":
            return _jsonrpc_result(req_id, {"prompts": MCP_PROMPTS})

        if method == "prompts/get":
            name = params.get("name", "")
            args = params.get("arguments") or {}
            return _jsonrpc_result(req_id, _get_prompt(name, args))

        return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")
    except Exception as e:
        return _jsonrpc_error(req_id, -32603, str(e))


def run_stdio_server() -> None:
    """Runs the MCP server over newline-delimited JSON-RPC on stdin/stdout."""
    from backend.db import init_db
    init_db()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = handle_mcp_request(req)
        except json.JSONDecodeError as e:
            resp = _jsonrpc_error(None, -32700, f"Parse error: {e}")
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()
