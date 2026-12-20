"""
GIKFix Verification Suite — Student/Admin Default Locations, Auto-Fill + Overrides,
Separate Standard & Image Complaint Flows, Profile Updates, and AI / Stats / Test APIs.
Runs against an isolated temporary SQLite DB so live `backend/gikfix.db` is untouched.
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.request

from backend.auth import clear_all_sessions, get_session
from backend.db import init_db
from backend.routes import APIHandler, _make_sample_png_data_url
from backend.server import GIKFixRequestHandler, ThreadedHTTPServer


class TestLocationsAndSections(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._prev_db = os.environ.get("GIKFIX_DB_PATH")
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.tmp_db = os.path.join(cls._tmpdir.name, "test_locations.db")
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

    def test_01_seeded_student_and_admin_default_locations(self):
        """Seeded Student and Admin accounts expose default location metadata on login."""
        s_res = APIHandler.handle_login({"identifier": "2024471", "password": "123456"})
        self.assertEqual(s_res["status"], 200)
        s_user = s_res["body"]["user"]
        self.assertEqual(s_user["role"], "Student")
        self.assertEqual(s_user["hostel"], "Hostel 8")
        self.assertEqual(s_user["room_number"], "112")
        self.assertEqual(s_user["default_location"]["scope"], "hostel")

        a_res = APIHandler.handle_login({"identifier": "ADMIN-01", "password": "123456"})
        self.assertEqual(a_res["status"], 200)
        a_user = a_res["body"]["user"]
        self.assertEqual(a_user["role"], "Admin")
        self.assertEqual(a_user["faculty_building"], "Administration Block")
        self.assertEqual(a_user["office_number"], "Estate-01")
        self.assertEqual(a_user["default_location"]["scope"], "faculty")

    def test_02_student_and_admin_registration_with_validation(self):
        """Verifies explicit student & admin role registration and default location persistence."""
        # Missing student hostel/room rejected
        bad_student = APIHandler.handle_register({
            "role": "student",
            "reg_no": "2025900",
            "name": "Missing Location Student",
            "email": "2025900@giki.edu.pk",
            "password": "password123",
        })
        self.assertEqual(bad_student["status"], 400)

        # Valid student registration
        ok_student = APIHandler.handle_register({
            "role": "student",
            "reg_no": "2025901",
            "name": "Zainab Tariq",
            "email": "2025901@giki.edu.pk",
            "password": "password123",
            "hostel": "Girls Hostel (New)",
            "room_number": "304",
        })
        self.assertEqual(ok_student["status"], 201)
        self.assertEqual(ok_student["body"]["user"]["role"], "Student")
        self.assertEqual(ok_student["body"]["user"]["hostel"], "Girls Hostel (New)")
        self.assertEqual(ok_student["body"]["user"]["room_number"], "304")
        self.assertTrue(len(ok_student["body"]["token"]) >= 32)

        # Missing admin building/office rejected
        bad_admin = APIHandler.handle_register({
            "role": "admin",
            "reg_no": "ADMIN-90",
            "name": "Missing Office Admin",
            "email": "admin90@giki.edu.pk",
            "password": "password123",
        })
        self.assertEqual(bad_admin["status"], 400)

        # Valid admin registration
        ok_admin = APIHandler.handle_register({
            "role": "admin",
            "reg_no": "ADMIN-91",
            "name": "Engr. Bilal Ahmed",
            "email": "bilal.admin@giki.edu.pk",
            "password": "password123",
            "faculty_building": "Faculty of Electrical Engineering (FEE)",
            "office_number": "E-204",
        })
        self.assertEqual(ok_admin["status"], 201)
        self.assertEqual(ok_admin["body"]["user"]["role"], "Admin")
        self.assertEqual(ok_admin["body"]["user"]["faculty_building"], "Faculty of Electrical Engineering (FEE)")
        self.assertEqual(ok_admin["body"]["user"]["office_number"], "E-204")

    def test_03_profile_update_persists_and_syncs_session(self):
        """Updating default location via profile endpoint persists in DB and refreshes session."""
        login = APIHandler.handle_login({"identifier": "2025901", "password": "password123"})
        sess = get_session(login["body"]["token"])

        upd = APIHandler.handle_update_profile({
            "name": "Zainab Tariq (Updated)",
            "hostel": "Hostel 11",
            "room_number": "410",
        }, sess)
        self.assertEqual(upd["status"], 200)
        self.assertEqual(upd["body"]["user"]["hostel"], "Hostel 11")
        self.assertEqual(upd["body"]["user"]["room_number"], "410")

        me = APIHandler.handle_get_profile(sess)
        self.assertEqual(me["body"]["user"]["hostel"], "Hostel 11")
        self.assertEqual(me["body"]["user"]["room_number"], "410")

    def test_04_standard_and_image_complaints_default_vs_override(self):
        """Verifies default auto-fill vs custom cross-building override across Standard & Image flows."""
        s_login = APIHandler.handle_login({"identifier": "2025901", "password": "password123"})
        s_sess = get_session(s_login["body"]["token"])

        # 1. Student Standard complaint at saved default (Hostel 11, Room 410)
        r_def = APIHandler.create_ticket({
            "title": "Ceiling fan regulator broken",
            "description": "Fan only runs at maximum speed and regulator knob is stuck.",
            "category": "Electrical",
            "location_scope": "hostel",
            "target_hostel": "Hostel 11",
            "target_room_number": "410",
            "submission_mode": "standard",
        }, s_sess)
        self.assertEqual(r_def["status"], 201)
        t_def = r_def["body"]["ticket"]
        self.assertFalse(t_def["is_custom_location"])
        self.assertEqual(t_def["submission_mode"], "standard")
        self.assertEqual(t_def["target_hostel"], "Hostel 11")
        self.assertEqual(t_def["target_room_number"], "410")

        # 2. Student Standard complaint overriding to Faculty Building (cross-campus)
        r_ov = APIHandler.create_ticket({
            "title": "Projector bulb dim in FCSE Lecture Hall",
            "description": "Noticed unreadable screen during morning lecture.",
            "category": "IT & Network",
            "location_scope": "faculty",
            "target_faculty_building": "Faculty of Computer Science and Engineering (FCSE)",
            "target_office_number": "LH-2",
            "submission_mode": "standard",
        }, s_sess)
        self.assertEqual(r_ov["status"], 201)
        t_ov = r_ov["body"]["ticket"]
        self.assertTrue(t_ov["is_custom_location"])
        self.assertEqual(t_ov["location_scope"], "faculty")
        self.assertEqual(t_ov["reporter_role"], "Student")

        # 3. Admin Image complaint without photo rejected (400)
        a_login = APIHandler.handle_login({"identifier": "ADMIN-91", "password": "password123"})
        a_sess = get_session(a_login["body"]["token"])

        r_no_img = APIHandler.create_ticket({
            "title": "Missing photo test",
            "description": "Should fail because image mode requires photo_url.",
            "location_scope": "faculty",
            "target_faculty_building": "Faculty of Electrical Engineering (FEE)",
            "target_office_number": "E-204",
            "submission_mode": "image",
        }, a_sess)
        self.assertEqual(r_no_img["status"], 400)

        # 4. Admin Image complaint at saved default -> is_custom_location=False
        sample_png = _make_sample_png_data_url()
        r_img_def = APIHandler.create_ticket({
            "title": "Exposed power conduit in FEE E-204",
            "description": "Captured photo of loose power conduit near workstation.",
            "category": "Electrical",
            "location_scope": "faculty",
            "target_faculty_building": "Faculty of Electrical Engineering (FEE)",
            "target_office_number": "E-204",
            "submission_mode": "image",
            "photo_url": sample_png,
        }, a_sess)
        self.assertEqual(r_img_def["status"], 201)
        t_img = r_img_def["body"]["ticket"]
        self.assertFalse(t_img["is_custom_location"])
        self.assertEqual(t_img["submission_mode"], "image")
        self.assertTrue(t_img["photo_url"].startswith("data:image/png;base64,"))

    def test_05_ai_workspace_stats_and_qa_test_endpoints(self):
        """Verifies AI drafting/duplicates, real DB stats aggregations, health, and QA generators."""
        a_login = APIHandler.handle_login({"identifier": "ADMIN-01", "password": "123456"})
        a_sess = get_session(a_login["body"]["token"])

        # AI Draft + Duplicates
        draft = APIHandler.handle_ai_draft({
            "text": "Wall socket sparking and smelling like burnt plastic in Hostel 8 Room 112",
            "location_details": "Hostel 8, Room 112",
        }, a_sess)
        self.assertEqual(draft["status"], 200)
        self.assertIn("draft", draft["body"])
        self.assertEqual(draft["body"]["draft"]["department"], "Electrical")
        self.assertGreaterEqual(len(draft["body"]["duplicates"]), 1)

        # Stats endpoint with range filter
        stats = APIHandler.get_stats(a_sess, "30d")
        self.assertEqual(stats["status"], 200)
        body = stats["body"]
        self.assertIn("location_scope_distribution", body)
        self.assertIn("location_override_stats", body)
        self.assertIn("submission_mode_distribution", body)
        self.assertIn("daily_trends", body)
        self.assertGreaterEqual(body["location_override_stats"]["saved_default"], 1)
        self.assertGreaterEqual(body["location_override_stats"]["custom_override"], 1)
        self.assertGreaterEqual(body["submission_mode_distribution"]["image"], 1)

        # Health endpoint
        health = APIHandler.handle_health()
        self.assertEqual(health["status"], 200)
        self.assertEqual(health["body"]["status"], "healthy")
        self.assertTrue(health["body"]["db"]["schema_migrated"])

        # QA Sample Generator scenarios
        for scenario in ("student_default", "admin_default", "cross_building_override", "image_complaint"):
            gen = APIHandler.handle_generate_sample({"scenario": scenario}, a_sess)
            self.assertEqual(gen["status"], 201, f"Scenario {scenario} failed")

        # One-Prompt Autonomous Formal Complaint Writer (auto-writes formal title & description + submits)
        s_login = APIHandler.handle_login({"identifier": "2024471", "password": "123456"})
        s_sess = get_session(s_login["body"]["token"])
        auto_res = APIHandler.handle_ai_prompt_submit({
            "prompt": "socket is burning and smoking in my room"
        }, s_sess)
        self.assertEqual(auto_res["status"], 201)
        self.assertTrue(auto_res["body"]["auto_submitted"])
        auto_ticket = auto_res["body"]["ticket"]
        self.assertEqual(auto_ticket["department"], "Electrical")
        self.assertEqual(auto_ticket["priority"], "Critical")
        self.assertIn("Hostel 8", auto_ticket["location_details"])
        self.assertFalse(auto_ticket["is_custom_location"])
        self.assertGreater(len(auto_ticket["description"]), 80)

        # Prompt mentioning a DIFFERENT hostel triggers automatic location extraction + Custom Override
        ov_auto = APIHandler.handle_ai_prompt_submit({
            "prompt": "water leaking from pipe in Hostel 5 room 210"
        }, s_sess)
        self.assertEqual(ov_auto["status"], 201)
        ov_t = ov_auto["body"]["ticket"]
        self.assertEqual(ov_t["department"], "Plumbing")
        self.assertEqual(ov_t["target_hostel"], "Hostel 5")
        self.assertEqual(ov_t["target_room_number"], "210")
        self.assertTrue(ov_t["is_custom_location"])

    def test_06_http_routes_put_profile_and_meta_locations(self):
        """Verifies live HTTP PUT /api/profile, GET /api/meta/locations, and GET /api/health."""
        a_login = APIHandler.handle_login({"identifier": "ADMIN-91", "password": "password123"})
        token = a_login["body"]["token"]

        srv = ThreadedHTTPServer(("127.0.0.1", 0), GIKFixRequestHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta/locations", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                meta = json.loads(resp.read().decode("utf-8"))
                self.assertIn("Hostel 8", meta["hostels"])
                self.assertIn("New Academic Block", meta["faculty_buildings"])
                self.assertIn("Faculty of Computer Science and Engineering (FCSE)", meta["faculty_buildings"])
                self.assertIn("Faculty of Chemical and Materials Engineering (FMCE)", meta["faculty_buildings"])
                self.assertIn("Faculty of Mechanical Engineering (FME)", meta["faculty_buildings"])
                self.assertIn("Administration Block", meta["faculty_buildings"])

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/profile",
                data=json.dumps({
                    "name": "Engr. Bilal Ahmed",
                    "faculty_building": "Academic Block (ACB)",
                    "office_number": "ACB-102",
                }).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {token}",
                },
                method="PUT",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                updated = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(updated["user"]["faculty_building"], "Academic Block (ACB)")
                self.assertEqual(updated["user"]["office_number"], "ACB-102")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
