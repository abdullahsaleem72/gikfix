"""
GIKFix Unit Tests — CS325 Project Requirements
Verifies:
  - Gemini 3.8 Flash default config migration
  - RAG Pipeline (chunking, TF-IDF cosine retrieval, citations)
  - Tool Calling Registry (schemas + execution)
  - MCP JSON-RPC 2.0 Server (initialize, tools/list, tools/call, resources/read, prompts/get)
  - Declarative SKILL.md Skills loader & execution
  - Multi-agent Orchestrator trace metadata
"""

import unittest

from ai.llm_config import get_gemini_model, get_llm_status
from ai.rag import global_rag, query_rag
from ai.skills import global_skills
from ai.subagents import global_orchestrator
from ai.tools import global_tools
from backend.db import init_db
from mcp_server import get_mcp_info, handle_mcp_request


class TestCS325Features(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db()

    def test_01_gemini_38_flash_default_config(self):
        self.assertEqual(get_gemini_model(), "gemini-3.8-flash")
        status = get_llm_status()
        self.assertEqual(status["active_model"], "gemini-3.8-flash")
        self.assertEqual(status["display_name"], "Gemini 3.8 Flash")

    def test_02_rag_pipeline_retrieval_and_citations(self):
        stats = global_rag.build_index()
        self.assertGreaterEqual(stats["total_documents"], 10)
        res = query_rag("eduroam PEAP MSCHAPv2 wifi login", top_k=3)
        self.assertGreaterEqual(res["match_count"], 1)
        top = res["matches"][0]
        self.assertIn("doc_id", top)
        self.assertIn("excerpt", top)
        self.assertGreater(top["score"], 0.05)

    def test_03_tool_registry_and_execution(self):
        decls = global_tools.get_gemini_declarations()
        names = [d["name"] for d in decls]
        for expected in [
            "classify_complaint",
            "prioritize_complaint",
            "search_knowledge_base",
            "lookup_ticket",
            "list_available_workers",
            "detect_image_objects",
            "run_skill",
        ]:
            self.assertIn(expected, names)

        outcome = global_tools.call_tool("classify_complaint", {"text": "Wall socket sparking with smoke"})
        self.assertTrue(outcome["ok"])
        self.assertEqual(outcome["result"]["department"], "Electrical")

    def test_04_mcp_jsonrpc_protocol(self):
        info = get_mcp_info()
        self.assertEqual(info["llm_model"], "gemini-3.8-flash")

        init_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "gikfix-mcp-server")

        list_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertGreaterEqual(len(list_resp["result"]["tools"]), 7)

        call_resp = handle_mcp_request({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "lookup_ticket", "arguments": {"ticket_ref": "GIK-2026-0001"}},
        })
        self.assertFalse(call_resp["result"]["isError"])
        self.assertIn("GIK-2026-0001", call_resp["result"]["content"][0]["text"])

        res_resp = handle_mcp_request({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "resources/read",
            "params": {"uri": "gikfix://skills/catalog"},
        })
        self.assertIn("wifi-triage", res_resp["result"]["contents"][0]["text"])

        prompt_resp = handle_mcp_request({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "prompts/get",
            "params": {"name": "campus_triage", "arguments": {"complaint": "No water in Hostel 3"}},
        })
        self.assertIn("gemini-3.8-flash", prompt_resp["result"]["messages"][0]["content"]["text"])

    def test_05_skills_loader_and_runner(self):
        skills = global_skills.list_skills()
        skill_names = [s["name"] for s in skills]
        self.assertIn("wifi-triage", skill_names)
        self.assertIn("electrical-hazard", skill_names)
        self.assertIn("vision-inspection", skill_names)

        run_out = global_skills.execute_skill("electrical-hazard", "Socket sparking in room 102")
        self.assertEqual(run_out["status"], "ok")
        self.assertEqual(run_out["routing"]["department"], "Electrical")
        self.assertEqual(run_out["prioritization"]["priority"], "Critical")

    def test_06_orchestrator_subagent_routing_and_trace(self):
        subagents = global_orchestrator.list_subagents()
        self.assertEqual(len(subagents), 4)

        rag_res = global_orchestrator.run("How do I connect to eduroam Wi-Fi?")
        self.assertEqual(rag_res["trace"]["subagent"], "RAGSupportSubAgent")
        self.assertIn("wifi-triage", rag_res["trace"]["skills_used"])

        ops_res = global_orchestrator.run("Check status of ticket GIK-2026-0001")
        self.assertEqual(ops_res["trace"]["subagent"], "TicketOpsSubAgent")
        self.assertIn("lookup_ticket", ops_res["trace"]["tools_called"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
