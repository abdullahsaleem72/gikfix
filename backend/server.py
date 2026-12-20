"""
GIKFix Production Web Server
Built on Python's standard library `http.server`.
Serves the modern frontend Single Page Application, static assets,
and exposes the full REST API with CORS and token session authentication.
Zero external dependencies.
"""

import http.server
import socketserver
import os
import json
import urllib.parse
from typing import Dict, Any, Optional

from .routes import APIHandler, parse_json
from .auth import get_session
from .db import init_db

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")


class GIKFixRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def end_headers(self):
        # Enable CORS and disable caching for real-time responsiveness
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def get_auth_token(self) -> str:
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header.split(" ", 1)[1].strip()
        cookie_header = self.headers.get("Cookie", "")
        for cookie in cookie_header.split(";"):
            if "gikfix_token=" in cookie:
                return cookie.split("gikfix_token=")[1].strip()
        return ""

    def get_current_user(self) -> Optional[Dict[str, Any]]:
        token = self.get_auth_token()
        return get_session(token) if token else None

    def send_json(self, status_code: int, data: Dict[str, Any]):
        body = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        params = {k: v[0] for k, v in query.items()}
        current_user = self.get_current_user()

        # REST API Routes
        if path.startswith("/api/"):
            if path == "/api/auth/me":
                if current_user:
                    res = APIHandler.handle_get_profile(current_user)
                    self.send_json(res["status"], res["body"])
                else:
                    self.send_json(401, {"error": "Not authenticated"})
                return

            elif path == "/api/profile":
                res = APIHandler.handle_get_profile(current_user)
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/meta/locations":
                res = APIHandler.handle_location_metadata()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/health":
                res = APIHandler.handle_health()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/stats":
                res = APIHandler.get_stats(current_user, params.get("range", "all"))
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/tickets":
                res = APIHandler.get_tickets(params, current_user)
                self.send_json(res["status"], res["body"])
                return

            elif path.startswith("/api/tickets/") and not path.endswith("/status"):
                try:
                    ticket_id = int(path.split("/")[3])
                    res = APIHandler.get_ticket_by_id(ticket_id, current_user)
                    self.send_json(res["status"], res["body"])
                    return
                except (ValueError, IndexError):
                    self.send_json(400, {"error": "Invalid ticket ID"})
                    return

            elif path == "/api/workers":
                res = APIHandler.get_workers(current_user)
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/departments":
                res = APIHandler.get_departments()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/analytics":
                res = APIHandler.get_analytics(current_user, params.get("range", "all"))
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/ai/benchmark":
                res = APIHandler.handle_benchmark()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/ai/agent-status":
                res = APIHandler.handle_agent_status()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/vision/status":
                res = APIHandler.handle_vision_status()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/rag/sources":
                res = APIHandler.handle_rag_sources()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/tools":
                res = APIHandler.handle_list_tools()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/skills":
                res = APIHandler.handle_list_skills()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/mcp/info":
                res = APIHandler.handle_mcp_info()
                self.send_json(res["status"], res["body"])
                return

            elif path == "/api/ai/subagents":
                res = APIHandler.handle_list_subagents()
                self.send_json(res["status"], res["body"])
                return

            else:
                self.send_json(404, {"error": "API route not found"})
                return

        # Static files fallback to SPA
        if path == "/" or not os.path.exists(os.path.join(STATIC_DIR, path.lstrip("/"))):
            self.path = "/index.html"

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b""
        data = parse_json(raw_body)
        current_user = self.get_current_user()

        if path == "/api/auth/login":
            res = APIHandler.handle_login(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/auth/logout":
            res = APIHandler.handle_logout(self.get_auth_token())
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/auth/register":
            res = APIHandler.handle_register(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/profile":
            res = APIHandler.handle_update_profile(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/ai/live-predict":
            res = APIHandler.handle_live_predict(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/ai/draft":
            res = APIHandler.handle_ai_draft(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/ai/prompt-submit":
            res = APIHandler.handle_ai_prompt_submit(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/ai/duplicates":
            res = APIHandler.handle_ai_duplicates(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/test/generate-sample":
            res = APIHandler.handle_generate_sample(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/ai/chat":
            res = APIHandler.handle_ai_chat(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/ai/set-key":
            res = APIHandler.handle_set_gemini_key(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/vision/analyze":
            res = APIHandler.handle_vision_analyze(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/rag/query":
            res = APIHandler.handle_rag_query(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/tools/call":
            res = APIHandler.handle_call_tool(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/skills/run":
            res = APIHandler.handle_run_skill(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/mcp":
            res = APIHandler.handle_mcp_rpc(data)
            self.send_json(res["status"], res["body"])
            return

        elif path == "/api/tickets":
            res = APIHandler.create_ticket(data, current_user)
            self.send_json(res["status"], res["body"])
            return

        elif path.startswith("/api/tickets/") and path.endswith("/status"):
            try:
                ticket_id = int(path.split("/")[3])
                res = APIHandler.update_status(ticket_id, data, current_user)
                self.send_json(res["status"], res["body"])
                return
            except (ValueError, IndexError):
                self.send_json(400, {"error": "Invalid ticket ID"})
                return

        elif path.startswith("/api/tickets/") and path.endswith("/feedback"):
            try:
                ticket_id = int(path.split("/")[3])
                res = APIHandler.submit_feedback(ticket_id, data, current_user)
                self.send_json(res["status"], res["body"])
                return
            except (ValueError, IndexError):
                self.send_json(400, {"error": "Invalid ticket ID"})
                return

        else:
            self.send_json(404, {"error": "API route not found"})
            return

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b""
        data = parse_json(raw_body)
        current_user = self.get_current_user()

        if path == "/api/profile":
            res = APIHandler.handle_update_profile(data, current_user)
            self.send_json(res["status"], res["body"])
            return
        else:
            self.send_json(404, {"error": "API route not found"})
            return


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def run_server(port: int = 8000, host: str = "127.0.0.1"):
    init_db()
    server_address = (host, port)
    httpd = ThreadedHTTPServer(server_address, GIKFixRequestHandler)
    print(f"=====================================================")
    print(f" GIKFix Smart Campus Maintenance Server Running")
    print(f" URL: http://{host}:{port}")
    print(f" Database: SQLite (Auto-initialized with GIKI seeds)")
    print(f" AI Routing & Prioritization: Active (Zero-deps)")
    print(f" Press Ctrl+C to terminate.")
    print(f"=====================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down GIKFix server...")
        httpd.server_close()


if __name__ == "__main__":
    run_server()
