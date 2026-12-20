"""
GIKFix Unit Tests - Backend & REST API
Runs against an isolated temporary SQLite DB so live `backend/gikfix.db` is preserved.
"""

import os
import tempfile
import unittest

from backend.auth import authenticate_user, create_session, get_session
from backend.db import init_db
from backend.routes import APIHandler


class TestBackendAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._prev_db = os.environ.get("GIKFIX_DB_PATH")
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.tmp_db = os.path.join(cls._tmpdir.name, "test_api.db")
        os.environ["GIKFIX_DB_PATH"] = cls.tmp_db
        init_db(force=True, db_path=cls.tmp_db)

    @classmethod
    def tearDownClass(cls):
        if cls._prev_db is None:
            os.environ.pop("GIKFIX_DB_PATH", None)
        else:
            os.environ["GIKFIX_DB_PATH"] = cls._prev_db
        cls._tmpdir.cleanup()

    def test_01_authentication_team_lead(self):
        """Verifies team lead login credentials (hashed demo password '123456')."""
        user = authenticate_user("2024471", "123456")
        self.assertIsNotNone(user)
        self.assertEqual(user["role"], "Student")
        self.assertIn("Sudais", user["name"])

        token = create_session(user)
        session = get_session(token)
        self.assertIsNotNone(session)
        self.assertEqual(session["user_id"], user["id"])

    def test_02_create_ticket_with_ai_routing_and_priority(self):
        """Tests ticket submission, AI auto-routing to Electrical, and Critical priority."""
        user = authenticate_user("2024471", "123456")
        session = get_session(create_session(user))

        ticket_payload = {
            "title": "Severe sparking from wall socket in Room 205",
            "description": "High voltage sparking and smoke coming from behind the power outlet.",
            "location_type": "Hostel Student Room",
            "location_details": "Hostel 8, 2nd Floor, Room 205",
            "people_affected": "2-5"
        }

        res = APIHandler.create_ticket(ticket_payload, session)
        self.assertEqual(res["status"], 201)
        ticket = res["body"]["ticket"]

        self.assertEqual(ticket["department"], "Electrical")
        self.assertEqual(ticket["priority"], "Critical")
        self.assertGreaterEqual(ticket["priority_score"], 80)
        self.assertTrue(ticket["ticket_code"].startswith("GIK-2026-"))

    def test_03_ticket_lifecycle_transitions(self):
        """Tests lifecycle: Assigned -> In Progress -> Resolved -> Closed with RBAC."""
        user = authenticate_user("2024471", "123456")
        session = get_session(create_session(user))

        res = APIHandler.create_ticket({
            "title": "Water dripping from bathroom tap",
            "description": "Tap spindle loose, continuous dripping sound.",
            "location_type": "Hostel Student Room",
            "location_details": "Hostel 3 Room 102",
            "people_affected": "1"
        }, session)
        ticket_id = res["body"]["ticket"]["id"]

        worker_user = authenticate_user("WORKER-P1", "123456")
        worker_session = get_session(create_session(worker_user))

        res_progress = APIHandler.update_status(ticket_id, {"status": "In Progress"}, worker_session)
        self.assertEqual(res_progress["status"], 200)

        res_resolved = APIHandler.update_status(ticket_id, {
            "status": "Resolved",
            "notes": "Replaced worn rubber washer and tightened spindle."
        }, worker_session)
        self.assertEqual(res_resolved["status"], 200)

        res_fb = APIHandler.submit_feedback(ticket_id, {
            "rating": 5,
            "comments": "Fixed very quickly! No more leaking."
        }, session)
        self.assertEqual(res_fb["status"], 201)

        detail_res = APIHandler.get_ticket_by_id(ticket_id, session)
        self.assertEqual(detail_res["body"]["ticket"]["status"], "Closed")
        self.assertGreaterEqual(len(detail_res["body"]["history"]), 3)

    def test_04_ticket_reopen_capability(self):
        """Tests that a reporter can reopen their own closed ticket if fault persists."""
        user = authenticate_user("2024471", "123456")
        session = get_session(create_session(user))

        res_reopen = APIHandler.update_status(6, {
            "status": "Reopened",
            "notes": "Geyser flame died again in the evening."
        }, session)
        self.assertEqual(res_reopen["status"], 200)

        detail_res = APIHandler.get_ticket_by_id(6, session)
        self.assertEqual(detail_res["body"]["ticket"]["status"], "Reopened")

    def test_05_admin_analytics_aggregation(self):
        """Verifies analytics computation for Admin dashboards (RBAC enforced)."""
        admin = authenticate_user("ADMIN-01", "123456")
        admin_session = get_session(create_session(admin))

        res = APIHandler.get_analytics(admin_session)
        self.assertEqual(res["status"], 200)
        stats = res["body"]

        self.assertGreaterEqual(stats["total_tickets"], 5)
        self.assertIn("IT", stats["department_distribution"])
        self.assertIn("Electrical", stats["department_distribution"])
        self.assertIn("Plumbing", stats["department_distribution"])
        self.assertIn("Hostel", stats["department_distribution"])
        self.assertTrue(stats["chatbot_stats"]["meets_target_30_percent"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
