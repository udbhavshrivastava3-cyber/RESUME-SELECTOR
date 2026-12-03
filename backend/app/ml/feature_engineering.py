"""Structured feature scores for hybrid matching (all 0-100)."""
import re

from app.ml.preprocessing import keywords
from app.services.skill_extractor import SkillExtractor

_skill_extractor = SkillExtractor()

DEGREE_ORDER = {"none": 0, "associate": 1, "bachelor's": 2, "master's": 3, "ph.d.": 4}


def _canonical_list(names: list) -> list:
    return [_skill_extractor.canonical(n) for n in names]


def skill_overlap_score(
    resume_skills: list,
    required: list,
    preferred: list,
) -> tuple:
    """Returns (score 0-100, matched, missing, additional, gap_percent).

    Weighted: required skills count double vs preferred. Set-based overlap on
    canonical taxonomy names (so 'Postgres' matches the 'PostgreSQL' entry).
    """
    resume_canon = _canonical_list(resume_skills)
    resume_set = {s.lower() for s in resume_canon}

    req_canon = _canonical_list(required)
    pref_canon = _canonical_list(preferred)

    matched, missing = [], []
    for skill in req_canon:
        if skill.lower() in resume_set:
            matched.append(skill)
        else:
            missing.append(skill)

    pref_matched = [s for s in pref_canon if s.lower() in resume_set]
    pref_matched_lower = {s.lower() for s in pref_matched}
    matched_lower = {s.lower() for s in matched}
    additional = [
        s for s in resume_canon
        if s.lower() not in matched_lower and s.lower() not in pref_matched_lower
    ]

    req_w = len(req_canon) * 2.0
    pref_w = len(pref_canon) * 1.0
    if req_w + pref_w == 0:
        return 100.0, matched, missing, additional, 0.0

    earned = len(matched) * 2.0 + len(pref_matched) * 1.0
    score = 100.0 * earned / (req_w + pref_w)
    gap = 100.0 * len(missing) / len(req_canon) if req_canon else 0.0
    return round(min(100.0, score), 2), matched, missing, additional, round(gap, 1)


def experience_score(candidate_years, required: str) -> tuple:
    """Score experience vs requirement string like '4+ years'."""
    if required:
        match = re.search(r"(\d+)", str(required))
        required_years = float(match.group(1)) if match else None
    else:
        required_years = None

    if candidate_years is None:
        return (55.0 if required_years in (None, 0) else 40.0), required_years

    if required_years is None or required_years == 0:
        return 85.0, None

    if candidate_years >= required_years:
        # Full marks up to +2 years beyond, then plateau
        bonus = min(1.0, (candidate_years - required_years) / 2.0)
        return min(100.0, 90.0 + 10.0 * bonus), required_years
    ratio = candidate_years / required_years
    if ratio >= 0.75:
        return round(60.0 + 30.0 * ratio, 2), required_years
    return round(max(15.0, 60.0 * ratio ** 1.4), 2), required_years


def education_score(resume_education: list, required: str) -> float:
    """Compare highest achieved degree with the requirement string."""
    required_low = (required or "").lower()
    req_level = "none"
    if re.search(r"ph\.?d|doctorate|doctoral", required_low):
        req_level = "ph.d."
    elif re.search(r"master|m\.s\b|m\.sc|m\.tech|mba", required_low):
        req_level = "master's"
    elif re.search(r"bachelor|b\.s\b|b\.sc|b\.e\b|b\.tech|undergraduate degree", required_low):
        req_level = "bachelor's"
    elif re.search(r"associate|diploma", required_low):
        req_level = "associate"

    highest = "none"
    fields = set()
    for edu in resume_education or []:
        degree = (edu.get("degree") or "").lower()
        if "ph.d" in degree or "phd" in degree:
            level = "ph.d."
        elif "master" in degree:
            level = "master's"
        elif "bachelor" in degree:
            level = "bachelor's"
        elif "associate" in degree or "diploma" in degree:
            level = "associate"
        else:
            level = "none"
        if DEGREE_ORDER.get(level, 0) > DEGREE_ORDER.get(highest, 0):
            highest = level
        raw = (edu.get("raw") or "").lower()
        for kw in ("computer science", "software", "engineering", "data", "information"):
            if kw in raw:
                fields.add(kw)

    req_field = None
    for kw in ("computer science", "software", "data", "engineering", "statistics", "business"):
        if kw in required_low:
            req_field = kw
            break

    if req_level == "none":
        base = 85.0 if highest != "none" else 70.0
    elif DEGREE_ORDER.get(highest, 0) >= DEGREE_ORDER.get(req_level, 0):
        base = 100.0
    else:
        # one level below requirement gets 65, further below decays
        diff = DEGREE_ORDER.get(req_level, 0) - DEGREE_ORDER.get(highest, 0)
        base = max(30.0, 65.0 - (diff - 1) * 20.0)

    if req_field and fields:
        base = min(100.0, base + (5.0 if req_field in fields else 0.0))
    return round(base, 2)


def project_score(resume_projects: list, resume_text: str, job_text: str) -> float:
    """Semantic relevance of resume projects to the job description."""
    if not resume_projects:
        return 55.0
    try:
        import numpy as np

        from app.ml.similarity import semantic_to_score
        from app.services.embedding_service import embedding_service

        if embedding_service.model is None and embedding_service.backend != "tfidf":
            return 55.0
        proj_texts = [
            f"{p.get('name', '')} {p.get('description', '')}".strip() for p in resume_projects[:8]
        ]
        proj_texts = [t for t in proj_texts if t]
        if not proj_texts:
            return 55.0
        sims = embedding_service.encode_texts(proj_texts) @ embedding_service.encode_texts([job_text]).T
        best = float(np.max(sims))
        return semantic_to_score(best)
    except Exception:
        return 55.0


def certification_score(resume_certs: list, required: str, job_text: str) -> float:
    if resume_certs:
        return 95.0
    low = (required or "").lower() + " " + job_text.lower()
    if re.search(r"certification|required|preferred", low):
        return 50.0
    return 80.0


def keyword_score(resume_text: str, job_text: str) -> float:
    """Jaccard-style overlap of informative keywords."""
    r = set(keywords(resume_text))
    j = set(keywords(job_text))
    if not r or not j:
        return 0.0
    overlap = len(r & j)
    denom = min(len(r), len(j))
    return round(100.0 * overlap / denom, 2)
