from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


RoleType = Literal["candidate", "hr"]
ApplicationStatusType = Literal[
    "Applied",
    "Under Review",
    "Shortlisted",
    "Interview",
    "Offered",
    "Rejected",
]


# --- Auth ---
class UserRegister(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: RoleType
    company: Optional[str] = Field(default=None, max_length=150)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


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
    required_skills: List[str] = Field(min_length=1)
    description: str = Field(min_length=20)


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    company: Optional[str] = Field(default=None, min_length=2, max_length=150)
    location: Optional[str] = Field(default=None, min_length=2, max_length=150)
    experience_required: Optional[str] = Field(default=None, min_length=1, max_length=80)
    required_skills: Optional[List[str]] = None
    description: Optional[str] = Field(default=None, min_length=20)
    is_active: Optional[bool] = None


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


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatusType
    hr_notes: Optional[str] = Field(default=None, max_length=2000)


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

