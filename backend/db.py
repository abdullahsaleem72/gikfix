"""
GIKFix Database Module
SQLite database schema, connection helper, per-user salted PBKDF2-HMAC-SHA256
password hashing, and initial seed data for GIKI campus.
Zero external dependencies (pure Python standard library).
"""

import datetime
import hashlib
import os
import secrets
import sqlite3
from typing import Optional

DEFAULT_DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gikfix.db")
DEFAULT_DEMO_PASSWORD = "123456"

# Canonical seeded demo login IDs (all hashed with unique per-user salts)
DEMO_ACCOUNT_REG_NOS = (
    "2024471", "2024329", "2024163",
    "FAC-301", "STAFF-105", "ADMIN-01",
    "WORKER-E1", "WORKER-P1", "WORKER-IT1", "WORKER-H1",
)

# Canonical GIKI Campus Locations for Student & Admin Registration / Complaint Overrides
GIKI_HOSTELS = [
    "Hostel 1",
    "Hostel 2",
    "Hostel 3",
    "Hostel 4",
    "Hostel 5",
    "Hostel 6",
    "Hostel 7",
    "Hostel 8",
    "Hostel 9",
    "Hostel 10",
    "Hostel 11",
    "Hostel 12",
    "Girls Hostel (New)",
    "Girls Hostel (Old)",
    "Graduate Hostel",
]

GIKI_FACULTY_BUILDINGS = [
    "New Academic Block",
    "Faculty of Computer Science and Engineering (FCSE)",
    "Faculty of Chemical and Materials Engineering (FMCE)",
    "Faculty of Mechanical Engineering (FME)",
    "Faculty of Electrical Engineering (FEE)",
    "Faculty of Engineering Sciences (FES)",
    "Faculty of Management Sciences (MGS)",
    "Administration Block",
    "Academic Block (ACB)",
    "Brabers Building",
    "Central Library",
    "Agha Hasan Abedi Auditorium",
    "Campus Estate & Maintenance Office",
]

COMPLAINT_CATEGORIES = [
    "Electrical",
    "Plumbing",
    "IT & Network",
    "Hostel & Furniture",
    "Hot Water / Geyser",
    "HVAC / Cooling",
    "Safety Hazard",
    "Lighting",
    "General Maintenance",
]

SEEDED_USER_LOCATIONS = {
    "2024471": ("Hostel 8", "112", None, None),
    "2024329": ("Hostel 1", "205", None, None),
    "2024163": ("Hostel 4", "209", None, None),
    "FAC-301": (None, None, "Faculty of Computer Science and Engineering (FCSE)", "F-301"),
    "STAFF-105": (None, None, "Central Library", "LIB-105"),
    "ADMIN-01": (None, None, "Administration Block", "Estate-01"),
}

SEEDED_TICKET_LOCATIONS = {
    "GIK-2026-0001": ("standard", "hostel", "Hostel 8", "112", None, None, 0),
    "GIK-2026-0002": ("standard", "hostel", "Hostel 1", "Wing B 1F", None, None, 1),
    "GIK-2026-0003": ("standard", "faculty", None, None, "Faculty of Computer Science and Engineering (FCSE)", "Lab 2", 1),
    "GIK-2026-0004": ("standard", "hostel", "Hostel 4", "209", None, None, 0),
    "GIK-2026-0005": ("standard", "faculty", None, None, "Central Library", "2nd Floor Hall", 1),
    "GIK-2026-0006": ("standard", "hostel", "Hostel 7", "Floor 2 Boiler", None, None, 1),
    "GIK-2026-0007": ("standard", "faculty", None, None, "Administration Block", "Estate-01", 0),
}


def get_db_path() -> str:
    """Allows tests to override DB location via GIKFIX_DB_PATH without touching live data."""
    override = os.environ.get("GIKFIX_DB_PATH", "").strip()
    return override if override else DEFAULT_DB_FILE


# Backwards-compatible alias
DB_FILE = DEFAULT_DB_FILE


def get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hashes a password with PBKDF2-HMAC-SHA256 (100,000 iterations)."""
    if not salt:
        salt = secrets.token_hex(16)
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100000,
    ).hex()


def make_salted_hash(password: str) -> tuple:
    """Generates a unique random salt and PBKDF2-HMAC-SHA256 password hash."""
    salt = secrets.token_hex(16)
    return hash_password(password, salt), salt


def _migrate_static_salt_demo_accounts(conn: sqlite3.Connection) -> None:
    """Upgrades any seeded accounts still using the legacy static salt to per-user random salts + '123456'."""
    cur = conn.cursor()
    placeholders = ",".join("?" for _ in DEMO_ACCOUNT_REG_NOS)
    cur.execute(
        f"SELECT id, reg_no, salt FROM users WHERE reg_no IN ({placeholders})",
        DEMO_ACCOUNT_REG_NOS,
    )
    rows = cur.fetchall()
    updated = 0
    for row in rows:
        if row["salt"] == "gikfix_salt_2026":
            new_hash, new_salt = make_salted_hash(DEFAULT_DEMO_PASSWORD)
            cur.execute(
                "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                (new_hash, new_salt, row["id"]),
            )
            updated += 1
    if updated:
        conn.commit()


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table_name})")
    return {row["name"] for row in cur.fetchall()}


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """
    Idempotent schema migration for existing SQLite databases.
    Adds default location fields to `users` and structured target location /
    override / submission_mode fields to `tickets`, and backfills seeded rows.
    """
    cur = conn.cursor()

    user_cols = _table_columns(conn, "users")
    user_migrations = [
        ("hostel", "TEXT"),
        ("room_number", "TEXT"),
        ("faculty_building", "TEXT"),
        ("office_number", "TEXT"),
    ]
    for col, col_type in user_migrations:
        if col not in user_cols:
            cur.execute(f"ALTER TABLE users ADD COLUMN {col} {col_type}")

    ticket_cols = _table_columns(conn, "tickets")
    ticket_migrations = [
        ("submission_mode", "TEXT DEFAULT 'standard'"),
        ("location_scope", "TEXT DEFAULT 'hostel'"),
        ("target_hostel", "TEXT"),
        ("target_room_number", "TEXT"),
        ("target_faculty_building", "TEXT"),
        ("target_office_number", "TEXT"),
        ("is_custom_location", "INTEGER DEFAULT 0"),
    ]
    for col, col_type in ticket_migrations:
        if col not in ticket_cols:
            cur.execute(f"ALTER TABLE tickets ADD COLUMN {col} {col_type}")

    # Backfill default locations on seeded accounts if not yet populated
    for reg_no, (hostel, room, fac_bldg, office) in SEEDED_USER_LOCATIONS.items():
        cur.execute(
            """
            UPDATE users
            SET hostel = COALESCE(hostel, ?),
                room_number = COALESCE(room_number, ?),
                faculty_building = COALESCE(faculty_building, ?),
                office_number = COALESCE(office_number, ?)
            WHERE reg_no = ?
            """,
            (hostel, room, fac_bldg, office, reg_no),
        )

    # Backfill structured location metadata on seeded tickets if not yet populated
    for code, (mode, scope, hostel, room, fac_bldg, office, is_custom) in SEEDED_TICKET_LOCATIONS.items():
        cur.execute(
            """
            UPDATE tickets
            SET submission_mode = COALESCE(NULLIF(submission_mode, ''), ?),
                location_scope = CASE
                    WHEN target_hostel IS NULL AND target_faculty_building IS NULL THEN ?
                    WHEN target_faculty_building IS NOT NULL THEN 'faculty'
                    ELSE location_scope
                END,
                target_hostel = COALESCE(target_hostel, ?),
                target_room_number = COALESCE(target_room_number, ?),
                target_faculty_building = COALESCE(target_faculty_building, ?),
                target_office_number = COALESCE(target_office_number, ?),
                is_custom_location = CASE
                    WHEN target_hostel IS NULL AND target_faculty_building IS NULL THEN ?
                    ELSE is_custom_location
                END
            WHERE ticket_code = ?
            """,
            (mode, scope, hostel, room, fac_bldg, office, is_custom, code),
        )
    # Normalize any migrated faculty tickets whose default column was 'hostel'
    cur.execute(
        """
        UPDATE tickets
        SET location_scope = 'faculty'
        WHERE target_faculty_building IS NOT NULL AND TRIM(target_faculty_building) != ''
        """
    )

    conn.commit()


def init_db(force: bool = False, db_path: Optional[str] = None):
    """Initializes the SQLite schema, seeds if empty, and runs idempotent migrations."""
    target = db_path or get_db_path()
    parent = os.path.dirname(os.path.abspath(target))
    if parent:
        os.makedirs(parent, exist_ok=True)
    if force and os.path.exists(target):
        os.remove(target)

    conn = get_db_connection(target)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reg_no TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        role TEXT NOT NULL,
        department TEXT,
        hostel TEXT,
        room_number TEXT,
        faculty_building TEXT,
        office_number TEXT,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS departments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        head_name TEXT,
        contact_ext TEXT,
        avg_sla_hours INTEGER DEFAULT 24
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS workers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT NOT NULL,
        department TEXT NOT NULL,
        phone TEXT,
        status TEXT DEFAULT 'Available',
        active_tickets_count INTEGER DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_code TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        location_type TEXT NOT NULL,
        location_details TEXT NOT NULL,
        submission_mode TEXT DEFAULT 'standard',
        location_scope TEXT DEFAULT 'hostel',
        target_hostel TEXT,
        target_room_number TEXT,
        target_faculty_building TEXT,
        target_office_number TEXT,
        is_custom_location INTEGER DEFAULT 0,
        people_affected TEXT DEFAULT '1',
        photo_url TEXT,
        reported_by_id INTEGER NOT NULL,
        reporter_name TEXT NOT NULL,
        reporter_role TEXT NOT NULL,
        department TEXT NOT NULL,
        assigned_worker_id INTEGER,
        assigned_worker_name TEXT,
        priority TEXT NOT NULL,
        priority_score INTEGER NOT NULL,
        ai_confidence REAL NOT NULL,
        flagged_for_review INTEGER DEFAULT 0,
        review_notes TEXT,
        status TEXT DEFAULT 'Submitted',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        assigned_at TEXT,
        resolved_at TEXT,
        closed_at TEXT,
        resolution_notes TEXT,
        reopen_reason TEXT,
        FOREIGN KEY (reported_by_id) REFERENCES users(id),
        FOREIGN KEY (assigned_worker_id) REFERENCES workers(id) ON DELETE SET NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS ticket_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER NOT NULL,
        actor_name TEXT NOT NULL,
        action TEXT NOT NULL,
        old_status TEXT,
        new_status TEXT,
        remarks TEXT,
        timestamp TEXT NOT NULL,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER UNIQUE NOT NULL,
        user_id INTEGER NOT NULL,
        rating INTEGER NOT NULL,
        comments TEXT,
        timeliness_rating INTEGER DEFAULT 5,
        created_at TEXT NOT NULL,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS chat_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT NOT NULL,
        response_type TEXT NOT NULL,
        resolved_without_ticket INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    );
    """)

    conn.commit()
    _migrate_schema(conn)

    cur.execute("SELECT COUNT(*) as cnt FROM users")
    if cur.fetchone()["cnt"] == 0:
        seed_data(conn)
    else:
        _migrate_static_salt_demo_accounts(conn)
        _migrate_schema(conn)

    conn.close()


def seed_data(conn: sqlite3.Connection):
    cur = conn.cursor()
    now_iso = datetime.datetime.now().isoformat()

    depts = [
        ("IT", "IT & Network Services", "Engr. Salman IT Incharge", "Ext. 2201", 12),
        ("Electrical", "Electrical Maintenance Wing", "Engr. Zahid Electrical Head", "Ext. 2202", 8),
        ("Plumbing", "Plumbing & Sanitation Division", "Sub-Engr. Munir Plumbing", "Ext. 2203", 6),
        ("Hostel", "Hostel Administration & Estate", "Chief Warden Office", "Ext. 2204", 24),
    ]
    cur.executemany(
        """
        INSERT INTO departments (code, name, head_name, contact_ext, avg_sla_hours)
        VALUES (?, ?, ?, ?, ?)
        """,
        depts,
    )

    def _user_row(reg_no: str, name: str, email: str, role: str, dept: Optional[str]):
        pw_hash, salt = make_salted_hash(DEFAULT_DEMO_PASSWORD)
        hostel, room, fac_bldg, office = SEEDED_USER_LOCATIONS.get(reg_no, (None, None, None, None))
        return (reg_no, name, email, role, dept, hostel, room, fac_bldg, office, pw_hash, salt, now_iso)

    users = [
        _user_row("2024471", "Muhammad Sudais Khan (Team Lead)", "2024471@giki.edu.pk", "Student", None),
        _user_row("2024329", "Muhammad Abdullah Saleem", "2024329@giki.edu.pk", "Student", None),
        _user_row("2024163", "Ezaan Ul Hassan", "2024163@giki.edu.pk", "Student", None),
        _user_row("FAC-301", "Dr. Khalid Amin (FCS Faculty)", "khalid.amin@giki.edu.pk", "Faculty", "CS"),
        _user_row("STAFF-105", "Rashid Mehmood (Library Staff)", "rashid.m@giki.edu.pk", "Staff", "Library"),
        _user_row("ADMIN-01", "Campus Estate Administrator", "estate.admin@giki.edu.pk", "Admin", "Estate Office"),
        _user_row("WORKER-E1", "Tariq Mehmood (Electrician)", "tariq.elec@giki.edu.pk", "Worker", "Electrical"),
        _user_row("WORKER-P1", "Aslam Khan (Master Plumber)", "aslam.plumb@giki.edu.pk", "Worker", "Plumbing"),
        _user_row("WORKER-IT1", "Farhan Ali (Network Tech)", "farhan.it@giki.edu.pk", "Worker", "IT"),
        _user_row("WORKER-H1", "Qasim Shah (Hostel Caretaker)", "qasim.hostel@giki.edu.pk", "Worker", "Hostel"),
    ]
    cur.executemany(
        """
        INSERT INTO users (
            reg_no, name, email, role, department,
            hostel, room_number, faculty_building, office_number,
            password_hash, salt, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        users,
    )

    workers = [
        (7, "Tariq Mehmood (Electrician)", "Electrical", "+92 300 5511221", "Available", 1),
        (8, "Aslam Khan (Master Plumber)", "Plumbing", "+92 301 6622332", "Available", 1),
        (9, "Farhan Ali (Network Tech)", "IT", "+92 302 7733443", "Available", 1),
        (10, "Qasim Shah (Hostel Caretaker)", "Hostel", "+92 303 8844554", "Available", 0),
    ]
    cur.executemany(
        """
        INSERT INTO workers (user_id, name, department, phone, status, active_tickets_count)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        workers,
    )

    tickets = [
        (
            "GIK-2026-0001",
            "Electric wall socket sparking in Hostel 8 Room 112",
            "The 3-pin wall socket started sparking and crackling when plugging in my laptop adapter. Smells like burnt plastic. Currently unsafe to use.",
            "Socket Sparking", "Hostel Student Room", "Hostel 8, Ground Floor, Room 112", "2-5", None,
            1, "Muhammad Sudais Khan (Team Lead)", "Student", "Electrical",
            1, "Tariq Mehmood (Electrician)", "Critical", 95, 0.94, 0, None,
            "In Progress", now_iso, now_iso, now_iso, None, None, None, None,
        ),
        (
            "GIK-2026-0002",
            "Washroom ceiling water leak in Hostel 1 Corridor",
            "Severe water pipe seepage from upper floor washroom. Clean water dripping steadily onto corridor floor, causing slipping hazard.",
            "Water Leak", "Hostel Common Washroom", "Hostel 1, Wing B 1st Floor Washroom", "26-100", None,
            2, "Muhammad Abdullah Saleem", "Student", "Plumbing",
            2, "Aslam Khan (Master Plumber)", "Critical", 88, 0.96, 0, None,
            "Assigned", now_iso, now_iso, now_iso, None, None, None, None,
        ),
        (
            "GIK-2026-0003",
            "Wi-Fi AP offline in CS Lab 2",
            "Cisco wireless access point in CS Lab 2 has blinking red amber light. Students in morning SE lab session unable to connect to campus Wi-Fi.",
            "Wi-Fi Connectivity", "Computer Lab / Academic Lab", "Faculty of CS, Lab 2", "26-100", None,
            4, "Dr. Khalid Amin (FCS Faculty)", "Faculty", "IT",
            3, "Farhan Ali (Network Tech)", "High", 76, 0.95, 0, None,
            "In Progress", now_iso, now_iso, now_iso, None, None, None, None,
        ),
        (
            "GIK-2026-0004",
            "Broken wooden bed plank in Hostel 4 Room 209",
            "One supporting slat of the wooden bed frame has cracked under weight. Mattress is sagging in the center.",
            "Furniture Repair", "Hostel Student Room", "Hostel 4, Room 209", "1", None,
            3, "Ezaan Ul Hassan", "Student", "Hostel",
            None, None, "Medium", 48, 0.92, 0, None,
            "Submitted", now_iso, now_iso, None, None, None, None, None,
        ),
        (
            "GIK-2026-0005",
            "Fluorescent tube light flickering in Library Study Hall",
            "Tube light in discussion room 3 is flickering rapidly, causing severe eye strain during study hours.",
            "Lighting", "Library / Reading Hall", "Central Library 2nd Floor", "6-25", None,
            5, "Rashid Mehmood (Library Staff)", "Staff", "Electrical",
            1, "Tariq Mehmood (Electrician)", "Medium", 52, 0.91, 0, None,
            "Resolved", now_iso, now_iso, now_iso, now_iso, None,
            "Replaced 36W tube light and electronic choke starter. Tested working with steady illumination.", None,
        ),
        (
            "GIK-2026-0006",
            "Cold water only from Hostel 7 geyser",
            "Morning hot water was completely cold. Pilot burner had extinguished.",
            "Hot Water Geyser", "Hostel Common Washroom", "Hostel 7, Floor 2 Boiler Unit", "26-100", None,
            1, "Muhammad Sudais Khan (Team Lead)", "Student", "Plumbing",
            2, "Aslam Khan (Master Plumber)", "High", 72, 0.94, 0, None,
            "Closed", now_iso, now_iso, now_iso, now_iso, now_iso,
            "Cleaned burner gas nozzle of soot buildup and relit pilot flame. Water heating verified at 65C.", None,
        ),
        (
            "GIK-2026-0007",
            "AC thermostat unresponsive in Administration Block Estate-01",
            "Split AC unit in the Estate Admin office does not respond to thermostat controls and blows warm air.",
            "HVAC / Cooling", "Faculty / Admin Office", "Administration Block, Office Estate-01", "2-5", None,
            6, "Campus Estate Administrator", "Admin", "Electrical",
            1, "Tariq Mehmood (Electrician)", "Medium", 54, 0.91, 0, None,
            "Assigned", now_iso, now_iso, now_iso, None, None, None, None,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO tickets (
            ticket_code, title, description, category, location_type, location_details,
            people_affected, photo_url, reported_by_id, reporter_name, reporter_role,
            department, assigned_worker_id, assigned_worker_name, priority, priority_score,
            ai_confidence, flagged_for_review, review_notes, status, created_at,
            updated_at, assigned_at, resolved_at, closed_at, resolution_notes, reopen_reason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tickets,
    )

    for code, (mode, scope, hostel, room, fac_bldg, office, is_custom) in SEEDED_TICKET_LOCATIONS.items():
        cur.execute(
            """
            UPDATE tickets
            SET submission_mode = ?,
                location_scope = ?,
                target_hostel = ?,
                target_room_number = ?,
                target_faculty_building = ?,
                target_office_number = ?,
                is_custom_location = ?
            WHERE ticket_code = ?
            """,
            (mode, scope, hostel, room, fac_bldg, office, is_custom, code),
        )

    history_events = [
        (1, "Muhammad Sudais Khan", "Created", None, "Submitted", "Complaint logged via web portal with photo evidence.", now_iso),
        (1, "GIKFix AI Engine", "Auto-Routed", "Submitted", "Submitted", "AI classified as Electrical (94% conf) and Priority Critical (Score 95).", now_iso),
        (1, "Campus Estate Admin", "Assigned", "Submitted", "Assigned", "Dispatched to Senior Electrician Tariq Mehmood.", now_iso),
        (1, "Tariq Mehmood", "Status Changed", "Assigned", "In Progress", "Arrived at Hostel 8 with replacement 15A socket unit.", now_iso),
        (2, "Muhammad Abdullah Saleem", "Created", None, "Submitted", "Water leak complaint submitted.", now_iso),
        (2, "GIKFix AI Engine", "Auto-Routed", "Submitted", "Submitted", "AI classified as Plumbing (96% conf), Critical Priority.", now_iso),
        (2, "Campus Estate Admin", "Assigned", "Submitted", "Assigned", "Assigned to Master Plumber Aslam Khan.", now_iso),
        (5, "Rashid Mehmood", "Created", None, "Submitted", "Flickering tube light in library reported.", now_iso),
        (5, "Tariq Mehmood", "Status Changed", "In Progress", "Resolved", "Replaced starter and 36W tube.", now_iso),
        (6, "Muhammad Sudais Khan", "Created", None, "Submitted", "Cold geyser water reported.", now_iso),
        (6, "Aslam Khan", "Status Changed", "In Progress", "Resolved", "Cleaned nozzle and relit pilot.", now_iso),
        (6, "Muhammad Sudais Khan", "Feedback Submitted", "Resolved", "Closed", "Issue verified fixed, hot water restored. Thank you!", now_iso),
    ]
    cur.executemany(
        """
        INSERT INTO ticket_history (ticket_id, actor_name, action, old_status, new_status, remarks, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        history_events,
    )

    cur.execute(
        """
        INSERT INTO feedback (ticket_id, user_id, rating, comments, timeliness_rating, created_at)
        VALUES (6, 1, 5, 'Quick response! Hot water was running within 45 minutes.', 5, ?)
        """,
        (now_iso,),
    )

    chat_samples = [
        (1, "How do I connect to eduroam on Android?", "TROUBLESHOOTING_GUIDE", 1, now_iso),
        (2, "My room light tripped after turning on kettle", "TROUBLESHOOTING_GUIDE", 1, now_iso),
        (3, "What time does hot water start in morning?", "TROUBLESHOOTING_GUIDE", 1, now_iso),
        (1, "Water pipe burst in corridor", "ESCALATION_PROPOSAL", 0, now_iso),
    ]
    cur.executemany(
        """
        INSERT INTO chat_logs (user_id, message, response_type, resolved_without_ticket, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        chat_samples,
    )

    conn.commit()


if __name__ == "__main__":
    init_db(force=True)
    print("Database schema created and seed data loaded successfully!")
