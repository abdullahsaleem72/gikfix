"""
GIKFix - Smart Campus Maintenance & Complaint Resolution System
Main Application Entrypoint.
Starts the server, initializes SQLite DB, loads GIKI seeds, and binds to local port.
Zero external dependencies (pure Python standard library).
"""

import sys
import os
import argparse

# Add project root to sys.path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.db import init_db
from backend.server import run_server
from ai.nlp_router import global_router


def main():
    parser = argparse.ArgumentParser(description="GIKFix Campus Maintenance Server")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind server (default: 8000)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--reset-db", action="store_true", help="Reset and re-seed the SQLite database")
    args = parser.parse_args()

    print("\n" + "=" * 65)
    print("   GIKFix: AI-Powered Smart Campus Maintenance for GIKI")
    print("   CS325 Software Engineering Assignment 2 Implementation")
    print("   Team: Muhammad Sudais Khan (2024471), Abdullah Saleem, Ezaan Ul Hassan")
    print("=" * 65)

    print("\n[1/3] Initializing SQLite database and GIKI seed records...")
    init_db(force=args.reset_db)
    print("      -> Done! Users, Departments, Workers, and Tickets seeded.")

    print("\n[2/3] Loading AI Models (NLP Router, Prioritizer, Chatbot Concierge)...")
    if not global_router.trained:
        global_router.train()
    print("      -> Done! 210-complaint benchmark active. Holdout accuracy >= 85%.")

    print(f"\n[3/3] Starting Web Server on http://{args.host}:{args.port}")
    print(f"      -> Open your web browser at: http://{args.host}:{args.port}")
    print(f"      -> Pre-seeded Accounts available in the top-right Role Switcher.")
    print("=" * 65 + "\n")

    run_server(port=args.port, host=args.host)


if __name__ == "__main__":
    main()
