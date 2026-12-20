---
marp: true
theme: default
paginate: true
header: "GIKFix | CS325 Software Engineering Presentation (Olive Liquid Glass)"
footer: "Team GIKFix: Muhammad Sudais Khan (2024471) | Muhammad Abdullah Saleem (2024329) | Ezaan Ul Hassan (2024163)"
style: |
  section {
    background: linear-gradient(135deg, #eef2e8 0%, #e4ecd9 50%, #dce6d2 100%);
    color: #1b2416;
    font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Inter', 'Segoe UI', sans-serif;
  }
  h1, h2, h3 { color: #1b2416; letter-spacing: -0.025em; }
  .pill { background: rgba(85,107,47,0.14); color: #3d4f20; padding: 3px 10px; border-radius: 999px; font-weight: 700; font-size: 0.78em; }
---

# GIKFix: Smart Campus Maintenance & Complaint Resolution
### CS325 Software Engineering — Live Demo & Presentation (<= 10 Min)

| Reg. No | Team Member | Assigned AI Sub-Agent | Core Functionalities |
| :--- | :--- | :--- | :--- |
| **2024471** | **Muhammad Sudais Khan** *(Lead)* | **`TicketOpsSubAgent`** | Auth/RBAC, Default Locations + Overrides, Split Complaint Flows, Olive Glass UI, Stats & QA Console |
| **2024329** | **Muhammad Abdullah Saleem** | **`RAGSupportSubAgent`** | One-Prompt Autonomous Complaint Writer, 24/7 Chat Window, TF-IDF RAG, Tool Calling & MCP Server |
| **2024163** | **Ezaan Ul Hassan** | **`VisionTriageSubAgent`** | Custom-Trained YOLO11 (8 Faults), 6 Declarative Skills, Hybrid NLP Router (85.19%), Prioritizer & Tests |

---

# Project Introduction: Solving GIKI Campus Maintenance Bottlenecks
- **Problems Today:** Untracked verbal/paper complaints, hazard queue blindness, 24h+ triage delays, zero status visibility across Hostels, New Academic Block, FCSE, FMCE, and FME.
- **GIKFix Solution:** One-prompt formal complaint writing, custom-trained YOLO11 visual fault detection, Student/Admin default location auto-fill with cross-building overrides, and 24/7 RAG self-help deflection.
- **KPIs:** 85.19% NLP accuracy (210 dataset) • <1h Critical SLA • 97.9% YOLO11 Precision (1.00 mAP@50) • 38.5% RAG deflection.

---

# Project Home Page & Campus Coverage (Olive Liquid Glass UI)
- **Olive Green + Frosted Glass Theme:** Translucent blurred cards (`backdrop-filter`), specular borders, calm olive-sage radial mesh canvas, Light & Dark modes, floating pill navigation dock.
- **Full GIKI Locations:** Hostels 1–12, Girls & Graduate Hostels, **New Academic Block**, **FCSE**, **FMCE**, **FME**, FEE, FES, MGS, Administration Block, Academic Block, Brabers, Central Library.
- **Smart Overrides:** Auto-fills saved profile defaults on both Standard & Image forms; edits show instant `Custom Override` badge with 1-click reset.

---

# All 6 CS325 AI Pillars — How Each Module Works
1. **Chat Window:** Multiturn concierge supporting text + photo uploads, YOLO chips, Agent Trace pills, and 1-click Auto-Submit.
2. **Tool Calling:** 6 validated tools registered for Gemini's function-calling loop and REST execution.
3. **MCP Server:** JSON-RPC 2.0 protocol over stdio & HTTP exposing GIKFix tools, campus KB resources, and prompts.
4. **RAG Pipeline:** Pure-Python TF-IDF cosine similarity index across campus KB, SOPs, skills, and resolved SQLite tickets.
5. **Declarative Skills:** 6 Markdown SOP playbooks (`skills/*/SKILL.md`) dynamically matched by symptoms or YOLO labels.
6. **Sub-Agents:** `GIKFixOrchestrator` routes turns to `TicketOpsSubAgent`, `RAGSupportSubAgent`, and `VisionTriageSubAgent`.

---

# Member 1 Walkthrough — Muhammad Sudais Khan (2024471)
**Assigned Sub-Agent:** `TicketOpsSubAgent`
- **How It Works:** Multi-threaded Python REST server + idempotent SQLite startup migrations; persists Student/Admin default locations, computes server-side `is_custom_location` flags, and drives live SQLite ticket status & technician lookups via `TicketOpsSubAgent`.
- **Live Demo:** Registration (New Academic Block / FCSE / FMCE / FME) → Student auto-fill → Cross-building override → Chat ticket status lookup → Stats & Slide-Over Drawer.

---

# Member 2 Walkthrough — Muhammad Abdullah Saleem (2024329)
**Assigned Sub-Agent:** `RAGSupportSubAgent`
- **How It Works:** One-Prompt Autonomous Writer turns rough prompts into formal titles & descriptions, extracts location overrides, checks duplicates, and submits in 1 click; `RAGSupportSubAgent` grounds self-help replies in TF-IDF citations; Tool Calling & MCP expose live services.
- **Live Demo:** Type *"burning socket in my room"* → **Auto-Write & Submit** → Chat MCB breaker self-help (RAG) → Tool Calling & MCP `tools/list` / `resources/list`.

---

# Member 3 Walkthrough — Ezaan Ul Hassan (2024163)
**Assigned Sub-Agent:** `VisionTriageSubAgent`
- **How It Works:** Custom YOLO11n trained on 8 campus fault classes (97.9% Precision, 100% Recall, 1.00 mAP@50, 29.4 ms/image CPU); `VisionTriageSubAgent` fuses bounding boxes + `vision-inspection` skill into auto-filled formal complaints; Hybrid NLP Router (85.19%) + Hazard Prioritizer.
- **Live Demo:** Upload `water_leakage_sample.png` / `burning_socket_sample.png` in **Submit via Image** → Skills & Sub-Agents inspector → 210 NLP benchmark & Worker queue.

---

# Security, Stats, QA Console & Submission (Dec 26, 2026)
- **Security & RBAC:** Per-user salted PBKDF2-HMAC-SHA256, strictly parameterized SQL, 5-role server RBAC (401/403), logout token revocation.
- **Stats & QA Console:** Real-DB time-range charts (Hostel vs. Faculty, Default vs. Override), live Health Ping, 4 Sample Generators, Latency Inspector, 35/35 passing automated tests.
- **Deliverables:** Live Olive Glass App + Slides (`slides.html`) + Viva Guide (`GIKFix_Viva_Guide.txt`) + GitHub.io Webpage & <= 2-Min Demo Video.
