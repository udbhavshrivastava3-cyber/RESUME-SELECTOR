"""MongoDB document factories: users (see common.py), jobs, resumes,
candidates, screening_results, interview_recommendations.

Motor stores plain dicts; these helpers centralize defaults/shaping so
collections stay consistent (spec asks for user.py, resume.py, candidate.py,
job.py, screening.py, interview.py — re-exported here via modules).
"""
from app.models.common import (  # noqa: F401
    RESUME_PUBLIC_FIELDS,
    new_job,
    new_resume,
    new_user,
    utcnow,
)
