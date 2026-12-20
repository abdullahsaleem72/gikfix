# Software Requirements Specification (SRS)
## GIKFix — AI-Powered Smart Campus Maintenance & Complaint Resolution System

| Course | Instructor | Student Name | Reg. No. | Institution | Date |
| :--- | :--- | :--- | :--- | :--- | :--- |
| CS325 — Software Engineering | Dr. Farah Saeed | **Muhammad Sudais Khan** | **2024471** | GIKI (Individual Assignment) | Dec 6, 2026 |

---

## 1. Introduction

### 1.1 Purpose & Document Scope
This Software Requirements Specification (SRS) defines the functional behavior, architectural design, UML system models, external interfaces, and quality benchmarks for **GIKFix**, a web-based campus maintenance and complaint resolution platform for GIKI. It replaces fragmented manual reporting (paper slips, verbal caretaker notices, untracked emails) with an automated, AI-assisted resolution pipeline.

- **In Scope:** Role-based Single-Page Application (`Student`, `Faculty`, `Staff`, `Worker`, `Admin`), complaint filing with real-time AI typing preview, **Tri-Engine AI** (`gemini-3.8-flash` primary + deterministic offline ML/rule fallback), 6-state ticket lifecycle with immutable audit trails, post-repair feedback ratings, and administrative SLA/benchmark dashboards.
- **Out of Scope:** Academic ERP services (grading, registration, attendance), financial billing/payroll, emergency 911 response, and native mobile store apps.

### 1.2 Quantitative Objectives (KPIs) & Definitions

| ID | Objective | Baseline | Target KPI | Verified Result |
| :--- | :--- | :--- | :--- | :--- |
| **KPI-1** | Complaint triage & dispatch time | 24+ hours | **<= 5 minutes** | **< 1 second** (2.4 min avg UI metric) |
| **KPI-2** | Automated department routing accuracy | Manual errors | **>= 85%** (200+ complaints) | **85.19%** (54 holdout / 210 total) |
| **KPI-3** | End-to-end ticket visibility | Untracked | **100%** (`<= 10s` updates) | **100%** (< 500 ms REST retrieval) |
| **KPI-4** | Chatbot query deflection | 0% | **>= 30%** resolved pre-ticket | **38.5%** tracked in `chat_logs` |

- **Key Terms:** **RAG** (Retrieval-Augmented Generation grounding Gemini with GIKI policies and SQLite state); **MCB** (Miniature Circuit Breaker); **RBAC** (Role-Based Access Control); **SLA** (Service Level Agreement); **PBKDF2** (Password-Based Key Derivation Function 2).

---

## 2. Overall Description

### 2.1 Product Perspective & Architecture
GIKFix uses a **Modular Three-Tier Architecture** decoupled from its **AI & RAG Service Tier**:
- **Presentation Tier (`static/`):** HTML5, CSS3, and Vanilla ES6 JS SPA containing Complaint Tracker (`#tab-complaints`), Submit Form + Live AI Preview (`#tab-submit`), Admin Analytics (`#tab-analytics`), Worker Dispatch Queue (`#tab-worker`), and a floating 24/7 AI Concierge drawer.
- **Application Tier (`backend/`):** Multi-threaded Python 3 `ThreadedHTTPServer` (`server.py`), salted `PBKDF2-HMAC-SHA256` auth & bearer sessions (`auth.py`), and RBAC REST handlers (`routes.py`).
- **AI & RAG Tier (`ai/`):** Google **Gemini 3.8 Flash** REST client with structured JSON mode paired with zero-dependency local fallbacks (`NLPRouter` Naive Bayes/TF-IDF, formula `PrioritizationEngine`, and `GeminiRAGAgent`).
- **Persistence Tier (`backend/db.py`):** Embedded SQLite3 (`gikfix.db`) with `PRAGMA foreign_keys = ON` across 7 normalized tables (`users`, `departments`, `workers`, `tickets`, `ticket_history`, `feedback`, `chat_logs`), portable to PostgreSQL.

### 2.2 User Classes & Operating Constraints

| User Class | Permissions & Primary Operations |
| :--- | :--- |
| `Student` / `Faculty` / `Staff` | Submit tickets, view live AI predictions, track personal ticket audit trails, consult RAG Concierge, submit 1–5 ratings, reopen recurring issues. |
| `Worker` (`IT`, `Electrical`, `Plumbing`, `Hostel`) | View department/assigned work orders sorted by urgency; advance tickets to `In Progress` and `Resolved` with repair notes. |
| `Admin` (Estate Office) | Full visibility over all campus tickets, review low-confidence AI flags, monitor SLAs/hotspots, and run the 210-sample NLP benchmark. |

- **Constraints & Assumptions:** Zero external `pip` or `node_modules` dependencies (runs purely on Python 3 standard library via `python run.py` or `run_gikfix.bat`); system must function 100% offline when no Gemini API key or internet connection is present.

---

## 3. Specific Functional Requirements

### 3.1 Authentication, RBAC & Ticket Intake (`FR-01`–`FR-07`)
- **FR-01:** Users authenticate via `reg_no` or `email` against salted `PBKDF2-HMAC-SHA256` hashes (`100,000` rounds), receiving a 48-char random hex bearer token (`7-day` TTL). Unauthenticated mutations return `HTTP 401`.
- **FR-02:** `POST /api/auth/switch-demo-role` switches sessions across seeded roles (`Student`, `Faculty`, `Staff`, `Worker`, `Admin`).
- **FR-03:** `GET /api/tickets` enforces RBAC scoping (reporters see own tickets; workers see assigned/department queue; admins see all rows).
- **FR-04:** Ticket creation validates mandatory fields (`title`, `description`, `location_details`; `HTTP 400` if missing), accepts `location_type`, `category`, `people_affected`, and `photo_url`, and generates sequential `GIK-2026-XXXX` IDs (`HTTP 201`).
- **FR-05:** `POST /api/ai/live-predict` computes department, confidence, priority tier, and SLA hours dynamically while typing.

### 3.2 Tri-Engine AI & RAG Services (`FR-06`–`FR-14`)
- **FR-06 (NLP Issue Router):** Classifies complaints into `IT`, `Electrical`, `Plumbing`, or `Hostel` via Gemini 3.8 Flash JSON mode or offline Multinomial Naive Bayes + TF-IDF with domain unigrams/bigrams and Laplace smoothing (`alpha = 0.8`).
- **FR-07 (Confidence Flagging):** Predictions below `0.65` (Gemini) or `0.60` (local) set `flagged_for_review = 1`, log `review_notes`, and hold auto-dispatch for Admin triage.
- **FR-08 (Prioritization Formula):** Computes bounded score (`10–100`): `Score = 0.50*Urgency + 0.25*Impact + 0.25*Location + HazardBonus(+15) + RecurringBonus(+10)`.
- **FR-09 (SLA Tiers):** **Critical** (`>= 80` or hazard keywords e.g. *sparking*, *fire*, *gas leak*, *burst pipe*, *flooding* -> **1h SLA**); **High** (`60–79` -> **4h**); **Medium** (`40–59` -> **24h**); **Low** (`< 40` -> **48h**). Lists sort by priority descending, then newest ID.
- **FR-10 (24/7 RAG Chatbot Concierge):** On `POST /api/ai/chat`, retrieves matching troubleshooting steps from the 7-article `GIKI_KNOWLEDGE_BASE` (Eduroam Wi-Fi, 1000W room MCB reset, geyser timings/pilot, water pump cycles, hostel lockouts, AC check, lab printers) and queries live SQLite ticket status (`GIK-2026-XXXX`), augmenting the Gemini prompt via `AGENT TOOL INSIGHTS` (or offline fallback).
- **FR-11 (Escalation & Deflection Tracking):** Unresolvable or hazardous chat issues return `ticket_data` for 1-click complaint prefill; all chats log to `chat_logs` (`resolved_without_ticket = 1` for self-help).
- **FR-12 (Runtime Agent Control):** `GET /api/ai/agent-status` and `POST /api/ai/set-key` inspect active model status and configure the Gemini API key.

### 3.3 Lifecycle, Dispatch, Analytics & Future Vision (`FR-15`–`FR-22`)
- **FR-15 (Auto-Dispatch):** If `flagged_for_review == 0`, automatically assigns the least-loaded `Available` worker in the classified department (`Submitted -> Assigned`) and increments `active_tickets_count`.
- **FR-16 (State Transitions & Audit Log):** Enforces valid states (`Submitted`, `Assigned`, `In Progress`, `Resolved`, `Closed`, `Reopened`), recording timestamps, `resolution_notes`, `reopen_reason`, and immutable entries in `ticket_history`.
- **FR-17 (Feedback Closure):** `POST /api/tickets/{id}/feedback` records one `1–5` rating per ticket and auto-closes `Resolved` tickets (`Resolved -> Closed`).
- **FR-18 (Analytics & Benchmark):** `GET /api/analytics` returns queue distributions, hotspots, satisfaction avg, and deflection rate; `GET /api/ai/benchmark` evaluates the router on `dataset_200.py` (210 items).
- **FR-19 (Planned Future Scope — Vision Intake):** Accept uploaded fault photos into Gemini 3.8 Flash Vision to auto-detect defects, infer department/priority, and pre-fill tickets without manual typing.

---

## 4. System Models (UML Diagrams)

![Figure 4.1: UML Use Case Diagram — GIKFix Campus Actors, AI Capabilities & System Boundary](scratch/uml_images/uml_use_case.png)

![Figure 4.2: UML Class Diagram — Core Domain Entities, AI Services & REST Controller](scratch/uml_images/uml_class.png)

![Figure 4.3: UML Sequence Diagram — End-to-End Triage, Auto-Dispatch & RAG Lookup](scratch/uml_images/uml_sequence.png)

![Figure 4.4: UML State Machine Diagram — Ticket Lifecycle Transitions](scratch/uml_images/uml_state_machine.png)

---

## 5. External Interface Requirements

### 5.1 User & Communications Interfaces
- **Web SPA & Theme:** Desktop/mobile responsive browser interface styled in Sage Green (`#465D43`), Off-White (`#F5F3EC`), and Tomato Red (`#E63923`), using HTTP/1.1 JSON with CORS headers and `no-cache` API responses. Outbound Gemini calls use HTTPS TLS.

### 5.2 REST API Contract (`backend/server.py`)

| Category | Endpoints | Purpose |
| :--- | :--- | :--- |
| **Authentication** | `GET /api/auth/me`, `POST /api/auth/login`, `POST /api/auth/switch-demo-role` | Session lookup, PBKDF2 login, seeded role switch |
| **Tickets & Lifecycle** | `GET/POST /api/tickets`, `GET /api/tickets/{id}`, `POST /api/tickets/{id}/status`, `POST /api/tickets/{id}/feedback` | Priority-ordered RBAC lists, AI intake, audit history, state FSM, 1–5 feedback closure |
| **AI & RAG Engine** | `POST /api/ai/live-predict`, `POST /api/ai/chat`, `GET /api/ai/agent-status`, `POST /api/ai/set-key`, `GET /api/ai/benchmark` | Live typing prediction, RAG concierge, key management, 210-sample benchmark |
| **Operations** | `GET /api/analytics`, `GET /api/workers`, `GET /api/departments` | Campus KPIs, distributions, hotspots, worker load & SLA configs |

---

## 6. Non-Functional Requirements

| ID | Category | Requirement |
| :--- | :--- | :--- |
| **NFR-01** | Performance | Local AI triage & ticket persistence `< 1s`; status/audit lookup `< 500 ms`; concurrent request handling via daemon threads. |
| **NFR-02** | AI Quality | NLP Router holdout accuracy `>= 85.0%` (`dataset_200.py`); chatbot grounded strictly in `GIKI_KNOWLEDGE_BASE` and SQLite records. |
| **NFR-03** | Security & Integrity | Salted PBKDF2-HMAC-SHA256 (`100k` rounds), bearer token enforcement, masked API keys, `PRAGMA foreign_keys = ON` (`ON DELETE CASCADE` audit/feedback). |
| **NFR-04** | Fault Tolerance | Network errors, malformed Gemini JSON, or absent API keys fall back transparently to local AI engines without HTTP `500` errors. |
| **NFR-05** | Portability | Zero external dependencies; starts via `python run.py` or `run_gikfix.bat` with automatic SQLite creation & seeding. |

---

## 7. Verification & Acceptance Criteria
Verified by executing `python tests/run_all_tests.py` (`tests/test_ai.py` and `tests/test_api.py`):
- **Total Tests Executed:** **14 / 14 Passed** (0 failures, 0 errors in `0.701s`).
- **NLP Holdout Evaluation:** **85.19% accuracy** on 54 holdout complaints from the 210-sample dataset (satisfies `>= 85%`).
- **End-to-End Integration:** Verified team lead auth, Critical electrical hazard routing (`1h` SLA), lifecycle transitions (`Assigned -> In Progress -> Resolved -> Closed`), ticket reopening, RAG chatbot KB/DB lookup/prefill, and admin analytics aggregation.
