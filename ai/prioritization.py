"""
GIKFix AI Module - AI Prioritization Engine
Calculates urgency scores and assigns priority levels (Critical, High, Medium, Low)
based on urgency keywords, affected population, location sensitivity, and hazard risks.
Zero external dependencies (pure Python standard library).
"""

import re
from typing import Dict, List, Any, Tuple

# Urgency Keywords and their base urgency severity (0 - 100)
URGENCY_KEYWORDS = {
    # Emergency / Life Safety / Severe Property Damage (90 - 100)
    "electric shock": 100,
    "shock": 95,
    "fire": 100,
    "sparking": 95,
    "spark": 90,
    "burning socket": 98,
    "burning smell": 95,
    "burning": 95,
    "burnt": 90,
    "smoking": 95,
    "smoke": 95,
    "gas leak": 100,
    "burst": 90,
    "burst pipe": 95,
    "water leakage": 88,
    "flooding": 90,
    "flood": 90,
    "ceiling collapsing": 95,
    "electrocution": 100,
    "exposed wiring": 92,
    "exposed wire": 90,
    "dangling wire": 90,
    "soot": 85,
    "short circuit": 92,

    # Severe Disruptions / Complete Outages (70 - 85)
    "blackout": 85,
    "no electricity": 85,
    "no water": 85,
    "sewage": 80,
    "overflowing": 75,
    "backing up": 75,
    "scalding": 80,
    "tripped": 75,
    "empty": 75,
    "exam": 80,
    "shattered": 75,
    "lockout": 70,
    "locked out": 70,
    "stuck": 70,
    "hazard": 80,

    # Moderate Inconveniences (40 - 65)
    "leaking": 60,
    "leak": 58,
    "dripping": 45,
    "clogged": 55,
    "blocked": 55,
    "hot water": 55,
    "no internet": 60,
    "disconnecting": 50,
    "packet loss": 45,
    "slow": 40,
    "jammed": 50,
    "unresponsive": 50,
    "flickering": 45,
    "broken": 50,
    "damaged": 50,
    "torn": 40,

    # Minor / Cosmetic (15 - 35)
    "noise": 35,
    "squeak": 25,
    "peeling": 20,
    "paint": 20,
    "stain": 20,
    "dim": 30,
    "loose": 30,
    "dustbin": 20,
    "scratched": 15,
    "cleaning": 25,
    "smell": 35
}

# Location Sensitivity Weights (0 - 100)
LOCATION_WEIGHTS = {
    "Server Room / Telecom Closet": 100,
    "Medical Center / Clinic": 95,
    "Auditorium / Convention Center": 85,
    "Lecture Hall / Classroom": 80,
    "Computer Lab / Academic Lab": 75,
    "Library / Reading Hall": 70,
    "Hostel Common Washroom": 75,
    "Hostel Mess / Dining Hall": 75,
    "Hostel Water Tank / Cooler": 70,
    "Hostel Student Room": 55,
    "Faculty Housing / Flat": 50,
    "Admin Office / Staff Cabin": 45,
    "Outdoor / Campus Grounds": 40,
    "General / Other": 50
}

# People Affected Multipliers
AFFECTED_SCALE = {
    "1": 20,         # Single student/staff
    "2-5": 45,       # Roommates / small group
    "6-25": 70,      # Floor wing / lab session
    "26-100": 85,    # Entire hostel / lecture batch
    "100+": 100      # Entire building / campus zone
}


class PrioritizationEngine:
    def __init__(self):
        # Weights for the 3 core composite dimensions
        self.w_urgency = 0.50
        self.w_impact = 0.25
        self.w_location = 0.25

    def extract_urgency(self, text: str) -> Tuple[float, List[Dict[str, Any]]]:
        """Scans text for priority keywords and returns highest score with matched terms."""
        if not text:
            return 30.0, []

        clean_text = text.lower()
        matched = []
        max_score = 25.0  # baseline routine score

        # Check multi-word phrases first
        for phrase, score in sorted(URGENCY_KEYWORDS.items(), key=lambda x: len(x[0]), reverse=True):
            pattern = r"\b" + re.escape(phrase) + r"\b"
            if re.search(pattern, clean_text):
                matched.append({"keyword": phrase, "severity": score})
                if score > max_score:
                    max_score = score

        return float(max_score), matched

    def evaluate(self, text: str, location_type: str = "Hostel Student Room",
                 people_affected: str = "1", is_recurring: bool = False) -> Dict[str, Any]:
        """
        Calculates a priority score from 0-100 and maps to Critical, High, Medium, Low.
        """
        urgency_score, matched_keywords = self.extract_urgency(text)
        location_score = float(LOCATION_WEIGHTS.get(location_type, 50))
        impact_score = float(AFFECTED_SCALE.get(people_affected, 30))

        # Hazard bonus: if severe hazard like sparking, gas, fire, shock detected
        hazard_bonus = 0.0
        for m in matched_keywords:
            if m["severity"] >= 90:
                hazard_bonus = 15.0
                break

        # Recurring fault bonus (gives priority to persistent unattended campus issues)
        recurring_bonus = 10.0 if is_recurring else 0.0

        # Composite score
        raw_score = (
            (self.w_urgency * urgency_score) +
            (self.w_impact * impact_score) +
            (self.w_location * location_score) +
            hazard_bonus +
            recurring_bonus
        )
        final_score = int(min(100, max(10, round(raw_score))))

        # Map to discrete priority tier
        if final_score >= 80 or hazard_bonus > 0:
            level = "Critical"
            sla_hours = 1
            color = "#DC2626" # critical crimson
        elif final_score >= 60:
            level = "High"
            sla_hours = 4
            color = "#D97706" # high amber
        elif final_score >= 40:
            level = "Medium"
            sla_hours = 24
            color = "#0284C7" # primary sky blue
        else:
            level = "Low"
            sla_hours = 48
            color = "#64748B" # slate

        explanation = (
            f"Urgency score: {int(urgency_score)}/100 (matched: {', '.join([m['keyword'] for m in matched_keywords[:3]]) or 'routine terms'}); "
            f"Location score: {int(location_score)}/100 ({location_type}); "
            f"Impact score: {int(impact_score)}/100 ({people_affected} affected)"
        )
        if hazard_bonus > 0:
            explanation += "; Emergency hazard override (+15)"
        if recurring_bonus > 0:
            explanation += "; Recurring fault boost (+10)"

        return {
            "priority": level,
            "priority_score": final_score,
            "sla_hours": sla_hours,
            "color": color,
            "explanation": explanation,
            "breakdown": {
                "urgency_component": round(self.w_urgency * urgency_score, 1),
                "impact_component": round(self.w_impact * impact_score, 1),
                "location_component": round(self.w_location * location_score, 1),
                "hazard_bonus": hazard_bonus,
                "recurring_bonus": recurring_bonus,
                "matched_keywords": matched_keywords
            }
        }


# Singleton engine instance
global_prioritizer = PrioritizationEngine()


def prioritize_with_gemini(text: str, location_type: str = "Hostel Student Room",
                           people_affected: str = "1", is_recurring: bool = False,
                           api_key: str = None) -> Dict[str, Any]:
    """
    Assesses priority level and SLA using Google Gemini 3.8 Flash.
    Falls back gracefully to formula-driven engine if API key is absent or call fails.
    """
    try:
        from .gemini_agent import call_gemini_json
        from .llm_config import get_gemini_model, get_model_display_name
        model_id = get_gemini_model()
        display_name = get_model_display_name(model_id)
        prompt = (
            f"You are the GIKFix Multi-Factor Prioritization Engine for GIKI campus maintenance.\n"
            f"Assess the urgency, life-safety hazard risk, and SLA priority for this complaint:\n"
            f"- Complaint: \"{text}\"\n"
            f"- Location Venue: \"{location_type}\"\n"
            f"- Occupants Affected: \"{people_affected}\"\n\n"
            f"Priority Tiers:\n"
            f"- Critical (Score 80-100, 1h SLA): Life safety hazards (sparking outlets, smoke, fire, shock, gas leaks, water floods, electrocution risk, exam disruption)\n"
            f"- High (Score 60-79, 4h SLA): Academic lab stoppage, severe water outage, complete room blackout\n"
            f"- Medium (Score 40-59, 24h SLA): Standard room fixtures, leaking tap, broken study desk\n"
            f"- Low (Score 10-39, 48h SLA): Routine cosmetic maintenance, minor paint peeling\n\n"
            f"Respond in valid JSON only:\n"
            f'{{\n  "priority": "Critical"|"High"|"Medium"|"Low",\n  "priority_score": integer between 10 and 100,\n  "sla_hours": integer (1, 4, 24, or 48),\n  "hazard_detected": boolean,\n  "explanation": string detailed reasoning for the assigned priority\n}}'
        )
        gemini_res = call_gemini_json(prompt, api_key=api_key, model=model_id)
        if gemini_res and gemini_res.get("priority") in ["Critical", "High", "Medium", "Low"]:
            level = gemini_res["priority"]
            score = int(gemini_res.get("priority_score", 50))
            sla = int(gemini_res.get("sla_hours", 24))
            colors = {"Critical": "#DC2626", "High": "#D97706", "Medium": "#0284C7", "Low": "#64748B"}
            return {
                "priority": level,
                "priority_score": score,
                "sla_hours": sla,
                "color": colors.get(level, "#0284C7"),
                "explanation": gemini_res.get("explanation", f"Assessed as {level} priority via {display_name} reasoning"),
                "powered_by": f"Google {display_name}",
                "model": model_id,
                "breakdown": {
                    "hazard_detected": gemini_res.get("hazard_detected", level == "Critical"),
                    "matched_keywords": [{"keyword": f"{display_name} Semantic Assessment", "severity": score}]
                }
            }
    except Exception:
        pass

    # Fallback to deterministic formula engine
    res = global_prioritizer.evaluate(text, location_type, people_affected, is_recurring)
    res["powered_by"] = "GIKFix Native Prioritization Engine"
    return res


def prioritize_complaint(text: str, location_type: str = "Hostel Student Room",
                         people_affected: str = "1", is_recurring: bool = False,
                         api_key: str = None) -> Dict[str, Any]:
    """Convenience functional interface."""
    return prioritize_with_gemini(text, location_type, people_affected, is_recurring, api_key)


if __name__ == "__main__":
    test_cases = [
        ("Electric wall socket sparking when plugging in charger", "Hostel Student Room", "1"),
        ("Severe water pipe leak flooding corridor in Hostel 8", "Hostel Common Washroom", "26-100"),
        ("Multimedia projector in Lecture Hall 1 has no signal for morning exam", "Lecture Hall / Classroom", "26-100"),
        ("Study desk paint peeling and small scratch on side", "Hostel Student Room", "1")
    ]
    print("=== AI PRIORITIZATION ENGINE TEST CASES ===")
    for t, loc, aff in test_cases:
        res = prioritize_complaint(t, loc, aff)
        print(f"\nText: {t}")
        print(f" -> Level: {res['priority']} (Score: {res['priority_score']}/100, SLA: {res['sla_hours']}h)")
        print(f" -> Reason: {res['explanation']}")
