"""
GIKFix Specialized Multi-Agent Orchestrator (Gemini 3.8 Flash)
Implements modular sub-agents for the CS325 live demo:
  1. VisionTriageSubAgent — auto-triggered whenever an image is uploaded; consumes
     YOLO structured detections + optional raw image + user message.
  2. TicketOpsSubAgent    — live SQLite ticket status lookup & worker availability.
  3. RAGSupportSubAgent   — grounded TF-IDF RAG troubleshooting with citations.
  4. TriageSubAgent       — department routing, urgency scoring & escalation proposal.

Every invocation returns a transparent `trace` object showing:
  - active sub-agent
  - model used (`gemini-3.8-flash` or offline fallback)
  - matched SKILL.md procedures
  - tool calls executed
  - RAG citations retrieved
  - YOLO detections (when image present)
"""

import json
import re
from typing import Any, Dict, List, Optional

from .llm_config import get_api_key, get_gemini_model, get_model_display_name
from .rag import global_rag
from .skills import global_skills
from .tools import global_tools


class BaseSubAgent:
    name: str = "BaseSubAgent"
    role: str = "General Maintenance Assistant"
    system_prompt: str = "You are a specialized GIKFix campus maintenance sub-agent."

    def describe(self) -> Dict[str, str]:
        return {
            "name": self.name,
            "role": self.role,
            "model": get_gemini_model(),
        }


class VisionTriageSubAgent(BaseSubAgent):
    name = "VisionTriageSubAgent"
    role = "Multimodal YOLO + Gemini 3.8 Flash hazard & defect triage"
    system_prompt = (
        "You are the GIKFix Vision Triage Sub-Agent powered by Gemini 3.8 Flash. "
        "You receive structured YOLO object detections (labels, confidence, bounding boxes) "
        "alongside the uploaded maintenance photo and user description. "
        "Analyze hazards, identify the responsible GIKI department (IT, Electrical, Plumbing, Hostel), "
        "recommend priority & SLA, and propose a concise formal ticket."
    )

    def run(
        self,
        message: str,
        yolo_result: Dict[str, Any],
        image_base64: Optional[str] = None,
        image_mime_type: str = "image/png",
        history: Optional[List[Dict[str, str]]] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        detections = yolo_result.get("detections", [])
        labels = [d["label"] for d in detections]
        hint_dept = yolo_result.get("department_hint")
        fault_profile = yolo_result.get("fault_profile")
        enriched_text = " ".join(filter(None, [
            message.strip(),
            f"Detected maintenance fault: {fault_profile['fault_class']} ({fault_profile['title']})" if fault_profile else "",
            f"Detected objects: {', '.join(labels)}" if labels else "",
        ]))

        routing_call = global_tools.call_tool("classify_complaint", {"text": enriched_text or "maintenance photo"})
        routing = dict(routing_call.get("result", {"department": hint_dept or "Hostel", "confidence": 0.5}))
        if fault_profile:
            routing["department"] = fault_profile["department"]
            routing["confidence"] = max(float(routing.get("confidence", 0.7)), float(fault_profile.get("confidence", 0.85)))
        elif hint_dept and routing.get("confidence", 0) < 0.65:
            routing["department"] = hint_dept

        prio_call = global_tools.call_tool("prioritize_complaint", {"text": enriched_text or "maintenance photo"})
        prio = dict(prio_call.get("result", {"priority": "Medium", "priority_score": 50, "sla_hours": 24}))
        if fault_profile and fault_profile.get("priority") == "Critical":
            prio["priority"] = "Critical"
            prio["priority_score"] = max(int(prio.get("priority_score", 85)), 92)
            prio["sla_hours"] = 1
        elif fault_profile and fault_profile.get("priority") == "High" and prio.get("priority") in ("Low", "Medium"):
            prio["priority"] = "High"
            prio["priority_score"] = max(int(prio.get("priority_score", 70)), 74)
            prio["sla_hours"] = 4

        rag_ctx = global_rag.build_grounded_context(enriched_text or "vision hazard inspection", top_k=2)
        matched_skills = global_skills.match_skills(enriched_text, detected_labels=labels)
        tools_called = [routing_call, prio_call]

        active_model = model or get_gemini_model()
        key = api_key or get_api_key()
        gemini_reply = None
        extra_calls: List[Dict[str, Any]] = []

        if key:
            from .gemini_agent import call_gemini_with_tools
            prompt = (
                f"USER MESSAGE: {message or 'Please inspect this uploaded campus maintenance image.'}\n\n"
                f"YOLO DETECTIONS (JSON):\n{json.dumps(detections, indent=2)}\n"
                f"YOLO SUMMARY: {yolo_result.get('summary')}\n\n"
                f"LOCAL TRIAGE TOOL OUTPUT:\n"
                f"- Department: {routing.get('department')} ({int(routing.get('confidence', 0) * 100)}%)\n"
                f"- Priority: {prio.get('priority')} (Score {prio.get('priority_score')}/100, SLA {prio.get('sla_hours')}h)\n\n"
            )
            if rag_ctx["context_text"]:
                prompt += f"RAG CONTEXT:\n{rag_ctx['context_text']}\n\n"
            if matched_skills:
                prompt += f"ACTIVE SKILL ({matched_skills[0]['name']}):\n{matched_skills[0]['instructions']}\n"

            gemini_reply, extra_calls, used_model = call_gemini_with_tools(
                prompt=prompt,
                system_instruction=self.system_prompt,
                conversation_history=history,
                image_base64=image_base64,
                image_mime_type=image_mime_type,
                api_key=key,
                model=active_model,
                enable_tools=True,
            )
            if used_model:
                active_model = used_model
            tools_called.extend(extra_calls)

        if fault_profile:
            ticket_title = fault_profile["title"]
            user_ctx = f"\nAdditional Reporter Note: {message.strip()}" if message.strip() else ""
            ticket_desc = (
                f"{fault_profile['description']}{user_ctx}\n"
                f"[Trained YOLO11 Detection] {yolo_result.get('summary', 'Maintenance fault identified.')}"
            )
            ticket_category = fault_profile["category"]
        else:
            from .complaint_writer import compose_formal_complaint
            composed = compose_formal_complaint(
                message or f"{routing.get('department', 'Campus')} maintenance issue captured in uploaded image",
                api_key=key,
            )
            ticket_title = composed["draft"]["title"]
            ticket_desc = (
                f"{composed['draft']['description']}\n"
                f"[YOLO Vision] {yolo_result.get('summary', 'Image attached.')}"
            )
            ticket_category = composed["draft"]["category"]

        ticket_data = {
            "title": ticket_title,
            "description": ticket_desc,
            "category": ticket_category,
            "department": routing.get("department", "Hostel"),
            "priority": prio.get("priority", "Medium"),
            "priority_score": prio.get("priority_score", 50),
            "ai_confidence": routing.get("confidence", 0.7),
        }

        if gemini_reply:
            return {
                "reply": gemini_reply,
                "model": active_model,
                "powered_by": f"Google {get_model_display_name(active_model)} + YOLO Vision",
                "type": "VISION_TRIAGE_RESPONSE",
                "can_resolve": False,
                "ticket_data": ticket_data,
                "routing": routing,
                "prioritization": prio,
                "vision": yolo_result,
                "trace": {
                    "subagent": self.name,
                    "model": active_model,
                    "skills_used": [s["name"] for s in matched_skills],
                    "tools_called": [t["tool"] for t in tools_called],
                    "rag_citations": rag_ctx["citations"],
                    "yolo_detections_count": len(detections),
                    "yolo_status": yolo_result.get("status"),
                },
            }

        # Deterministic offline response when no GEMINI_API_KEY is configured
        det_lines = []
        for det in detections[:6]:
            det_lines.append(
                f"• **{det['label']}** — {int(round(det['confidence'] * 100))}% conf "
                f"(box: `{det['bbox']}`)"
            )
        det_block = "\n".join(det_lines) if det_lines else f"• _{yolo_result.get('summary', 'No detections available.')}_"

        note_line = (
            f"\n_Connect `GEMINI_API_KEY` to enable live **{get_model_display_name(active_model)}** multimodal visual analysis._"
        )
        reply = (
            f"### 📸 Vision Triage Report (`{self.name}`)\n\n"
            f"**YOLO Object Detections ({yolo_result.get('backend', 'none')}):**\n{det_block}\n\n"
            f"**Auto-Triage Assessment:**\n"
            f"• **Department:** {routing.get('department')} ({int(routing.get('confidence', 0) * 100)}% confidence)\n"
            f"• **Priority:** {prio.get('priority')} (Score: {prio.get('priority_score')}/100, SLA: {prio.get('sla_hours')}h)\n\n"
            f"Click **Pre-fill Formal Ticket** below to dispatch this image report immediately."
            f"{note_line}"
        )
        return {
            "reply": reply,
            "model": "local-vision-fallback",
            "powered_by": f"GIKFix {self.name} (Offline Fallback — Target: {get_model_display_name(active_model)})",
            "type": "VISION_TRIAGE_RESPONSE",
            "can_resolve": False,
            "ticket_data": ticket_data,
            "routing": routing,
            "prioritization": prio,
            "vision": yolo_result,
            "trace": {
                "subagent": self.name,
                "model": "local-vision-fallback",
                "target_model": active_model,
                "skills_used": [s["name"] for s in matched_skills],
                "tools_called": [t["tool"] for t in tools_called],
                "rag_citations": rag_ctx["citations"],
                "yolo_detections_count": len(detections),
                "yolo_status": yolo_result.get("status"),
            },
        }


class TicketOpsSubAgent(BaseSubAgent):
    name = "TicketOpsSubAgent"
    role = "Live SQLite ticket status lookup and worker dispatch checks"


class RAGSupportSubAgent(BaseSubAgent):
    name = "RAGSupportSubAgent"
    role = "TF-IDF RAG retrieval, policy citations & instant self-help"


class TriageSubAgent(BaseSubAgent):
    name = "TriageSubAgent"
    role = "NLP routing, multi-factor priority scoring & ticket escalation"


class GIKFixOrchestrator:
    """Routes each user turn to the best specialized sub-agent and builds an inspectable trace."""

    def __init__(self):
        self.vision_agent = VisionTriageSubAgent()
        self.ticket_ops_agent = TicketOpsSubAgent()
        self.rag_agent = RAGSupportSubAgent()
        self.triage_agent = TriageSubAgent()

    def list_subagents(self) -> List[Dict[str, str]]:
        return [
            self.vision_agent.describe(),
            self.triage_agent.describe(),
            self.rag_agent.describe(),
            self.ticket_ops_agent.describe(),
        ]

    def run(
        self,
        message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        api_key: Optional[str] = None,
        yolo_result: Optional[Dict[str, Any]] = None,
        image_base64: Optional[str] = None,
        image_mime_type: str = "image/png",
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        text = (message or "").strip()
        active_model = model or get_gemini_model()

        # 1. Image upload auto-triggers VisionTriageSubAgent
        if yolo_result is not None or image_base64 is not None:
            return self.vision_agent.run(
                message=text,
                yolo_result=yolo_result or {"status": "unavailable", "detections": [], "summary": "No YOLO output."},
                image_base64=image_base64,
                image_mime_type=image_mime_type,
                history=conversation_history,
                api_key=api_key,
                model=active_model,
            )

        # 2. Gather shared tool, RAG, and skill context
        routing_call = global_tools.call_tool("classify_complaint", {"text": text})
        prio_call = global_tools.call_tool("prioritize_complaint", {"text": text})
        routing = routing_call.get("result", {"department": "Hostel", "confidence": 0.5})
        prio = prio_call.get("result", {"priority": "Medium", "priority_score": 50, "sla_hours": 24})
        tools_called = [routing_call, prio_call]

        # Check for ticket status inquiry
        status_info = None
        ticket_match = re.search(r"(?:GIK-\d{4}-\d{4}|\b\d{1,4}\b)", text, re.IGNORECASE)
        is_status_query = bool(
            ticket_match and any(w in text.lower() for w in ["status", "track", "check", "where", "ticket"])
        )
        if is_status_query and ticket_match:
            lookup_call = global_tools.call_tool("lookup_ticket", {"ticket_ref": ticket_match.group(0).upper()})
            tools_called.append(lookup_call)
            if lookup_call.get("result", {}).get("found"):
                status_info = lookup_call["result"]["ticket"]

        # Retrieve RAG chunks + matched declarative skills
        rag_call = global_tools.call_tool("search_knowledge_base", {"query": text, "top_k": 3})
        tools_called.append(rag_call)
        rag_hits = rag_call.get("result", {}).get("matches", [])
        rag_context_text = "\n\n".join(
            f"[Source {i}: {h['title']} | score={h['score']:.2f}]\n{h['excerpt']}"
            for i, h in enumerate(rag_hits, start=1)
        )
        matched_skills = global_skills.match_skills(text)

        # Select specialized sub-agent
        is_urgent_or_escalation = (
            prio.get("priority") in ["Critical", "High"]
            or any(
                w in text.lower()
                for w in ["submit", "file", "broken", "leak", "spark", "worker", "technician", "didn't work", "still not working", "failed", "need help"]
            )
        )
        if status_info or is_status_query:
            selected_agent = self.ticket_ops_agent
        elif rag_hits and not is_urgent_or_escalation:
            selected_agent = self.rag_agent
        else:
            selected_agent = self.triage_agent

        # 3. Call live Gemini 3.8 Flash with tool calling if key is configured
        key = api_key or get_api_key()
        if key:
            from .gemini_agent import SYSTEM_PROMPT, call_gemini_with_tools
            context_prompt = (
                f"Active Sub-Agent: {selected_agent.name} ({selected_agent.role})\n"
                f"User Complaint / Message: \"{text}\"\n\n"
                f"AGENT TOOL INSIGHTS:\n"
                f"- Auto-Classified Department: {routing.get('department')} ({int(routing.get('confidence', 0) * 100)}% confidence)\n"
                f"- Evaluated Urgency Tier: {prio.get('priority')} (Score: {prio.get('priority_score')}/100, SLA: {prio.get('sla_hours')}h)\n"
            )
            if status_info:
                context_prompt += (
                    f"- Found Live Database Ticket: Code {status_info['ticket_code']}, Status '{status_info['status']}', "
                    f"Department '{status_info['department']}', Assigned to '{status_info['assigned_worker_name'] or 'Pending Dispatch'}'\n"
                )
            if rag_context_text:
                context_prompt += f"\nRAG RETRIEVED SOURCES:\n{rag_context_text}\n"
            if matched_skills:
                context_prompt += f"\nMATCHED SKILL SOP ({matched_skills[0]['name']}):\n{matched_skills[0]['instructions']}\n"

            gemini_reply, llm_tool_calls, used_model = call_gemini_with_tools(
                prompt=context_prompt,
                system_instruction=SYSTEM_PROMPT,
                conversation_history=conversation_history,
                api_key=key,
                model=active_model,
                enable_tools=True,
            )
            tools_called.extend(llm_tool_calls)
            if gemini_reply:
                ticket_data = None
                if is_urgent_or_escalation and not status_info:
                    from .complaint_writer import compose_formal_complaint
                    composed = compose_formal_complaint(text, api_key=key)
                    d = composed["draft"]
                    ticket_data = {
                        "title": d["title"],
                        "description": d["description"],
                        "category": d["category"],
                        "department": d["department"],
                        "priority": d["priority"],
                        "priority_score": d["priority_score"],
                        "people_affected": d["people_affected"],
                        "location_scope": d["location_scope"],
                        "location_type": d["location_type"],
                        "location_details": d["location_details"],
                        "target_hostel": d["target_hostel"],
                        "target_room_number": d["target_room_number"],
                        "target_faculty_building": d["target_faculty_building"],
                        "target_office_number": d["target_office_number"],
                        "ai_confidence": routing.get("confidence"),
                    }
                return {
                    "reply": gemini_reply,
                    "model": used_model,
                    "powered_by": f"Google {get_model_display_name(used_model)}",
                    "type": "GEMINI_AGENT_RESPONSE",
                    "ticket_data": ticket_data,
                    "routing": routing,
                    "prioritization": prio,
                    "can_resolve": not is_urgent_or_escalation,
                    "trace": {
                        "subagent": selected_agent.name,
                        "model": used_model,
                        "skills_used": [s["name"] for s in matched_skills],
                        "tools_called": [t["tool"] for t in tools_called],
                        "rag_citations": rag_hits,
                    },
                }

        # 4. Deterministic Offline Fallback
        trace = {
            "subagent": selected_agent.name,
            "model": "local-rule-agent",
            "target_model": active_model,
            "skills_used": [s["name"] for s in matched_skills],
            "tools_called": [t["tool"] for t in tools_called],
            "rag_citations": rag_hits,
        }

        if status_info:
            reply = (
                f"### 🔍 Live Ticket Status: {status_info['ticket_code']}\n\n"
                f"• **Title:** {status_info['title']}\n"
                f"• **Department:** {status_info['department']}\n"
                f"• **Current Status:** `{status_info['status']}`\n"
                f"• **Assigned Technician:** {status_info['assigned_worker_name'] or 'Pending technician dispatch'}\n"
                f"• **Priority:** {status_info['priority']} ({status_info['priority_score']}/100)\n\n"
                f"_Retrieved live via `lookup_ticket` tool ({selected_agent.name})._"
            )
            return {
                "reply": reply,
                "model": "local-rule-agent",
                "powered_by": f"GIKFix {selected_agent.name} (Offline Fallback)",
                "type": "STATUS_INQUIRY",
                "can_resolve": False,
                "trace": trace,
            }

        if is_urgent_or_escalation:
            from .complaint_writer import compose_formal_complaint
            composed = compose_formal_complaint(text)
            d = composed["draft"]
            reply = (
                f"### 🚨 Formal Complaint Ready ({d['department']} • {d['priority']} Priority)\n\n"
                f"I understood your prompt and automatically prepared a formal complaint:\n\n"
                f"• **Formal Title:** {d['title']}\n"
                f"• **Category & Dept:** {d['category']} → **{d['department']}** ({int(routing['confidence']*100)}% conf)\n"
                f"• **Priority & SLA:** **{d['priority']}** (Score {d['priority_score']}/100, {d['sla_hours']}h SLA)\n\n"
                f"Click **⚡ Auto-Submit Formal Ticket** to dispatch immediately, or **📝 Review in Form**."
            )
            return {
                "reply": reply,
                "model": "local-rule-agent",
                "powered_by": f"GIKFix {selected_agent.name} (Connect Gemini API Key for {get_model_display_name(active_model)})",
                "type": "ESCALATION_PROPOSAL",
                "ticket_data": d,
                "can_resolve": False,
                "trace": trace,
            }

        if rag_hits:
            # Prefer exact knowledge base article steps if available
            from .chatbot import GIKI_KNOWLEDGE_BASE
            kb_match = next((kb for kb in GIKI_KNOWLEDGE_BASE if kb["id"] == rag_hits[0]["doc_id"]), None)
            if kb_match:
                steps_str = "\n".join(kb_match["troubleshooting_steps"])
                reply = (
                    f"### 💡 GIKFix AI Troubleshooting: {kb_match['title']}\n\n"
                    f"{kb_match['summary']}\n\n"
                    f"**Recommended Steps:**\n{steps_str}\n\n"
                    f"_Source: `{rag_hits[0]['title']}` (RAG score {rag_hits[0]['score']:.2f}). "
                    f"Did this resolve your problem? Reply 'still broken' to dispatch a technician!_"
                )
            else:
                reply = (
                    f"### 💡 GIKFix RAG Guidance: {rag_hits[0]['title']}\n\n"
                    f"{rag_hits[0]['excerpt']}\n\n"
                    f"_RAG score: {rag_hits[0]['score']:.2f}. Reply 'still broken' to escalate to a technician._"
                )
            return {
                "reply": reply,
                "model": "local-rule-agent",
                "powered_by": f"GIKFix {selected_agent.name} (Connect Gemini API Key for {get_model_display_name(active_model)})",
                "type": "TROUBLESHOOTING_GUIDE",
                "can_resolve": True,
                "quick_actions": ["It worked, thanks!", "Still broken, submit ticket"],
                "trace": trace,
            }

        from .complaint_writer import compose_formal_complaint
        composed = compose_formal_complaint(text)
        d = composed["draft"]
        reply = (
            f"Hello! I understood your request and drafted a formal GIKFix complaint for you:\n\n"
            f"• **Formal Title:** {d['title']}\n"
            f"• **Classified Department:** {d['department']} ({int(routing['confidence']*100)}% confidence)\n"
            f"• **Assessed Priority:** {d['priority']} (Target SLA: {d['sla_hours']} Hours)\n\n"
            f"Click **⚡ Auto-Submit Formal Ticket** below to lodge it automatically, or review it in the form."
        )
        return {
            "reply": reply,
            "model": "local-rule-agent",
            "powered_by": f"GIKFix {selected_agent.name} (Connect Gemini API Key for {get_model_display_name(active_model)})",
            "type": "ESCALATION_PROPOSAL",
            "ticket_data": d,
            "can_resolve": False,
            "quick_actions": ["Yes, submit ticket", "Tell me more about Wi-Fi", "Geyser troubleshooting"],
            "trace": trace,
        }


global_orchestrator = GIKFixOrchestrator()
