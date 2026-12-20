"""
GIKFix RAG Pipeline (Pure Python, Zero External Dependencies)
Implements document ingestion, chunking, TF-IDF vectorization, and
cosine-similarity top-k retrieval with structured source citations.

Sources indexed:
  1. GIKI Maintenance Knowledge Base (`ai/chatbot.py`)
  2. Declarative Skill SOPs (`skills/*/SKILL.md`)
  3. Live resolved ticket resolution notes from SQLite (`backend/gikfix.db`)
"""

import math
import os
import re
from typing import Any, Dict, List, Optional

from .chatbot import GIKI_KNOWLEDGE_BASE
from .llm_config import PROJECT_ROOT

RAG_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "your", "are", "was",
    "were", "have", "has", "had", "not", "but", "can", "will", "into", "onto",
    "when", "where", "what", "which", "who", "how", "why", "its", "our", "out",
    "all", "any", "one", "two", "use", "using", "you", "then", "than", "also",
}

CAMPUS_POLICY_DOCS = [
    {
        "id": "policy_sla_tiers",
        "title": "GIKFix Campus SLA & Dispatch Policy",
        "category": "Policy",
        "content": (
            "Critical hazards (electric shock, sparking sockets, smoke, fire, gas leak, burst pipe, flooding) "
            "trigger a 1-hour emergency SLA and immediate dispatch override. "
            "High priority (academic lab stoppage, complete wing outage, main water outage) has a 4-hour SLA. "
            "Medium priority (standard room fixtures, leaking tap, broken desk) has a 24-hour SLA. "
            "Low priority (routine cosmetic repairs, minor paint peeling, scratches) has a 48-hour SLA."
        ),
    },
    {
        "id": "policy_hostel_electrical_safety",
        "title": "GIKI Hostel Electrical Safety & Load Policy",
        "category": "Electrical",
        "content": (
            "Each GIKI hostel room circuit is rated for a 1000W load limit. Electric heaters, induction stoves, "
            "and high-wattage kettles frequently trip the corridor miniature circuit breaker (MCB). "
            "Never reset a breaker more than once if it trips immediately with appliances unplugged. "
            "Burnt smell, sparking outlets, soot marks, or exposed wiring are Critical life-safety hazards: "
            "turn off the main switch, keep clear, and escalate immediately to the Electrical Maintenance Wing (Ext. 2202)."
        ),
    },
    {
        "id": "policy_escalation_contacts",
        "title": "GIKI Campus Maintenance Department Contacts",
        "category": "Hostel",
        "content": (
            "IT & Network Services: Ext. 2201 (Eduroam, GIK-Student Wi-Fi, projectors, lab PCs, printers). "
            "Electrical Maintenance Wing: Ext. 2202 (sockets, MCB breakers, fans, tube lights, ACs). "
            "Plumbing & Sanitation Division: Ext. 2203 (water leaks, geysers, flush cisterns, drains, pumps). "
            "Hostel Administration & Estate: Ext. 2204 (room keys, locks, beds, furniture, pest control, wardens)."
        ),
    },
]


def _tokenize(text: str) -> List[str]:
    cleaned = text.lower()
    cleaned = re.sub(r"\bwi-fi\b", "wifi", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return [t for t in cleaned.split() if len(t) >= 2 and t not in RAG_STOPWORDS]


def _chunk_text(text: str, max_words: int = 90, overlap: int = 20) -> List[str]:
    words = text.split()
    if len(words) <= max_words:
        return [text.strip()] if text.strip() else []
    chunks = []
    step = max(1, max_words - overlap)
    for start in range(0, len(words), step):
        piece = " ".join(words[start:start + max_words]).strip()
        if piece:
            chunks.append(piece)
        if start + max_words >= len(words):
            break
    return chunks


class GIKFixRAGPipeline:
    """Pure-Python TF-IDF + cosine similarity RAG retriever with source citations."""

    def __init__(self):
        self.documents: List[Dict[str, Any]] = []
        self.chunks: List[Dict[str, Any]] = []
        self.idf: Dict[str, float] = {}
        self.chunk_vectors: List[Dict[str, float]] = []
        self.chunk_norms: List[float] = []
        self._indexed = False

    def _collect_documents(self) -> List[Dict[str, Any]]:
        docs: List[Dict[str, Any]] = []

        # 1. Knowledge base articles
        for article in GIKI_KNOWLEDGE_BASE:
            body = (
                f"{article['summary']} "
                f"Keywords: {', '.join(article.get('keywords', []))}. "
                + " ".join(article.get("troubleshooting_steps", []))
            )
            docs.append({
                "id": article["id"],
                "title": article["title"],
                "category": article["category"],
                "source_type": "knowledge_base",
                "content": body,
            })

        # 2. Built-in campus SOP policies
        for pol in CAMPUS_POLICY_DOCS:
            docs.append({
                "id": pol["id"],
                "title": pol["title"],
                "category": pol["category"],
                "source_type": "campus_policy",
                "content": pol["content"],
            })

        # 3. Declarative SKILL.md docs if present
        skills_dir = os.path.join(PROJECT_ROOT, "skills")
        if os.path.isdir(skills_dir):
            for entry in sorted(os.listdir(skills_dir)):
                skill_md = os.path.join(skills_dir, entry, "SKILL.md")
                if not os.path.isfile(skill_md):
                    continue
                try:
                    with open(skill_md, "r", encoding="utf-8") as f:
                        raw = f.read()
                    body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, flags=re.DOTALL).strip()
                    if body:
                        docs.append({
                            "id": f"skill_{entry}",
                            "title": f"Skill SOP: {entry}",
                            "category": "Skill",
                            "source_type": "skill_sop",
                            "content": body,
                        })
                except OSError:
                    continue

        # 4. Resolved / closed ticket history lessons from SQLite
        try:
            from backend.db import get_db_connection
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT ticket_code, title, department, priority, resolution_notes
                FROM tickets
                WHERE resolution_notes IS NOT NULL AND TRIM(resolution_notes) != ''
                LIMIT 50
            """)
            for row in cur.fetchall():
                docs.append({
                    "id": f"ticket_{row['ticket_code']}",
                    "title": f"Resolved Ticket {row['ticket_code']}: {row['title']}",
                    "category": row["department"],
                    "source_type": "resolved_ticket",
                    "content": (
                        f"Department: {row['department']}. Priority: {row['priority']}. "
                        f"Issue: {row['title']}. Verified Resolution: {row['resolution_notes']}"
                    ),
                })
            conn.close()
        except Exception:
            pass

        return docs

    def build_index(self) -> Dict[str, Any]:
        """Rebuilds chunk list and TF-IDF vectors."""
        self.documents = self._collect_documents()
        self.chunks = []

        for doc in self.documents:
            for idx, chunk_text in enumerate(_chunk_text(doc["content"])):
                self.chunks.append({
                    "chunk_id": f"{doc['id']}#c{idx}",
                    "doc_id": doc["id"],
                    "title": doc["title"],
                    "category": doc["category"],
                    "source_type": doc["source_type"],
                    "text": chunk_text,
                })

        # Compute document frequency across chunks
        num_chunks = len(self.chunks)
        df: Dict[str, int] = {}
        tokenized_chunks: List[List[str]] = []

        for chunk in self.chunks:
            tokens = _tokenize(f"{chunk['title']} {chunk['category']} {chunk['text']}")
            tokenized_chunks.append(tokens)
            for tok in set(tokens):
                df[tok] = df.get(tok, 0) + 1

        self.idf = {
            tok: math.log((1 + num_chunks) / (1 + count)) + 1.0
            for tok, count in df.items()
        }

        self.chunk_vectors = []
        self.chunk_norms = []
        for tokens in tokenized_chunks:
            tf: Dict[str, int] = {}
            for tok in tokens:
                tf[tok] = tf.get(tok, 0) + 1
            vec = {
                tok: (1.0 + math.log(count)) * self.idf[tok]
                for tok, count in tf.items()
            }
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            self.chunk_vectors.append(vec)
            self.chunk_norms.append(norm)

        self._indexed = True
        return self.get_stats()

    def get_stats(self) -> Dict[str, Any]:
        if not self._indexed:
            self.build_index()
        by_type: Dict[str, int] = {}
        for doc in self.documents:
            t = doc["source_type"]
            by_type[t] = by_type.get(t, 0) + 1
        return {
            "total_documents": len(self.documents),
            "total_chunks": len(self.chunks),
            "vocab_size": len(self.idf),
            "sources_by_type": by_type,
            "retriever": "Pure-Python TF-IDF + Cosine Similarity",
        }

    def list_sources(self) -> List[Dict[str, Any]]:
        if not self._indexed:
            self.build_index()
        return [
            {
                "id": d["id"],
                "title": d["title"],
                "category": d["category"],
                "source_type": d["source_type"],
            }
            for d in self.documents
        ]

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.08,
        source_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves top-k relevant chunks with cosine similarity scores and citations."""
        if not self._indexed:
            self.build_index()

        tokens = _tokenize(query)
        if not tokens:
            return []

        q_tf: Dict[str, int] = {}
        for tok in tokens:
            q_tf[tok] = q_tf.get(tok, 0) + 1

        q_vec = {
            tok: (1.0 + math.log(count)) * self.idf[tok]
            for tok, count in q_tf.items()
            if tok in self.idf
        }
        if not q_vec:
            return []

        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
        scored = []
        for idx, (chunk, c_vec, c_norm) in enumerate(zip(self.chunks, self.chunk_vectors, self.chunk_norms)):
            if source_type and chunk["source_type"] != source_type:
                continue
            dot = sum(val * c_vec.get(tok, 0.0) for tok, val in q_vec.items())
            if dot <= 0:
                continue
            score = dot / (q_norm * c_norm)
            if score >= min_score:
                scored.append((score, idx))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        results = []
        for score, idx in scored[:top_k]:
            chunk = self.chunks[idx]
            results.append({
                "chunk_id": chunk["chunk_id"],
                "doc_id": chunk["doc_id"],
                "title": chunk["title"],
                "category": chunk["category"],
                "source_type": chunk["source_type"],
                "score": round(score, 4),
                "excerpt": chunk["text"],
            })
        return results

    def build_grounded_context(self, query: str, top_k: int = 3) -> Dict[str, Any]:
        hits = self.retrieve(query, top_k=top_k)
        if not hits:
            return {"context_text": "", "citations": []}
        lines = []
        for i, hit in enumerate(hits, start=1):
            lines.append(
                f"[Source {i}: {hit['title']} | {hit['source_type']} | score={hit['score']:.2f}]\n"
                f"{hit['excerpt']}"
            )
        return {
            "context_text": "\n\n".join(lines),
            "citations": hits,
        }


global_rag = GIKFixRAGPipeline()


def query_rag(query: str, top_k: int = 3, refresh: bool = False) -> Dict[str, Any]:
    if refresh or not global_rag._indexed:
        global_rag.build_index()
    hits = global_rag.retrieve(query, top_k=top_k)
    return {
        "query": query,
        "top_k": top_k,
        "matches": hits,
        "match_count": len(hits),
        "stats": global_rag.get_stats(),
    }
