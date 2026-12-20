"""
GIKFix Declarative Skills Loader & Executor
Discovers reusable `skills/<skill-name>/SKILL.md` specifications with simple
YAML frontmatter, matches relevant skills to user queries or YOLO detections,
and returns structured procedural guidance for Gemini 3.8 Flash sub-agents.
Zero external dependencies.
"""

import os
import re
from typing import Any, Dict, List, Optional

from .llm_config import PROJECT_ROOT

SKILLS_DIR = os.path.join(PROJECT_ROOT, "skills")


def _parse_frontmatter(raw_text: str) -> Dict[str, Any]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", raw_text, re.DOTALL)
    if not match:
        return {"meta": {}, "body": raw_text.strip()}

    fm_block, body = match.group(1), match.group(2).strip()
    meta: Dict[str, Any] = {}
    for line in fm_block.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            items = [item.strip().strip('"').strip("'") for item in val[1:-1].split(",") if item.strip()]
            meta[key] = items
        else:
            meta[key] = val.strip('"').strip("'")
    return {"meta": meta, "body": body}


class SkillsRegistry:
    def __init__(self, skills_dir: str = SKILLS_DIR):
        self.skills_dir = skills_dir
        self._skills: Dict[str, Dict[str, Any]] = {}
        self.reload()

    def reload(self) -> int:
        self._skills = {}
        if not os.path.isdir(self.skills_dir):
            return 0
        for entry in sorted(os.listdir(self.skills_dir)):
            path = os.path.join(self.skills_dir, entry, "SKILL.md")
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    parsed = _parse_frontmatter(f.read())
                meta = parsed["meta"]
                name = str(meta.get("name", entry))
                self._skills[name] = {
                    "name": name,
                    "title": str(meta.get("title", name.replace("-", " ").title())),
                    "department": str(meta.get("department", "General")),
                    "description": str(meta.get("description", "")),
                    "triggers": [str(t).lower() for t in meta.get("triggers", [])],
                    "default_priority": str(meta.get("default_priority", "Medium")),
                    "instructions": parsed["body"],
                    "path": path,
                }
            except OSError:
                continue
        return len(self._skills)

    def list_skills(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": s["name"],
                "title": s["title"],
                "department": s["department"],
                "description": s["description"],
                "triggers": s["triggers"],
                "default_priority": s["default_priority"],
            }
            for s in self._skills.values()
        ]

    def get_skill(self, name: str) -> Optional[Dict[str, Any]]:
        return self._skills.get(name)

    def match_skills(self, text: str, detected_labels: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Matches skills whose triggers appear in text or YOLO detected labels."""
        haystack = (text or "").lower()
        labels_lower = [lbl.lower() for lbl in (detected_labels or [])]
        matched = []
        for skill in self._skills.values():
            score = 0
            hit_triggers = []
            for trig in skill["triggers"]:
                if trig in haystack or any(trig in lbl for lbl in labels_lower):
                    score += 1
                    hit_triggers.append(trig)
            if detected_labels and skill["name"] == "vision-inspection":
                score += 2
                hit_triggers.append("image_attachment")
            if score > 0:
                matched.append((score, skill, hit_triggers))
        matched.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "name": s["name"],
                "title": s["title"],
                "department": s["department"],
                "default_priority": s["default_priority"],
                "matched_triggers": trigs,
                "instructions": s["instructions"],
            }
            for _, s, trigs in matched[:2]
        ]

    def execute_skill(self, name: str, user_input: str = "", context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Executes a named skill, returning structured guidance + tool-backed triage."""
        skill = self.get_skill(name)
        if not skill:
            return {"status": "error", "error": f"Unknown skill '{name}'", "available_skills": list(self._skills.keys())}

        from .nlp_router import global_router
        from .prioritization import global_prioritizer
        from .rag import global_rag

        query = user_input.strip() or f"{skill['title']} {skill['description']}"
        routing = global_router.predict(query)
        prio = global_prioritizer.evaluate(query)
        rag_hits = global_rag.retrieve(query, top_k=2)

        return {
            "status": "ok",
            "skill": {
                "name": skill["name"],
                "title": skill["title"],
                "department": skill["department"],
                "default_priority": skill["default_priority"],
            },
            "instructions": skill["instructions"],
            "routing": routing,
            "prioritization": prio,
            "rag_citations": rag_hits,
            "context_used": context or {},
        }


global_skills = SkillsRegistry()
