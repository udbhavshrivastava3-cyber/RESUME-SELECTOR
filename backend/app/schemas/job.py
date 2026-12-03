"""Job schemas matching the frontend mockData job shape.

The frontend sends camelCase (`requiredSkills`, `employmentType`, ...);
these models accept BOTH camelCase and snake_case so the API is tolerant.
"""
from typing import List, Optional

from pydantic import AliasChoices, BaseModel, Field


class JobCreate(BaseModel):
    model_config = {"populate_by_name": True}

    title: str = Field(..., min_length=2, max_length=160)
    department: Optional[str] = "General"
    company: Optional[str] = None
    location: Optional[str] = ""
    employment_type: str = Field(
        "Full-Time", validation_alias=AliasChoices("employment_type", "employmentType")
    )
    experience_required: str = Field(
        "Not specified", validation_alias=AliasChoices("experience_required", "experienceRequired")
    )
    education_required: str = Field(
        "Bachelor's degree", validation_alias=AliasChoices("education_required", "educationRequired")
    )
    salary_range: Optional[str] = Field(
        "", validation_alias=AliasChoices("salary_range", "salaryRange")
    )
    description: str = Field(..., min_length=10)
    required_skills: List[str] = Field(
        default_factory=list, validation_alias=AliasChoices("required_skills", "requiredSkills")
    )
    preferred_skills: List[str] = Field(
        default_factory=list, validation_alias=AliasChoices("preferred_skills", "preferredSkills")
    )
    status: str = "Active"


class JobUpdate(BaseModel):
    model_config = {"populate_by_name": True}

    title: Optional[str] = Field(None, min_length=2, max_length=160)
    department: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    employment_type: Optional[str] = Field(
        None, validation_alias=AliasChoices("employment_type", "employmentType")
    )
    experience_required: Optional[str] = Field(
        None, validation_alias=AliasChoices("experience_required", "experienceRequired")
    )
    education_required: Optional[str] = Field(
        None, validation_alias=AliasChoices("education_required", "educationRequired")
    )
    salary_range: Optional[str] = Field(
        None, validation_alias=AliasChoices("salary_range", "salaryRange")
    )
    description: Optional[str] = Field(None, min_length=10)
    required_skills: Optional[List[str]] = Field(
        None, validation_alias=AliasChoices("required_skills", "requiredSkills")
    )
    preferred_skills: Optional[List[str]] = Field(
        None, validation_alias=AliasChoices("preferred_skills", "preferredSkills")
    )
    status: Optional[str] = None


class JobOut(BaseModel):
    id: str
    title: str
    department: str
    company: str
    location: str
    employment_type: str
    experience_required: str
    education_required: str
    salary_range: str
    description: str
    required_skills: List[str]
    preferred_skills: List[str]
    status: str
    candidates_count: int = 0
    created_at: Optional[str] = None
