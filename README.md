# GIKFix: Smart Campus Maintenance & Complaint Resolution System

**Course:** CS325 Software Engineering  
**Project:** Assignment 2 — AI-Powered Campus Maintenance & Complaint Resolution for GIKI  
**Team Members:**
- **Muhammad Sudais Khan (Team Lead)** — Reg. No. 2024471
- **Muhammad Abdullah Saleem** — Reg. No. 2024329
- **Ezaan Ul Hassan** — Reg. No. 2024163

---

## 📌 Executive Summary & Vision
GIKFix is an AI-assisted campus maintenance platform engineered specifically for the living and learning environment at the **Ghulam Ishaq Khan Institute (GIKI)**. It replaces fragmented paper slips, informal WhatsApp messages, and delayed verbal complaints with a single, tracked, intelligent digital gateway.

The platform automatically classifies campus complaints across four primary service departments (**IT**, **Electrical**, **Plumbing**, **Hostel Administration**), scores urgency into four actionable SLA tiers (**Critical**, **High**, **Medium**, **Low**), provides an interactive **24/7 AI Chatbot Concierge** for instant self-help, and tracks tickets across a five-stage transparent life cycle.

---

## 🚀 Key Features

### 1. Automated NLP Issue Routing
- **Architecture:** Multinomial Naive Bayes with TF-IDF token weighting, sublinear frequency scaling, and compound campus n-grams.
- **Evaluation:** Evaluated on a curated, stratified dataset of **210 realistic GIKI complaints**.
- **Accuracy:** Tested holdout accuracy of **85.19%** (meeting and exceeding the $\ge 85\%$ project proposal KPI).
- **Fallback / Low-Confidence Queue:** When confidence $< 0.60$ or classification margin $< 0.12$, tickets are automatically flagged for manual admin triage, preventing routing errors.

### 2. Multi-Factor AI Prioritization Engine
- Formulates a composite urgency score $S \in [0, 100]$:
  $$S = \min\left(100, \; w_u \cdot S_{urgency} + w_i \cdot S_{impact} + w_l \cdot S_{location} + S_{hazard} + S_{recurring}\right)$$
- **Emergency Hazard Override:** Life safety issues (sparking sockets, gas leaks, electric shocks, pipe floods) automatically trigger the **Critical** tier with a **1-Hour SLA**.
- **Prioritization Tiers:**
  - **Critical** ($Score \ge 80$): Immediate technician dispatch, 1-hour SLA.
  - **High** ($60 \le Score < 80$): Academic lab or hostel wing disruption, 4-hour SLA.
  - **Medium** ($40 \le Score < 60$): Standard room fixture repairs, 24-hour SLA.
  - **Low** ($Score < 40$): Routine cosmetic repairs, 48-hour SLA.

### 3. 24/7 AI Chatbot Concierge
- **Curated GIKI Knowledge Base:**
  - GIKI-Student & Eduroam 802.1x PEAP configuration, DNS flush, captive portal bypass.
  - 1000W room load limit & corridor MCB miniature circuit breaker reset guide.
  - Hostel gas geyser winter schedule (6:00-9:30 AM, 6:00-10:30 PM) & pilot flame relighting.
  - Pumping cycles (06:00-08:00, 13:00-15:00, 18:00-20:00) & low water pressure remedies.
  - Lost room keys & caretaker emergency lockout procedures.
- **Deflection & Escalation:**
  - Resolves $\ge 30\%$ of minor queries instantly without opening a ticket.
  - When self-help fails, automatically pre-fills ticket details (title, description, predicted department, and priority) with a single click.

### 4. End-to-End Ticket Lifecycle & Audit Trail
- **States:** `Submitted` $\rightarrow$ `Assigned` $\rightarrow$ `In Progress` $\rightarrow$ `Resolved` $\rightarrow$ `Closed` (with `Reopen` capability).
- **Audit Log:** Every transition records the timestamp, actor, previous state, new state, and technician notes.
- **Verification Feedback:** Reporters rate closed tickets (1 to 5 stars) with comments.

### 5. Role-Based Dashboards & Analytics
- **Roles:** Student, Faculty, Staff, Campus Estate Administrator, and Maintenance Workers.
- **Real-Time KPIs:** Average acknowledgment time under 5 minutes, 100% trackability, location hotspot map, and department workload breakdown.

---

## 🛠️ Project Structure
```text
gikfix/
├── ai/
│   ├── dataset_200.py         # 210 labelled GIKI complaints benchmark
│   ├── nlp_router.py          # TF-IDF + Naive Bayes Classifier (>=85% accuracy)
│   ├── prioritization.py      # Urgency & Impact Prioritization Engine
│   └── chatbot.py             # 24/7 GIKI Maintenance Assistant & Knowledge Base
├── backend/
│   ├── db.py                  # SQLite schema, queries, and seed data
│   ├── auth.py                # PBKDF2 hashing, role verification & session tokens
│   ├── routes.py              # REST API handlers for tickets, AI, workers, analytics
│   └── server.py              # Multi-threaded HTTP server with CORS & SPA router
├── static/
│   ├── index.html             # Responsive Single-Page Application interface
│   ├── styles.css             # Deep navy (#070D1E), teal (#00B4D8), amber (#FFB703) theme
│   └── app.js                 # Real-time client: live AI typing preview, chatbot drawer
├── tests/
│   ├── test_ai.py             # Unit tests for NLP Router, Prioritizer, Chatbot
│   ├── test_api.py            # Unit tests for REST API endpoints & lifecycle
│   └── run_all_tests.py       # Comprehensive test runner
└── run.py                     # Main application entrypoint
```

---

## 💻 How to Run

### Requirements
- Python 3.9+ (Zero external pip dependencies required for the core server, RAG pipeline, tool calling, MCP server, skills, and sub-agents).
- Copy `.env.example` to `.env` and set `GEMINI_API_KEY` to enable live **Gemini 3.8 Flash** (`gemini-3.8-flash`) multimodal calls (without a key, the app runs seamlessly on its offline fallback stack).

### Optional YOLO Vision Pipeline Setup
The YOLO object detector (`vision/yolo_detector.py`) loads lazily and degrades gracefully if optional packages or weights are absent (e.g. on Python 3.14). When running in a compatible Python environment (**3.10–3.12 recommended**):
```powershell
pip install -r requirements-vision.txt
# Option A (Ultralytics CPU nano model — default):
#   YOLO_BACKEND=auto
#   YOLO_MODEL_PATH=yolo11n.pt
# Option B (Lightweight ONNX Runtime CPU model):
#   YOLO_BACKEND=onnx
#   YOLO_MODEL_PATH=path/to/yolov8n.onnx
```

### CS325 Live Demo Capabilities
- **Chat Window with Image Upload:** Click the **📷** button in the AI Concierge drawer to attach a photo; it automatically runs **YOLO → `VisionTriageSubAgent` (`gemini-3.8-flash`)** and displays detection chips + collapsible Agent Trace pills.
- **Tool Calling (`ai/tools.py`):** Structured JSON-Schema tools compatible with both Gemini `functionDeclarations` and MCP (`GET /api/tools`, `POST /api/tools/call`).
- **MCP Server (`mcp_server.py`):** JSON-RPC 2.0 server supporting `initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read`, `prompts/list`, and `prompts/get` over **stdio** (`python mcp_server.py`) and HTTP (`POST /api/mcp`).
- **RAG Pipeline (`ai/rag.py`):** Pure-Python TF-IDF + cosine similarity retriever indexing the campus KB, SOP policies, `SKILL.md` docs, and resolved SQLite tickets (`POST /api/rag/query`).
- **Skills (`skills/*/SKILL.md`, `ai/skills.py`):** 6 declarative procedural skills (`wifi-triage`, `electrical-hazard`, `plumbing-geyser`, `hostel-lockout`, `vision-inspection`, `ticket-escalation`).
- **Sub-Agents (`ai/subagents.py`):** `GIKFixOrchestrator` delegating to `VisionTriageSubAgent`, `TriageSubAgent`, `RAGSupportSubAgent`, and `TicketOpsSubAgent`.
- **AI Capabilities Tab:** Use the **AI Capabilities (Demo)** tab in the web UI to interactively demonstrate RAG, Tool Calling, MCP, Skills, Sub-Agents, and YOLO status live.

### Quick Start
1. Open PowerShell / Command Prompt and navigate to the project directory:
   ```powershell
   cd gikfix
   ```
2. Start the GIKFix server:
   ```powershell
   python run.py
   ```
3. Open your web browser at:
   ```
   http://127.0.0.1:8000
   ```

### Running Automated Test Suite & Vision Verification
```powershell
python tests/run_all_tests.py
python scripts/demo_vision_pipeline.py
```

---

## 👥 Seed Accounts (Role Switcher)
Use the **Role Switcher** in the top navigation bar to test all roles instantly:
- **Student (Lead):** Muhammad Sudais Khan (`2024471`)
- **Student:** Muhammad Abdullah Saleem (`2024329`)
- **Student:** Ezaan Ul Hassan (`2024163`)
- **Faculty:** Dr. Khalid Amin FCS (`FAC-301`)
- **Staff:** Rashid Mehmood Library (`STAFF-105`)
- **Admin:** Campus Estate Office (`ADMIN-01`)
- **Electrician:** Tariq Mehmood (`WORKER-E1`)
- **Plumber:** Aslam Khan (`WORKER-P1`)
- **IT Tech:** Farhan Ali (`WORKER-IT1`)
