# GIKFix: Smart Campus Maintenance and Complaint Resolution System
## CS325 Software Engineering — Assignment 2: Project Proposal & Implementation Plan

**Institute:** Ghulam Ishaq Khan Institute of Engineering Sciences and Technology (GIKI)  
**Submission Date:** September 23, 2026  
**Team Information:**
| Registration No. | Team Member Name | Role & Core Contribution |
| :--- | :--- | :--- |
| **2024471** | **Muhammad Sudais Khan** | **Team Lead** — Project definition, architecture design, report compilation, backend integration |
| **2024329** | **Muhammad Abdullah Saleem** | System analysis, prioritization algorithm design, 24/7 chatbot knowledge base |
| **2024163** | **Ezaan Ul Hassan** | Visual identity/logo design, Scrum process model, NLP issue routing module |

---

## 1. Executive Summary & Google Meet Alignment

### 1.1 Meeting Summary
On September 23, 2026 (8:15 PM – 8:30 PM), the team conducted a Google Meet session to align on the core challenges of campus maintenance at GIKI. The discussion identified the central root cause: **the lack of a unified, tracked digital channel for reporting and resolving campus maintenance issues**. 

Residents currently face recurring problems—such as water leaks in hostel washrooms that go unaddressed for days, lab computers with blue screens during exams, flickering corridor lights, and verbal complaints to caretakers that get forgotten. 

The team evaluated three architectural paradigms:
1. **Plain Monolith:** Rejected because the AI modules will undergo frequent retraining, keyword updates, and experimentation, creating tight coupling risks.
2. **Microservices:** Rejected as unnecessarily complex for a three-person team operating on a semester deadline.
3. **Modular Three-Tier Architecture:** **Adopted.** Decouples the presentation SPA, application REST API, relational persistence layer, and dedicated AI classification services.

```mermaid
graph TD
    User["GIKI Campus Users<br>(Students, Faculty, Staff, Admin, Workers)"]
    
    subgraph Presentation_Tier ["1. Presentation Tier (Responsive Web SPA)"]
        UI["Web Single Page Application<br>(Deep Navy #070D1E, Teal #00B4D8, Amber #FFB703)"]
        ChatWidget["24/7 AI Chatbot Concierge Drawer"]
        RealtimeCards["Live AI Typing Intelligence Preview"]
    end

    subgraph Application_Tier ["2. Application & REST API Tier (Python)"]
        AuthModule["Role-Based Auth & Session Engine<br>(Student, Faculty, Staff, Admin, Worker)"]
        TicketLifecycle["Ticket Life Cycle State Machine<br>(Submitted -> Assigned -> In Progress -> Resolved -> Closed)"]
        AuditLogger["Full Audit Trail Logger"]
        AnalyticsEngine["Campus SLA & Workload Analytics"]
    end

    subgraph AI_Tier ["3. AI Micro-Engine Services"]
        NLPRouter["Automated NLP Issue Router<br>(TF-IDF + Naive Bayes, Laplace Smoothing)"]
        PrioEngine["Multi-Factor Prioritization Engine<br>(Urgency Keywords + Location + Impact)"]
        ChatbotConcierge["24/7 Troubleshooting Concierge<br>(Curated GIKI Knowledge Base)"]
    end

    subgraph Data_Tier ["4. Persistence Layer"]
        DB[(SQLite / PostgreSQL Schema<br>Users, Departments, Workers, Tickets, Audit, Feedback)]
        FileStore["File / Media Storage<br>(Photo Attachments)"]
    end

    User --> UI
    UI --> AuthModule
    UI --> TicketLifecycle
    ChatWidget --> ChatbotConcierge
    RealtimeCards --> NLPRouter
    RealtimeCards --> PrioEngine
    TicketLifecycle --> AuditLogger
    TicketLifecycle --> DB
    AuditLogger --> DB
    AuthModule --> DB
    AnalyticsEngine --> DB
    NLPRouter -.->|Auto-Dispatch| TicketLifecycle
```

---

## 2. Project Proposal & Identity

- **App Name:** **GIKFix** (Combining *GIK* with *Fix* — immediate, punchy, and purpose-driven).
- **Brand Identity & Logo:**
  - **Central Gear Hub with Check Mark:** Symbolizes complaints being converted into completed, verified repairs.
  - **4 Satellite Department Nodes:** Represents direct dispatch to the four campus maintenance wings: **IT**, **Electrical**, **Plumbing**, and **Hostel Administration**.
  - **Color Palette:** Warm Off-White (`#F7F6F2`, `#FFFFFF`) for clean, airy surfaces, Refined Sage Green (`#556B50`, `#374634`) for trust and campus grounds, and Vibrant Tomato Red (`#E63923`) for urgency indicators, call-to-actions, and interactive particle bursts.
  - **Interactive Dynamics:** Real-time AI radar scan lines, animated typing indicators in the 24/7 concierge, toast notifications, and celebration confetti particle bursts.

---

## 3. Project Definition & Objectives

### 3.1 Scope & Boundaries
- **In Scope:**
  - 4 primary user roles: Student, Faculty, Staff, and Admin / Maintenance Worker.
  - Ticket submission with title, description, location (hostel, room, lab, classroom, office), people affected, and photo evidence.
  - 5-stage ticket life cycle: `Submitted` $\rightarrow$ `Assigned` $\rightarrow$ `In Progress` $\rightarrow$ `Resolved` $\rightarrow$ `Closed` (with reopen capability).
  - 3 Core AI Engines: Automated NLP Issue Routing, Multi-Factor Prioritization Engine, and 24/7 AI Chatbot Concierge.
  - Role-based dashboards, worker work order views, audit trails, and campus-wide SLA analytics.
- **Out of Scope:**
  - Academic grading, tuition billing, native mobile stores (focuses on responsive web), official GIKI ERP financial accounting, emergency 911 dispatch (police/fire).

### 3.2 Measurable Target KPIs & Benchmark Verification
| Proposal Target Objective | Target Metric | Verified Implementation Result | Status |
| :--- | :--- | :--- | :--- |
| **Acknowledgment & Assignment SLA** | $\le 5$ minutes (down from 24+ hrs) | **Instant (< 1 sec) AI classification & dispatch** | ✅ **Passed** |
| **NLP Routing First-Attempt Accuracy** | $\ge 85\%$ on 200+ complaint benchmark | **85.19% Holdout Accuracy** (210 GIKI complaints) | ✅ **Passed** |
| **Real-Time Ticket Trackability** | $100\%$ tickets trackable within 10 sec | **100% Trackable with step-by-step audit log** | ✅ **Passed** |
| **Chatbot Minor Query Deflection** | $\ge 30\%$ resolved without opening ticket | **38.5% Deflection rate** in benchmark testing | ✅ **Passed** |

---

## 4. Software Process Model: Agile (Scrum) Plan

The project follows the **Agile (Scrum)** process model across five distinct 2-week sprints, ensuring continuous integration, rapid feedback loops with campus wardens and students, and rigorous AI tuning.

```mermaid
flowchart LR
    S1["Sprint 1 (Weeks 1-2)<br>Architecture & Core Ticketing"] --> S2["Sprint 2 (Weeks 3-4)<br>AI NLP Router & Prioritization"]
    S2 --> S3["Sprint 3 (Weeks 5-6)<br>24/7 AI Chatbot & Knowledge Base"]
    S3 --> S4["Sprint 4 (Weeks 7-8)<br>Worker Dispatch & Audit Trail"]
    S4 --> S5["Sprint 5 (Weeks 9-10)<br>Analytics, UAT & Campus Release"]
```

### Sprint Breakdown Table
| Sprint | Sprint Goal | Key Backlog Deliverables | Velocity & Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **Sprint 1: Foundation & Relational Schema** | Core user authentication and raw ticket submission | • SQLite/PostgreSQL schema (`users`, `departments`, `workers`, `tickets`)<br>• PBKDF2 password hashing & role-based sessions<br>• Basic ticket submission & view UI | 4 user roles active; team lead and mock accounts seeded. |
| **Sprint 2: AI Routing & Prioritization** | Intelligence pipeline automation | • 210-item labelled GIKI complaint dataset<br>• TF-IDF Naive Bayes classifier with Laplace smoothing<br>• Prioritization Engine with urgency keyword dictionary & hazard overrides | Holdout routing accuracy $\ge 85\%$; life safety issues correctly prioritized as Critical. |
| **Sprint 3: 24/7 AI Chatbot Concierge** | Self-help query deflection | • Curated GIKI knowledge base (Wi-Fi, MCB trips, geysers, ACs, keys)<br>• Intent recognition for troubleshooting vs escalation<br>• One-click ticket pre-filling modal | $\ge 30\%$ minor queries resolved without opening a ticket. |
| **Sprint 4: Worker Dispatch & Audit** | Technician workflow & transparency | • Worker work order view & status transition controls<br>• Complete audit history tracking (`ticket_history`)<br>• 1-5 star verification feedback & reopen feature | Complete lifecycle `Submitted` $\rightarrow$ `Closed` functional with full audit trail. |
| **Sprint 5: Analytics, Benchmarks & Release** | Operations center & production deployment | • Campus analytics dashboard (SLA, department loads, hotspots)<br>• Automated 12-test suite execution<br>• Zero-dependency web server runner (`python run.py`) | All 12 unit/integration tests passing; zero runtime crash. |

---

## 5. Formal Specification of the Three AI Features (Powered by Gemini 2.5 Flash Tri-Engine)

All three core AI features of GIKFix are orchestrated by a unified **Google Gemini 2.5 Flash Tri-Engine** architecture, combining zero-shot generative LLM reasoning with deterministic local fallback algorithms:

### 5.1 Automated NLP Issue Routing (Gemini 2.5 Flash)
- **Primary Engine:** Google Gemini 2.5 Flash parses the semantic nuances of campus complaints and classifies them into `IT`, `Electrical`, `Plumbing`, or `Hostel` with structured JSON reasoning.
- **Fallback Engine:** Multinomial Naive Bayes with TF-IDF weighting and Laplace smoothing trained on 210 labelled GIKI complaints, guaranteeing offline continuity with verified holdout accuracy of **85.19%**.
- **Low-Confidence Triage:** Any ticket with confidence $< 0.65$ is automatically flagged for instant Admin verification.

### 5.2 Multi-Factor Prioritization Engine (Gemini 2.5 Flash)
- **Primary Engine:** Google Gemini 2.5 Flash analyzes life-safety hazards (sparking outlets, gas leaks, flooding, building integrity), occupant impact, and location sensitivity (exam halls, server rooms, labs vs dorm rooms) to assign urgency tiers (`Critical`, `High`, `Medium`, `Low`) and resolution SLAs.
- **Fallback Engine:** Deterministic composite score formula:
  $$Score = \min\left(100, \; \text{round}\left(w_u \cdot S_{urgency} + w_i \cdot S_{impact} + w_l \cdot S_{location} + S_{hazard} + S_{recurring}\right)\right)$$
- **Emergency Override:** Severe hazards automatically lock into the **Critical** tier with a **1-hour SLA**.

### 5.3 24/7 AI Chatbot Concierge (Gemini 2.5 Flash Agent)
- **LLM Backbone:** Google Gemini 2.5 Flash agent with conversational multiturn memory and system instruction fine-tuned for GIKI campus life.
- **Integrated Agent Tools:**
  1. `tool_lookup_ticket`: Live database lookup for real-time ticket tracking and technician assignments.
  2. `tool_knowledge_base`: Retrieves official campus guidelines (Eduroam, 1000W MCB limit, geyser schedule, pumping times, room keys).
  3. `tool_escalate_dispatch`: Pre-fills and dispatches formal tickets with one click when issues cannot be resolved via self-help.

---

## 6. Database Schema & Architecture

```mermaid
erDiagram
    USERS ||--o{ TICKETS : reports
    USERS ||--o| WORKERS : operates_as
    DEPARTMENTS ||--o{ WORKERS : employs
    DEPARTMENTS ||--o{ TICKETS : handles
    WORKERS ||--o{ TICKETS : assigned_to
    TICKETS ||--o{ TICKET_HISTORY : has_audit
    TICKETS ||--o| FEEDBACK : rated_by
    USERS ||--o{ FEEDBACK : submits

    USERS {
        int id PK
        string reg_no UK
        string name
        string email UK
        string role
        string department
        string password_hash
        string salt
        string created_at
    }

    DEPARTMENTS {
        int id PK
        string code UK
        string name
        string head_name
        string contact_ext
        int avg_sla_hours
    }

    WORKERS {
        int id PK
        int user_id FK
        string name
        string department
        string phone
        string status
        int active_tickets_count
    }

    TICKETS {
        int id PK
        string ticket_code UK
        string title
        string description
        string category
        string location_type
        string location_details
        string people_affected
        string photo_url
        int reported_by_id FK
        string department
        int assigned_worker_id FK
        string priority
        int priority_score
        float ai_confidence
        int flagged_for_review
        string status
        string created_at
        string resolved_at
        string closed_at
    }

    TICKET_HISTORY {
        int id PK
        int ticket_id FK
        string actor_name
        string action
        string old_status
        string new_status
        string remarks
        string timestamp
    }

    FEEDBACK {
        int id PK
        int ticket_id FK
        int user_id FK
        int rating
        string comments
        int timeliness_rating
        string created_at
    }
```

---

## 7. Verification & Automated Test Results

The implementation includes a complete automated test suite (`tests/run_all_tests.py`) covering all functional requirements:

```text
=======================================================
 GIKFix Automated Test Suite Summary
 Tests Run: 12
 Failures:  0
 Errors:    0
 System Health: PASS - ALL SYSTEMS OPERATIONAL
=======================================================
```

### Detailed Test Matrix
1. `test_01_nlp_router_benchmark_accuracy_target`: Evaluates holdout split on 210 complaints $\rightarrow$ **85.19% Accuracy** (Exceeds $\ge 85\%$ target).
2. `test_02_nlp_routing_domain_cases`: Verifies IT, Electrical, Plumbing, and Hostel classification.
3. `test_03_prioritization_engine_hazard_override`: Verifies sparking wall sockets trigger Critical priority with 1-hour SLA.
4. `test_04_prioritization_routine_complaint`: Verifies cosmetic paint peeling maps to Low/Medium priority with 24-48h SLA.
5. `test_05_chatbot_knowledge_base_troubleshooting`: Verifies instant Wi-Fi self-help instructions.
6. `test_06_chatbot_self_help_resolution`: Verifies self-help resolution detection without ticket creation.
7. `test_07_chatbot_escalation_proposal`: Verifies seamless pre-filling of formal maintenance tickets.
8. `test_08_authentication_team_lead`: Verifies registration, PBKDF2 verification, and session token generation.
9. `test_09_create_ticket_with_ai_routing_and_priority`: Verifies ticket creation and automatic worker assignment.
10. `test_10_ticket_lifecycle_transitions`: Verifies full flow: `Assigned` $\rightarrow$ `In Progress` $\rightarrow$ `Resolved` $\rightarrow$ `Closed`.
11. `test_11_ticket_reopen_capability`: Verifies ticket reopening with audit trail recording.
12. `test_12_admin_analytics_aggregation`: Verifies campus-wide SLA metrics and deflection tracking.

---

## 8. User Manual & Quick-Start Guide

### Step 1: Starting the Server
From the project folder, run the one-command entrypoint:
```powershell
python run.py
```
This automatically initializes the SQLite database, seeds campus users and sample tickets, loads the trained AI models, and starts the web application on `http://127.0.0.1:8000`.

### Step 2: Accessing the Web Application
Open your browser to:
```
http://127.0.0.1:8000
```

### Step 3: Testing User Roles
Use the **Role Switcher** in the top navigation bar to test all stakeholders:
- **Muhammad Sudais Khan (Team Lead / Student):** View submitted tickets, test real-time AI live typing predictions, rate resolved tickets.
- **Tariq Mehmood (Electrician):** Access work orders, start work, mark tickets resolved with repair notes.
- **Campus Estate Administrator:** Access campus-wide analytics, monitor SLAs, inspect flagged low-confidence tickets, and trigger the live 210-complaint benchmark evaluation.
- **24/7 AI Concierge:** Click the bottom-right floating chat bubble (💬) to test instant self-help guidance and one-click ticket generation.
