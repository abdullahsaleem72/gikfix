"""
GIKFix Autonomous One-Prompt Formal Complaint Writer
Given ANY short, informal, or rough user prompt (English or Roman Urdu),
automatically understands the maintenance problem, extracts any mentioned
campus location override, classifies department & urgency, and composes a
polished, formal GIKI complaint title + structured formal description.

Uses Gemini 3.8 Flash JSON mode when `GEMINI_API_KEY` is configured, and a
high-precision domain-aware formal composer offline so the user ONLY needs to
enter a prompt — GIKFix writes and structures everything else automatically.
"""

import re
from typing import Any, Dict, List, Optional

from backend.db import GIKI_FACULTY_BUILDINGS, GIKI_HOSTELS
from .gemini_agent import call_gemini_json
from .llm_config import get_api_key
from .nlp_router import route_complaint
from .prioritization import prioritize_complaint

# Domain knowledge templates for deterministic formal complaint writing
FAULT_PATTERNS: List[Dict[str, Any]] = [
    {
        "keys": ("spark", "burn", "burning", "burnt", "smoke", "short circuit", "shock", "jal", "aag", "dhua", "socket", "outlet", "switchboard"),
        "category": "Safety Hazard",
        "department": "Electrical",
        "formal_subject": "Urgent Electrical Hazard: Burning / Sparking Power Socket",
        "risk": "Immediate fire and electrocution risk if left energized.",
        "action": "Dispatch an on-duty electrician immediately to isolate the room MCB breaker, inspect internal wiring, and replace the damaged socket assembly.",
        "default_people": "2-5",
    },
    {
        "keys": ("exposed wire", "bare wire", "loose wire", "naked wire", "tar khuli", "wiring"),
        "category": "Safety Hazard",
        "department": "Electrical",
        "formal_subject": "Electrical Safety Hazard: Exposed Live Wiring",
        "risk": "High risk of accidental electrical shock or short circuit for occupants.",
        "action": "Send an electrician to safely insulate, re-terminate, and enclose the exposed wiring inside a proper junction box.",
        "default_people": "2-5",
    },
    {
        "keys": ("water leak", "leakage", "leaking", "pipe burst", "dripping", "flood", "pani", "seepage", "tapak", "tap", "flush", "drain", "sink", "toilet"),
        "category": "Plumbing",
        "department": "Plumbing",
        "formal_subject": "Plumbing Maintenance Request: Active Water Leakage",
        "risk": "Ongoing water wastage, slippery floor hazard, and potential structural dampness.",
        "action": "Dispatch a plumber to shut off the local supply valve, inspect pipe joints/washers, and stop the leakage permanently.",
        "default_people": "6-25",
    },
    {
        "keys": ("geyser", "hot water", "cold water", "boiler", "pilot", "gas heater", "garam pani"),
        "category": "Hot Water / Geyser",
        "department": "Plumbing",
        "formal_subject": "Hot Water Supply Disruption: Hostel Geyser Malfunction",
        "risk": "Disruption of scheduled hot water availability for hostel residents.",
        "action": "Inspect the geyser pilot burner, gas valve, and thermostat assembly to restore safe hot water heating.",
        "default_people": "26-100",
    },
    {
        "keys": ("wifi", "wi-fi", "eduroam", "internet", "network", "router", "access point", "lan", "ethernet", "net", "signal"),
        "category": "IT & Network",
        "department": "IT",
        "formal_subject": "Network Connectivity Issue: Campus Wi-Fi / LAN Outage",
        "risk": "Impacts academic work, online portal access, and lab sessions.",
        "action": "Assign an IT network technician to inspect the local access point / switch port and restore stable campus connectivity.",
        "default_people": "6-25",
    },
    {
        "keys": ("ac", "air conditioner", "cooling", "thermostat", "heater", "hvac", "ventilation"),
        "category": "HVAC / Cooling",
        "department": "Electrical",
        "formal_subject": "HVAC Maintenance Request: Air Conditioning / Climate Control Fault",
        "risk": "Uncomfortable indoor working/study conditions due to non-functional climate control.",
        "action": "Inspect the AC compressor, thermostat controls, and power supply to restore normal cooling/heating.",
        "default_people": "2-5",
    },
    {
        "keys": ("light", "bulb", "tube", "tubelight", "flicker", "flickering", "lamp", "dark", "roshni", "fan", "pankha", "regulator"),
        "category": "Lighting",
        "department": "Electrical",
        "formal_subject": "Electrical Fixture Repair: Faulty Lighting / Ceiling Fan",
        "risk": "Reduced visibility and eye strain during study/office hours.",
        "action": "Replace the faulty LED/fluorescent tube, starter choke, or fan regulator and verify safe operation.",
        "default_people": "1",
    },
    {
        "keys": ("bed", "chair", "table", "desk", "cupboard", "wardrobe", "door", "lock", "key", "window", "curtain", "furniture", "mattress", "charpai"),
        "category": "Hostel & Furniture",
        "department": "Hostel",
        "formal_subject": "Hostel Facility Repair: Damaged Room Furniture / Fixture",
        "risk": "Inconvenience and potential minor injury from unstable or broken room fittings.",
        "action": "Coordinate with the hostel caretaker and carpenter/maintenance team to repair or replace the damaged fixture.",
        "default_people": "1",
    },
    {
        "keys": ("crack", "paint", "damp", "mold", "mould", "ceiling", "plaster", "wall"),
        "category": "Hostel & Furniture",
        "department": "Hostel",
        "formal_subject": "Civil & Building Maintenance: Wall Dampness / Structural Seepage",
        "risk": "Progressive plaster deterioration, mold growth, and indoor hygiene concern.",
        "action": "Inspect the source of moisture ingress, treat affected plaster, and restore the wall surface.",
        "default_people": "2-5",
    },
]

# Short aliases for GIKI faculty buildings mentioned casually in prompts
FACULTY_ALIASES = {
    "new academic block": "New Academic Block",
    "new academic": "New Academic Block",
    "nab": "New Academic Block",
    "fcse": "Faculty of Computer Science and Engineering (FCSE)",
    "fcs": "Faculty of Computer Science and Engineering (FCSE)",
    "computer science": "Faculty of Computer Science and Engineering (FCSE)",
    "cs lab": "Faculty of Computer Science and Engineering (FCSE)",
    "fmce": "Faculty of Chemical and Materials Engineering (FMCE)",
    "chemical": "Faculty of Chemical and Materials Engineering (FMCE)",
    "materials": "Faculty of Chemical and Materials Engineering (FMCE)",
    "fme": "Faculty of Mechanical Engineering (FME)",
    "mechanical": "Faculty of Mechanical Engineering (FME)",
    "fee": "Faculty of Electrical Engineering (FEE)",
    "fes": "Faculty of Engineering Sciences (FES)",
    "mgs": "Faculty of Management Sciences (MGS)",
    "admin block": "Administration Block",
    "administration": "Administration Block",
    "acb": "Academic Block (ACB)",
    "academic block": "Academic Block (ACB)",
    "brabers": "Brabers Building",
    "library": "Central Library",
    "auditorium": "Agha Hasan Abedi Auditorium",
    "estate": "Campus Estate & Maintenance Office",
}


def extract_location_from_prompt(
    prompt: str,
    user_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Extracts an explicit hostel/room or faculty/office from the user prompt if mentioned;
    otherwise automatically falls back to the authenticated user's saved DB default location.
    """
    text = prompt or ""
    low = text.lower()

    # 1. Check explicit hostel mention (e.g. "Hostel 8 Room 112", "H-5 204", "Girls Hostel room 12")
    hostel_match = re.search(r"\b(?:hostel|h)\s*[-#]?\s*(\d{1,2})\b", low)
    girls_match = re.search(r"\bgirls\s+hostel(?:\s*\(?(new|old)\)?)?\b", low)
    grad_match = re.search(r"\bgraduate\s+hostel\b", low)
    room_match = re.search(r"\b(?:room|rm)\s*[-#:]?\s*([a-z0-9-]+)\b", low)

    if hostel_match or girls_match or grad_match:
        if hostel_match:
            num = int(hostel_match.group(1))
            hostel_name = f"Hostel {num}" if 1 <= num <= 12 else f"Hostel {num}"
        elif girls_match:
            suffix = (girls_match.group(1) or "new").capitalize()
            hostel_name = f"Girls Hostel ({suffix})"
        else:
            hostel_name = "Graduate Hostel"

        room_num = room_match.group(1).upper() if room_match else (
            (user_profile.get("room_number") if user_profile and user_profile.get("hostel") == hostel_name else None)
            or "Common Area"
        )
        return {
            "source": "prompt_extracted",
            "location_scope": "hostel",
            "location_type": "Hostel Common Washroom" if "washroom" in low or "corridor" in low else "Hostel Student Room",
            "target_hostel": hostel_name,
            "target_room_number": room_num,
            "target_faculty_building": None,
            "target_office_number": None,
            "location_details": f"{hostel_name}, Room {room_num}" if room_num != "Common Area" else f"{hostel_name}, Common Area",
        }

    # 2. Check explicit faculty / campus building mention
    for alias, full_name in FACULTY_ALIASES.items():
        if alias in low:
            office_match = re.search(r"\b(?:lab|office|room|lh|hall|floor)\s*[-#:]?\s*([a-z0-9-]+)\b", low)
            office_val = (
                f"{office_match.group(0).strip().title()}"
                if office_match
                else (
                    user_profile.get("office_number")
                    if user_profile and user_profile.get("faculty_building") == full_name
                    else "Main Wing"
                )
            )
            loc_type = (
                "Computer Lab / Academic Lab" if "lab" in low
                else "Lecture Hall / Classroom" if ("lh" in low or "lecture" in low or "class" in low)
                else "Library / Reading Hall" if "library" in low
                else "Faculty / Admin Office"
            )
            return {
                "source": "prompt_extracted",
                "location_scope": "faculty",
                "location_type": loc_type,
                "target_hostel": None,
                "target_room_number": None,
                "target_faculty_building": full_name,
                "target_office_number": office_val,
                "location_details": f"{full_name}, {office_val}",
            }

    # 3. Default to the logged-in user's saved DB profile location
    if user_profile:
        if user_profile.get("role") == "Student" and user_profile.get("hostel"):
            h = user_profile["hostel"]
            r = user_profile.get("room_number") or "Student Room"
            return {
                "source": "profile_default",
                "location_scope": "hostel",
                "location_type": "Hostel Common Washroom" if "washroom" in low else "Hostel Student Room",
                "target_hostel": h,
                "target_room_number": r,
                "target_faculty_building": None,
                "target_office_number": None,
                "location_details": f"{h}, Room {r}",
            }
        if user_profile.get("faculty_building"):
            b = user_profile["faculty_building"]
            o = user_profile.get("office_number") or "Main Office"
            return {
                "source": "profile_default",
                "location_scope": "faculty",
                "location_type": "Faculty / Admin Office",
                "target_hostel": None,
                "target_room_number": None,
                "target_faculty_building": b,
                "target_office_number": o,
                "location_details": f"{b}, Office {o}",
            }

    return {
        "source": "fallback",
        "location_scope": "hostel",
        "location_type": "Hostel Student Room",
        "target_hostel": GIKI_HOSTELS[7],
        "target_room_number": "General",
        "target_faculty_building": None,
        "target_office_number": None,
        "location_details": "Hostel 8, General",
    }


def _match_fault_pattern(prompt: str, fallback_dept: str) -> Dict[str, Any]:
    low = (prompt or "").lower()
    for pat in FAULT_PATTERNS:
        if any(k in low for k in pat["keys"]):
            return pat
    dept_map = {
        "Electrical": ("Electrical", "Electrical Maintenance Request: Faulty Fixture / Power Issue"),
        "Plumbing": ("Plumbing", "Plumbing Maintenance Request: Water / Sanitation Fault"),
        "IT": ("IT & Network", "IT Support Request: Campus Network / Hardware Fault"),
        "Hostel": ("Hostel & Furniture", "Hostel Maintenance Request: Residential Facility Issue"),
    }
    cat, subj = dept_map.get(fallback_dept, ("General Maintenance", "Campus Maintenance Request"))
    return {
        "category": cat,
        "department": fallback_dept,
        "formal_subject": subj,
        "risk": "Affects daily campus residential or academic operations.",
        "action": f"Dispatch an on-duty {fallback_dept} technician to inspect, diagnose, and resolve the reported issue.",
        "default_people": "1",
    }


def compose_formal_complaint(
    raw_prompt: str,
    user_profile: Optional[Dict[str, Any]] = None,
    explicit_location: Optional[str] = None,
    explicit_location_type: Optional[str] = None,
    explicit_people: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Autonomous one-prompt formal complaint synthesizer.
    Takes a single casual prompt and produces a complete, ready-to-submit
    formal complaint (formal title, structured formal description, category,
    department, priority, SLA, affected people, and resolved target location).
    """
    clean_prompt = str(raw_prompt or "").strip()
    loc_data = extract_location_from_prompt(clean_prompt, user_profile)
    if explicit_location and loc_data["source"] != "prompt_extracted":
        loc_data["location_details"] = explicit_location
    if explicit_location_type:
        loc_data["location_type"] = explicit_location_type

    routing = route_complaint(clean_prompt, api_key=api_key)
    pattern = _match_fault_pattern(clean_prompt, routing["department"])

    # Let high-signal domain fault patterns refine low-confidence department predictions
    dept = routing["department"]
    if routing.get("confidence", 0) < 0.70 and pattern.get("department"):
        dept = pattern["department"]

    people = explicit_people or pattern.get("default_people", "1")
    if any(w in clean_prompt.lower() for w in ("whole hostel", "entire hostel", "all students", "whole floor", "everyone")):
        people = "26-100"
    elif any(w in clean_prompt.lower() for w in ("lab", "corridor", "washroom", "hall", "wing")):
        people = "6-25"

    prio = dict(prioritize_complaint(clean_prompt, loc_data["location_type"], people, api_key=api_key))
    if pattern.get("category") == "Safety Hazard" and prio.get("priority") != "Critical":
        prio["priority"] = "Critical"
        prio["priority_score"] = max(int(prio.get("priority_score", 85)), 92)
        prio["sla_hours"] = 1

    reporter_label = (
        f"{user_profile['name']} ({user_profile['role']}, ID: {user_profile['reg_no']})"
        if user_profile and user_profile.get("name")
        else "GIKI Campus Resident"
    )
    location_label = loc_data["location_details"]

    # Attempt Gemini 3.8 Flash formal rewriting when API key is available
    used_llm = False
    formal_title = ""
    formal_description = ""
    chosen_category = pattern["category"]

    key = api_key or get_api_key()
    if key:
        schema = {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "description": {"type": "string"},
                "category": {"type": "string"},
            },
            "required": ["title", "description", "category"],
        }
        llm_prompt = (
            "Rewrite the following rough GIKI campus maintenance user prompt into a concise, "
            "formal official maintenance complaint.\n\n"
            f"Raw User Prompt: \"{clean_prompt}\"\n"
            f"Resolved Target Location: {location_label}\n"
            f"Reporter: {reporter_label}\n"
            f"Department: {dept}\n"
            f"Priority: {prio['priority']} (SLA: {prio['sla_hours']} hours)\n\n"
            "Return JSON with:\n"
            "- title: Formal administrative complaint subject line (max 90 chars, include location)\n"
            "- description: Well-written 3-4 sentence formal complaint body explaining the observed fault, "
            "safety/operational impact, exact location, and requested maintenance action. Do NOT repeat raw slang.\n"
            f"- category: One of [Electrical, Plumbing, IT & Network, Hostel & Furniture, Hot Water / Geyser, HVAC / Cooling, Safety Hazard, Lighting, General Maintenance]"
        )
        llm_out = call_gemini_json(
            prompt=llm_prompt,
            system_instruction="You are an official GIKI Campus Estate Maintenance intake assistant who turns brief user prompts into formal maintenance work-order complaints.",
            api_key=key,
            response_schema=schema,
        )
        if llm_out and llm_out.get("title") and llm_out.get("description"):
            formal_title = str(llm_out["title"]).strip()[:110]
            formal_description = str(llm_out["description"]).strip()
            chosen_category = str(llm_out.get("category") or chosen_category).strip()
            used_llm = True

    if not used_llm:
        formal_title = f"{pattern['formal_subject']} — {location_label}"[:110]
        formal_description = (
            f"Formal Maintenance Request submitted on behalf of {reporter_label}.\n\n"
            f"Issue Reported: A maintenance fault has been reported at {location_label} regarding: "
            f"\"{clean_prompt}\".\n"
            f"Risk & Impact Assessment: {pattern['risk']} Classified under {dept} ({chosen_category}) "
            f"with {prio['priority']} priority (Urgency Score: {prio['priority_score']}/100, "
            f"Target SLA: {prio['sla_hours']} hours, Estimated Impact: {people} occupant(s)).\n"
            f"Requested Action: {pattern['action']}"
        )

    return {
        "draft": {
            "title": formal_title,
            "description": formal_description,
            "category": chosen_category,
            "department": dept,
            "priority": prio["priority"],
            "priority_score": prio["priority_score"],
            "sla_hours": prio["sla_hours"],
            "people_affected": people,
            "location_scope": loc_data["location_scope"],
            "location_type": loc_data["location_type"],
            "location_details": loc_data["location_details"],
            "target_hostel": loc_data["target_hostel"],
            "target_room_number": loc_data["target_room_number"],
            "target_faculty_building": loc_data["target_faculty_building"],
            "target_office_number": loc_data["target_office_number"],
            "location_source": loc_data["source"],
        },
        "routing": routing,
        "prioritization": prio,
        "powered_by": "Gemini 3.8 Flash Formal Writer" if used_llm else "GIKFix Autonomous Formal Complaint Engine",
    }
