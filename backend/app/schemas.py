from datetime import datetime
import re
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .security import sanitize_text

RoleType = Literal["candidate", "hr"]
ApplicationStatusType = Literal[
    "Applied",
    "Under Review",
    "Shortlisted",
    "Interview",
    "Offered",
    "Rejected",
]


def _validate_strong_password(v: str) -> str:
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes.")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must include at least one letter and one number.")
    return v


# --- Auth ---
class UserRegister(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: RoleType
    company: Optional[str] = Field(default=None, max_length=150)

    @field_validator("full_name", "company")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(v, max_length=150)
        if not cleaned:
            raise ValueError("Field cannot be empty after sanitization.")
        return cleaned

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        return _validate_strong_password(v)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    company: Optional[str] = None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Jobs ---
class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    company: str = Field(min_length=2, max_length=150)
    location: str = Field(min_length=2, max_length=150)
    experience_required: str = Field(min_length=1, max_length=80)
    required_skills: List[str] = Field(min_length=1, max_length=40)
    description: str = Field(min_length=20, max_length=8000)

    @field_validator("title", "company", "location", "experience_required", "description")
    @classmethod
    def _clean_fields(cls, v: str) -> str:
        cleaned = sanitize_text(v, max_length=8000)
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("required_skills")
    @classmethod
    def _clean_skills(cls, v: List[str]) -> List[str]:
        cleaned = [sanitize_text(s, max_length=60) for s in v]
        cleaned = [s for s in cleaned if s]
        if not cleaned:
            raise ValueError("At least one valid required skill is needed.")
        return cleaned


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    company: Optional[str] = Field(default=None, min_length=2, max_length=150)
    location: Optional[str] = Field(default=None, min_length=2, max_length=150)
    experience_required: Optional[str] = Field(default=None, min_length=1, max_length=80)
    required_skills: Optional[List[str]] = Field(default=None, max_length=40)
    description: Optional[str] = Field(default=None, min_length=20, max_length=8000)
    is_active: Optional[bool] = None

    @field_validator("title", "company", "location", "experience_required", "description")
    @classmethod
    def _clean_opt_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(v, max_length=8000)
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("required_skills")
    @classmethod
    def _clean_opt_skills(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        cleaned = [sanitize_text(s, max_length=60) for s in v]
        cleaned = [s for s in cleaned if s]
        if not cleaned:
            raise ValueError("Required skills cannot be empty.")
        return cleaned


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hr_id: int
    title: str
    company: str
    location: str
    experience_required: str
    min_years: float
    required_skills: List[str]
    description: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    applicant_count: int = 0
    has_applied: bool = False


# --- Resumes ---
class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_id: int
    filename: str
    extracted_skills: List[str]
    extracted_experience: List[str]
    extracted_education: List[str]
    extracted_projects: List[str]
    estimated_years_experience: float
    created_at: datetime
    raw_text_preview: str = ""


# --- AI Analysis ---
class AnalyzeRequest(BaseModel):
    resume_id: int
    job_id: int
    force_refresh: bool = False


class BulletRewriteOut(BaseModel):
    original_context: str
    suggested_rewrite: str
    rationale: str


class AIAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resume_id: int
    job_id: int
    compatibility_score: int
    skills_score: int
    experience_score: int
    relevance_score: int
    matching_skills: List[str]
    missing_skills: List[str]
    suggestions: List[str]
    bullet_rewrites: List[BulletRewriteOut]
    interview_questions: List[str]
    cover_note_draft: str
    provider_used: str
    cached: bool = False
    created_at: datetime


class JobRecommendationOut(BaseModel):
    job: JobOut
    compatibility_score: int
    matching_skills: List[str]
    missing_skills: List[str]


# --- Applications ---
class ApplicationCreate(BaseModel):
    job_id: int
    resume_id: int
    cover_note: Optional[str] = Field(default=None, max_length=2500)

    @field_validator("cover_note")
    @classmethod
    def _clean_cover_note(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return sanitize_text(v, max_length=2500)


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatusType
    hr_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("hr_notes")
    @classmethod
    def _clean_hr_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return sanitize_text(v, max_length=2000)


class ApplicationHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    note: Optional[str] = None
    changed_at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    candidate_id: int
    resume_id: int
    status: str
    cover_note: Optional[str] = None
    hr_notes: Optional[str] = None
    compatibility_score: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    job_title: str = ""
    job_company: str = ""
    job_location: str = ""
    candidate_name: str = ""
    candidate_email: str = ""
    resume_filename: str = ""
    candidate_skills: List[str] = []
    matching_skills: List[str] = []
    missing_skills: List[str] = []
    history: List[ApplicationHistoryOut] = []
