"""Unit tests: skill extractor, feature engineering, similarity, ranking."""
import math

from app.ml.feature_engineering import (
    education_score,
    experience_score,
    keyword_score,
    skill_overlap_score,
)
from app.ml.ranking import rank_results, verdict_for_score
from app.ml.similarity import cosine_similarity
from app.services.skill_extractor import SkillExtractor, load_taxonomy


# ---------------------------------------------------------------- taxonomy
def test_taxonomy_loads_and_is_extendable():
    tax = load_taxonomy()
    assert tax["list"] and tax["by_name"]
    names = {s["name"] for s in tax["list"]}
    # Core coverage from the brief
    assert {"Python", "Java", "JavaScript", "React", "Node.js", "FastAPI", "Django",
            "MongoDB", "MySQL", "PostgreSQL", "AWS", "Docker", "Kubernetes"} <= names


def test_alias_resolution():
    ex = SkillExtractor()
    assert ex.canonical("Postgres") == "PostgreSQL"
    assert ex.canonical("JS") == "JavaScript"


# ---------------------------------------------------------- skill extractor
def test_extract_skills_categorizes():
    ex = SkillExtractor()
    text = (
        "Built services with Python and FastAPI backed by MongoDB and Redis; "
        "deployed on AWS using Docker and Kubernetes."
    )
    out = ex.extract_skills(text, verify_semantic=False)
    assert "Python" in out["programming_languages"]
    assert "FastAPI" in out["frameworks"]
    assert "MongoDB" in out["frameworks"]
    assert "Docker" in out["tools"]
    assert "AWS" in out["tools"]


def test_extract_skills_avoids_substring_false_positives():
    ex = SkillExtractor()
    out = ex.extract_skills("Pythoneer Randalism", verify_semantic=False)
    assert "Python" not in out["skills"]
    assert "R" not in out["skills"]


def test_extract_skills_phrase_only_terms():
    ex = SkillExtractor()
    out = ex.extract_skills("experience with C# and Go", verify_semantic=False)
    assert "C#" in out["programming_languages"]
    assert "Go" in out["programming_languages"]


# ------------------------------------------------------- feature engineering
def test_skill_overlap_basic():
    score, matched, missing, additional, gap = skill_overlap_score(
        ["Python", "FastAPI", "MongoDB", "React"],
        required=["Python", "FastAPI", "MongoDB", "Docker"],
        preferred=["Kubernetes"],
    )
    assert matched == ["Python", "FastAPI", "MongoDB"]
    assert missing == ["Docker"]
    assert "React" in additional
    assert gap == 25.0  # 1 of 4 required missing
    # 3 required matched (x2) + 0 preferred (x1) over (4x2 + 1x1) = 6/9
    assert math.isclose(score, 66.67, abs_tol=0.01)


def test_skill_overlap_canonicalization():
    # 'Postgres' must count as PostgreSQL via taxonomy canonicalization
    score, matched, missing, _, _ = skill_overlap_score(
        ["Postgres"], required=["PostgreSQL"], preferred=[],
    )
    assert matched == ["PostgreSQL"] and missing == []


def test_experience_score_paths():
    assert experience_score(5.0, "4+ years")[0] >= 90
    assert experience_score(2.0, "4+ years")[0] < 60
    assert experience_score(None, "4+ years")[0] == 40.0
    assert experience_score(3.0, "")[0] == 85.0


def test_education_score_levels():
    phd = [{"degree": "Ph.D.", "university": "MIT", "raw": "Ph.D. Computer Science"}]
    bachelor = [{"degree": "Bachelor's", "university": "X", "raw": "B.S. Computer Science"}]
    assert education_score(phd, "Master's degree") == 100.0
    assert education_score(bachelor, "Master's degree") < 70
    assert education_score(bachelor, "Bachelor's degree") == 100.0
    assert education_score([], "Bachelor's degree") < 50


def test_keyword_score_bounds():
    assert keyword_score("python fastapi docker", "python fastapi docker") == 100.0
    assert keyword_score("", "python") == 0.0


# --------------------------------------------------------------- similarity
def test_cosine_similarity():
    assert cosine_similarity([1, 0], [1, 0]) == 1.0
    assert cosine_similarity([1, 0], [0, 1]) == 0.0
    assert cosine_similarity([0, 0], [1, 1]) == 0.0  # zero-vector safe


# ------------------------------------------------------------------ ranking
def test_rank_results_orders_and_ties():
    rows = [
        {"candidate_name": "C", "scores": {"overall": 70, "skill": 80, "semantic": 60}},
        {"candidate_name": "A", "scores": {"overall": 90, "skill": 95, "semantic": 88}},
        {"candidate_name": "B", "scores": {"overall": 90, "skill": 95, "semantic": 88}},  # exact tie
        {"candidate_name": "D", "scores": {"overall": 55, "skill": 60, "semantic": 50}},
    ]
    ranked = rank_results(rows)
    assert [r["candidate_name"] for r in ranked] == ["A", "B", "C", "D"]
    assert [r["rank"] for r in ranked] == [1, 1, 3, 4]  # shared rank for tie


def test_verdict_for_score_thresholds():
    assert verdict_for_score(95) == "Strongly Recommended"
    assert verdict_for_score(85) == "Recommended for Interview"
    assert verdict_for_score(75) == "Review"
    assert verdict_for_score(40) == "Not Recommended"
