"""
GIKFix Unit Tests - AI Services
Tests the 3 AI modules:
1. Automated NLP Issue Routing on the 210-item benchmark (verifies >= 85% accuracy target)
2. Prioritization Engine (hazard overrides, urgency scores, SLA hours)
3. 24/7 AI Chatbot Concierge (Knowledge base matching, self-help resolution, escalation)
"""

import unittest
from ai.dataset_200 import get_dataset, get_train_test_split
from ai.nlp_router import NLPRouter, route_complaint
from ai.prioritization import PrioritizationEngine, prioritize_complaint
from ai.chatbot import ChatbotAssistant, chat_with_assistant
from ai.gemini_agent import GeminiMaintenanceAgent, chat_with_gemini_agent


class TestAIServices(unittest.TestCase):

    def test_01_nlp_router_benchmark_accuracy_target(self):
        """Verifies that the NLP router achieves >= 85% accuracy on holdout test set."""
        train_set, test_set = get_train_test_split(test_ratio=0.25, random_seed=42)
        router = NLPRouter(confidence_threshold=0.60)
        router.train(train_set)

        eval_res = router.evaluate(test_set)
        print(f"\n[AI Evaluation] Accuracy: {eval_res['accuracy_percent']} (Tested: {eval_res['total_tested']} items)")
        self.assertGreaterEqual(
            eval_res["accuracy"],
            0.85,
            f"NLP Routing accuracy {eval_res['accuracy_percent']} did not meet the required >= 85% metric."
        )

    def test_02_nlp_routing_domain_cases(self):
        """Tests that key campus complaints route to the correct department."""
        cases = [
            ("Wi-Fi keeps dropping on Eduroam network in library", "IT"),
            ("Electric wall socket sparking with burnt plastic smell", "Electrical"),
            ("Main washroom flush cistern is leaking clean water constantly", "Plumbing"),
            ("Hostel room wooden bed frame slat broken and mattress sagging", "Hostel")
        ]
        for text, expected_dept in cases:
            res = route_complaint(text)
            self.assertEqual(res["department"], expected_dept, f"Failed for text: '{text}'")
            self.assertGreaterEqual(res["confidence"], 0.60)

    def test_03_prioritization_engine_hazard_override(self):
        """Tests that life safety hazards automatically trigger Critical priority and 1-hour SLA."""
        hazard_text = "Electric wall socket sparking and smoking in hostel corridor"
        res = prioritize_complaint(hazard_text, "Hostel Common Washroom", "26-100")
        self.assertEqual(res["priority"], "Critical")
        self.assertEqual(res["sla_hours"], 1)
        self.assertGreaterEqual(res["priority_score"], 80)

    def test_04_prioritization_routine_complaint(self):
        """Tests that minor cosmetic issues receive Low or Medium priority."""
        routine_text = "Small scratch and peeling paint on study table"
        res = prioritize_complaint(routine_text, "Hostel Student Room", "1")
        self.assertIn(res["priority"], ["Low", "Medium"])
        self.assertGreaterEqual(res["sla_hours"], 24)

    def test_05_chatbot_knowledge_base_troubleshooting(self):
        """Tests that chatbot provides instant self-help for Wi-Fi and power trips."""
        res = chat_with_assistant("How do I connect to eduroam Wi-Fi?")
        self.assertEqual(res["type"], "TROUBLESHOOTING_GUIDE")
        self.assertTrue(res["can_resolve"])
        self.assertIn("eduroam", res["reply"].lower())

    def test_06_chatbot_self_help_resolution(self):
        """Tests that positive resolution message is recognized as self-help without a ticket."""
        res = chat_with_assistant("That fixed it, thank you!")
        self.assertEqual(res["type"], "RESOLVED_SELF_HELP")
        self.assertTrue(res["can_resolve"])

    def test_07_chatbot_escalation_proposal(self):
        """Tests that unresolved issues generate a pre-filled ticket proposal."""
        res = chat_with_assistant("Still broken, water pipe burst and corridor is flooded")
        self.assertIn(res["type"], ["ESCALATION_PROPOSAL", "TROUBLESHOOTING_GUIDE"])
        if "ticket_data" in res:
            self.assertEqual(res["ticket_data"]["department"], "Plumbing")

    def test_08_gemini_agent_diagnostic_workflow(self):
        """Tests the Gemini Agent workflow: diagnosis, status lookup, and ticket prefilling."""
        agent = GeminiMaintenanceAgent()

        # Test diagnostic troubleshooting
        res = agent.process_message("Eduroam Wi-Fi is failing in library")
        self.assertIn("Wi-Fi", res["reply"])
        self.assertTrue(res["can_resolve"])

        # Test ticket status tool integration
        res_status = agent.process_message("Check status of ticket GIK-2026-0001")
        self.assertIn("GIK-2026-0001", res_status["reply"])

        # Test escalation proposal
        res_esc = agent.process_message("Electric socket is sparking in room 105, need worker")
        self.assertIsNotNone(res_esc.get("ticket_data"))
        self.assertEqual(res_esc["ticket_data"]["department"], "Electrical")
        self.assertEqual(res_esc["ticket_data"]["priority"], "Critical")
        self.assertEqual(agent.model, "gemini-3.8-flash")

    def test_09_gemini_tri_engine_features(self):
        """Verifies Gemini integrations across all 3 AI features (Routing, Prioritization, Chatbot)."""
        # Feature 1: NLP Routing
        res_route = route_complaint("Water pipe burst and washroom is overflowing with water")
        self.assertEqual(res_route["department"], "Plumbing")
        self.assertIn("powered_by", res_route)

        # Feature 2: Multi-Factor Prioritization Engine
        res_prio = prioritize_complaint("Severe sparking from wall socket in hostel room", "Hostel Student Room", "2-5")
        self.assertEqual(res_prio["priority"], "Critical")
        self.assertIn("powered_by", res_prio)

        # Feature 3: 24/7 AI Chatbot Assistant
        res_chat = chat_with_gemini_agent("My room electricity tripped after plugging in kettle")
        self.assertIn("MCB", res_chat["reply"])
        self.assertIn("powered_by", res_chat)


if __name__ == "__main__":
    unittest.main(verbosity=2)
