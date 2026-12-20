"""
GIKFix Security & RBAC Verification Suite
Runs against an isolated temporary SQLite database so live `backend/gikfix.db` is untouched.
Verifies:
  1. All 5 roles (`Student`, `Faculty`, `Staff`, `Worker`, `Admin`) log in with `123456`.
  2. Passwords are stored strictly hashed with unique per-user random salts (never plaintext).
  3. SQL injection payloads (`' OR '1'='1`, `admin'--`, etc.) are safely rejected.
  4. Uniform `"Invalid credentials"` response (no account enumeration leak).
  5. Server-side RBAC enforcement (`401`/`403`) across protected endpoints.
  6. Unauthenticated `/api/auth/switch-demo-role` shortcut is completely removed (`404`).
  7. Server-side logout revokes the bearer token immediately.
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from backend.auth import authenticate_user, clear_all_sessions, create_session, delete_session, get_session
from backend.db import get_db_connection, init_db
from backend.routes import APIHandler
from backend.server import GIKFixRequestHandler, ThreadedHTTPServer

DEMO_LOGINS = [
    ("2024471", "Student"),
    ("FAC-301", "Faculty"),
    ("STAFF-105", "Staff"),
    ("WORKER-E1", "Worker"),
    ("ADMIN-01", "Admin"),
]


class TestSecurityAndRBAC(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._prev_db = os.environ.get("GIKFIX_DB_PATH")
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.tmp_db = os.path.join(cls._tmpdir.name, "test_security.db")
        os.environ["GIKFIX_DB_PATH"] = cls.tmp_db
        clear_all_sessions()
        init_db(force=True, db_path=cls.tmp_db)

    @classmethod
    def tearDownClass(cls):
        if cls._prev_db is None:
            os.environ.pop("GIKFIX_DB_PATH", None)
        else:
            os.environ["GIKFIX_DB_PATH"] = cls._prev_db
        cls._tmpdir.cleanup()

    def _login(self, identifier: str, password: str = "123456"):
        res = APIHandler.handle_login({"identifier": identifier, "password": password})
        self.assertEqual(res["status"], 200, f"Login failed for {identifier}")
        token = res["body"]["token"]
        return token, get_session(token)

    def test_01_all_five_roles_login_with_123456(self):
        for reg_no, expected_role in DEMO_LOGINS:
            res = APIHandler.handle_login({"identifier": reg_no, "password": "123456"})
            self.assertEqual(res["status"], 200, f"Failed login for {reg_no}")
            self.assertEqual(res["body"]["user"]["role"], expected_role)
            self.assertTrue(len(res["body"]["token"]) >= 32)

    def test_02_passwords_hashed_with_unique_salts(self):
        conn = get_db_connection(self.tmp_db)
        cur = conn.cursor()
        cur.execute("SELECT reg_no, password_hash, salt FROM users")
        rows = cur.fetchall()
        conn.close()

        salts = set()
        for r in rows:
            self.assertNotEqual(r["password_hash"], "123456")
            self.assertEqual(len(r["password_hash"]), 64)
            self.assertGreaterEqual(len(r["salt"]), 16)
            salts.add(r["salt"])
        self.assertEqual(len(salts), len(rows), "Every user must have a unique random salt")

    def test_03_sql_injection_payloads_rejected(self):
        payloads = [
            ("' OR '1'='1", "' OR '1'='1"),
            ("ADMIN-01' --", "wrong"),
            ("2024471' OR 1=1--", "anything"),
            ("'; DROP TABLE users; --", "123456"),
        ]
        for ident, pwd in payloads:
            res = APIHandler.handle_login({"identifier": ident, "password": pwd})
            self.assertEqual(res["status"], 401, f"SQLi payload succeeded: {ident}")
            self.assertEqual(res["body"]["error"], "Invalid credentials")

        # Verify users table is untouched
        conn = get_db_connection(self.tmp_db)
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        conn.close()
        self.assertEqual(count, 10)

    def test_04_uniform_invalid_credentials_message(self):
        r1 = APIHandler.handle_login({"identifier": "NONEXISTENT-999", "password": "wrong"})
        r2 = APIHandler.handle_login({"identifier": "ADMIN-01", "password": "wrong"})
        self.assertEqual(r1["status"], 401)
        self.assertEqual(r2["status"], 401)
        self.assertEqual(r1["body"]["error"], "Invalid credentials")
        self.assertEqual(r2["body"]["error"], "Invalid credentials")

    def test_05_server_side_rbac_enforcement(self):
        _s_tok, student = self._login("2024471")
        _w_tok, worker_elec = self._login("WORKER-E1")
        _a_tok, admin = self._login("ADMIN-01")

        # Unauthenticated requests blocked with 401
        self.assertEqual(APIHandler.get_tickets({}, None)["status"], 401)
        self.assertEqual(APIHandler.get_ticket_by_id(1, None)["status"], 401)
        self.assertEqual(APIHandler.get_analytics(None)["status"], 401)
        self.assertEqual(APIHandler.get_workers(None)["status"], 401)

        # Student cannot access Admin analytics, workers list, or Gemini key settings
        self.assertEqual(APIHandler.get_analytics(student)["status"], 403)
        self.assertEqual(APIHandler.get_workers(student)["status"], 403)
        self.assertEqual(APIHandler.handle_set_gemini_key({"api_key": "fake"}, student)["status"], 403)

        # Student cannot view another student's ticket (ticket 2 belongs to user 2 / 2024329)
        self.assertEqual(APIHandler.get_ticket_by_id(2, student)["status"], 403)

        # Student cannot resolve tickets
        self.assertEqual(APIHandler.update_status(1, {"status": "Resolved"}, student)["status"], 403)

        # Worker (Electrical) CAN access Electrical ticket 1, CANNOT access Plumbing ticket 2
        self.assertEqual(APIHandler.get_ticket_by_id(1, worker_elec)["status"], 200)
        self.assertEqual(APIHandler.get_ticket_by_id(2, worker_elec)["status"], 403)
        self.assertEqual(APIHandler.get_analytics(worker_elec)["status"], 403)

        # Admin CAN access everything
        self.assertEqual(APIHandler.get_analytics(admin)["status"], 200)
        self.assertEqual(APIHandler.get_workers(admin)["status"], 200)
        self.assertEqual(APIHandler.get_ticket_by_id(2, admin)["status"], 200)

    def test_06_logout_revokes_session_and_demo_switch_removed(self):
        token, sess = self._login("2024471")
        self.assertIsNotNone(sess)
        APIHandler.handle_logout(token)
        self.assertIsNone(get_session(token))

        # Verify HTTP route /api/auth/switch-demo-role returns 404
        srv = ThreadedHTTPServer(("127.0.0.1", 0), GIKFixRequestHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/auth/switch-demo-role",
                data=json.dumps({"role": "admin"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 404)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
