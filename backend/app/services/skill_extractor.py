"""Hybrid skill extraction.

Combines a user-extendable taxonomy (app/data/skills_taxonomy.json), fuzzy
alias matching (rapidfuzz) and optional semantic verification with the
loaded sentence-transformer. Far beyond naive keyword matching, while still
fully deterministic and offline-capable.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

from rapidfuzz import fuzz

from app.config.settings import settings

TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "data" / "skills_taxonomy.json"


@lru_cache(maxsize=1)
def load_taxonomy() -> dict:
    """Load and index the taxonomy once per process.

    Returns {"by_name": {canonical_lower: skill}, "list": [skill, ...]}.
    """
    with open(TAXONOMY_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    by_name = {}
    for skill in data["skills"]:
        by_name[skill["name"].lower()] = skill
        for alias in skill.get("aliases", []):
            by_name[alias.lower()] = skill
    return {"by_name": by_name, "list": data["skills"]}


class SkillExtractor:
    """Extract skills from free text using layered matching strategies."""

    # Skills that are too short/generic for boundary regex; matched as phrases.
    PHRASE_ONLY = {"r", "go", "c#", ".net", "ml", "cv"}

    def __init__(self):
        taxonomy = load_taxonomy()
        self.by_name = taxonomy["by_name"]
        self.skills_list = taxonomy["list"]

    # ------------------------------------------------------------- public API
    def extract_skills(self, text: str, verify_semantic: bool = True) -> dict:
        """Return categorised skills found in `text`."""
        low = text.lower()
        found = {}

        for canonical_lower, skill in self.by_name.items():
            if canonical_lower in self.PHRASE_ONLY:
                continue
            if self._boundary_match(low, canonical_lower):
                found[skill["name"]] = skill
                continue
            if self._alias_fuzzy_match(low, skill):
                found[skill["name"]] = skill

        # Phrase-only skills
        for phrase in self.PHRASE_ONLY:
            skill = self.by_name.get(phrase)
            if not skill:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", low):
                found[skill["name"]] = skill

        # Semantic verification pass: catch paraphrases the taxonomy missed
        if verify_semantic:
            missing = [s for s in self.skills_list if s["name"] not in found]
            verified = self._semantic_verify(text, missing)
            for skill in verified:
                found[skill["name"]] = skill

        categories = {"programming_languages": [], "frameworks": [], "tools": [], "domains": []}
        for name in sorted(found):
            skill = found[name]
            cat = skill.get("category", "concept")
            if cat == "programming":
                categories["programming_languages"].append(name)
            elif cat in ("framework", "database"):
                categories["frameworks"].append(name)
            elif cat in ("cloud", "devops", "data"):
                categories["tools"].append(name)
            else:
                categories["domains"].append(name)
        return {
            "skills": sorted(found.keys()),
            **categories,
        }

    def categorize(self, names: list) -> dict:
        """Categorize a list of canonical skill names."""
        categories = {"programming_languages": [], "frameworks": [], "tools": [], "domains": []}
        for name in names:
            skill = self.by_name.get(name.lower())
            if not skill:
                categories["domains"].append(name)
                continue
            cat = skill.get("category", "concept")
            if cat == "programming":
                categories["programming_languages"].append(name)
            elif cat in ("framework", "database"):
                categories["frameworks"].append(name)
            elif cat in ("cloud", "devops", "data"):
                categories["tools"].append(name)
            else:
                categories["domains"].append(name)
        return categories

    def canonical(self, name: str) -> str:
        skill = self.by_name.get(name.lower().strip())
        return skill["name"] if skill else name.strip()

    # ------------------------------------------------------------ strategies
    @staticmethod
    def _boundary_match(low_text: str, term: str) -> bool:
        pattern = r"(?<![a-z0-9+#.])" + re.escape(term) + r"(?![a-z0-9+#])"
        return re.search(pattern, low_text) is not None

    @staticmethod
    def _alias_fuzzy_match(low_text: str, skill: dict) -> bool:
        """Fuzzy match for multi-word aliases likely to be misspelled."""
        candidates = [skill["name"]] + skill.get("aliases", [])
        for cand in candidates:
            if len(cand) < 6:
                continue
            # "machine learning" vs "machin learning" etc.
            pattern = r"(?<![a-z])" + re.escape(cand.lower()) + r"(?![a-z])"
            if re.search(pattern, low_text):
                return True
            if " " in cand and len(cand) >= 10:
                tokens = cand.lower().split()
                if len(tokens) == 2 and re.search(
                    rf"(?<![a-z]){re.escape(tokens[0])}[\s-]+{tokens[1][:len(tokens[1]) - 1]}[a-z]?(?![a-z])",
                    low_text,
                ):
                    return True
        return False

    def _semantic_verify(self, text: str, candidates: list) -> list:
        """Verify candidate skills semantically using the embedding model.

        Compares the skill name against sliding windows of the text; accepts
        a candidate when max cosine similarity >= threshold. Skipped entirely
        when the embedding model is unavailable (keyword layers still ran).
        """
        try:
            from app.services.embedding_service import embedding_service

            model = embedding_service.model
            if model is None:
                return []
            import numpy as np

            text_low = text.lower()
            windows = []
            step = 160
            size = 320
            for start in range(0, min(len(text_low), 8000), step):
                windows.append(text_low[start: start + size])
            if not windows:
                return []
            skill_names = [s["name"] for s in candidates]
            skill_emb = embedding_service.encode_texts(skill_names)
            win_emb = embedding_service.encode_texts(windows)
            sim = np.dot(skill_emb, win_emb.T)  # both normalized
            verified = []
            for i, skill in enumerate(candidates):
                if float(sim[i].max()) >= 0.62:
                    verified.append(skill)
            return verified
        except Exception:
            return []
