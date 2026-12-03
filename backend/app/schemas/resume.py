"""Resume & screening schemas aligned with the frontend candidate shape."""
from typing import List, Optional

from pydantic import BaseModel, Field


class ExperienceItem(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    raw: Optional[str] = None


class EducationItem(BaseModel):
    degree: Optional[str] = None
    university: Optional[str] = None
    year: Optional[str] = None
    raw: Optional[str] = None


class ProjectItem(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class ParsedResume(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    links: List[str] = Field(default_factory=list)
    summary: str = ""
    skills: List[str] = Field(default_factory=list)
    programming_languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    domains: List[str] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    experience: List[ExperienceItem] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    job_titles: List[str] = Field(default_factory=list)
    companies: List[str] = Field(default_factory=list)
    years_of_experience: Optional[float] = None


class ResumeUploadResult(BaseModel):
    success: bool = True
    resume_id: str
    file_name: str
    parsed: ParsedResume


class ExplainableItem(BaseModel):
    type: str  # positive | neutral | negative
    title: str
    description: str


class ScreeningOut(BaseModel):
    id: str
    job_id: str
    resume_id: str
    candidate_id: str
    overall_score: int
    semantic_score: int
    skill_score: int
    experience_score: int
    education_score: int
    project_score: int
    keyword_score: int
    certification_score: int
    matching_skills: List[str]
    missing_skills: List[str]
    additional_skills: List[str]
    skill_gap_percent: float
    strengths: List[str]
    weaknesses: List[str]
    explainable_reasoning: List[ExplainableItem]
    recommendation: str
    engine: str = "hybrid-ml"
    rank: Optional[int] = None


class InterviewQuestion(BaseModel):
    id: str
    category: str  # Technical | Coding | Project | Skill Gap | Behavioral | Situational | HR
    difficulty: str  # Easy | Medium | Hard
    question: str
    rubric: str


class InterviewRecommendationOut(BaseModel):
    id: str
    candidate_id: str
    job_id: Optional[str] = None
    verdict: str
    score: int
    summary: str
    suggested_focus: str
    questions: List[InterviewQuestion]
    generated_by: str = "deterministic-nlp"
