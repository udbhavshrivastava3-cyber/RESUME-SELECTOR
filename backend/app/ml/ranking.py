"""Pure ranking logic: sort, assign ranks, verdict mapping."""
from app.config.settings import settings


def rank_results(results: list) -> list:
    """Sort results by overall score desc and attach rank (1-based).

    Tie-break: skill score, then semantic score, then name for stability.
    Each result needs dict fields: scores.overall, scores.skill, scores.semantic,
    candidate_name.
    """
    def sort_key(r):
        scores = r.get("scores", {})
        return (
            -float(scores.get("overall", 0)),
            -float(scores.get("skill", 0)),
            -float(scores.get("semantic", 0)),
            (r.get("candidate_name") or "").lower(),
        )

    ordered = sorted(results, key=sort_key)
    ranked = []
    prev_score = None
    prev_rank = 0
    for idx, r in enumerate(ordered, start=1):
        score = float(r.get("scores", {}).get("overall", 0))
        if prev_score is not None and abs(score - prev_score) < 1e-9:
            r["rank"] = prev_rank  # shared rank for exact ties
        else:
            r["rank"] = idx
            prev_rank = idx
        prev_score = score
        ranked.append(r)
    return ranked


def verdict_for_score(score: float) -> str:
    if score >= settings.THRESHOLD_STRONGLY_RECOMMEND:
        return "Strongly Recommended"
    if score >= settings.THRESHOLD_RECOMMEND:
        return "Recommended for Interview"
    if score >= settings.THRESHOLD_REVIEW:
        return "Review"
    return "Not Recommended"


RECOMMENDATION_TO_STATUS = {
    "Strongly Recommended": "Shortlisted",
    "Recommended for Interview": "Interview Recommended",
    "Review": "Screening",
    "Not Recommended": "Rejected",
}
