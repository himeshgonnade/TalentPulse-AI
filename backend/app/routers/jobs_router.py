from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import get_optional_user, require_hr
from ..database import get_db
from ..models import Application, Job, User
from ..schemas import JobCreate, JobOut, JobUpdate
from ..services.ai_analyzer import compute_job_content_hash, parse_min_years_from_str
from ..services.pdf_parser import normalize_skill

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def _serialize_job(job: Job, applicant_count: int = 0, has_applied: bool = False) -> JobOut:
    return JobOut(
        id=job.id,
        hr_id=job.hr_id,
        title=job.title,
        company=job.company,
        location=job.location,
        experience_required=job.experience_required,
        min_years=job.min_years,
        required_skills=job.required_skills or [],
        description=job.description,
        is_active=job.is_active,
        created_at=job.created_at,
        updated_at=job.updated_at,
        applicant_count=applicant_count,
        has_applied=has_applied,
    )


@router.get("", response_model=List[JobOut])
def list_jobs(
    q: Optional[str] = Query(default=None, max_length=120, description="Search title, company, or skill"),
    location: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    query = db.query(Job).filter(Job.is_active.is_(True))
    if location:
        query = query.filter(Job.location.ilike(f"%{location.strip()}%"))

    jobs = query.order_by(Job.created_at.desc()).all()

    if q:
        q_low = q.strip().lower()
        jobs = [
            j
            for j in jobs
            if q_low in j.title.lower()
            or q_low in j.company.lower()
            or q_low in j.description.lower()
            or any(q_low in s.lower() for s in (j.required_skills or []))
        ]

    applied_job_ids = set()
    if current_user and current_user.role == "candidate":
        rows = db.query(Application.job_id).filter(Application.candidate_id == current_user.id).all()
        applied_job_ids = {r[0] for r in rows}

    counts = dict(
        db.query(Application.job_id, func.count(Application.id))
        .group_by(Application.job_id)
        .all()
    )

    return [
        _serialize_job(j, applicant_count=counts.get(j.id, 0), has_applied=j.id in applied_job_ids)
        for j in jobs
    ]


@router.get("/my", response_model=List[JobOut])
def list_my_hr_jobs(
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    jobs = (
        db.query(Job)
        .filter(Job.hr_id == current_hr.id)
        .order_by(Job.created_at.desc())
        .all()
    )
    counts = dict(
        db.query(Application.job_id, func.count(Application.id))
        .group_by(Application.job_id)
        .all()
    )
    return [_serialize_job(j, applicant_count=counts.get(j.id, 0)) for j in jobs]


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if not job.is_active:
        is_owner = current_user is not None and current_user.role == "hr" and current_user.id == job.hr_id
        if not is_owner:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    has_applied = False
    if current_user and current_user.role == "candidate":
        has_applied = (
            db.query(Application)
            .filter(Application.job_id == job.id, Application.candidate_id == current_user.id)
            .first()
            is not None
        )
    count = db.query(func.count(Application.id)).filter(Application.job_id == job.id).scalar() or 0
    return _serialize_job(job, applicant_count=count, has_applied=has_applied)


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    cleaned_skills = [normalize_skill(s) for s in payload.required_skills if s.strip()]
    if not cleaned_skills:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one required skill is needed.")

    min_years = parse_min_years_from_str(payload.experience_required)
    content_hash = compute_job_content_hash(
        payload.title, cleaned_skills, payload.experience_required, payload.description
    )

    job = Job(
        hr_id=current_hr.id,
        title=payload.title.strip(),
        company=payload.company.strip(),
        location=payload.location.strip(),
        experience_required=payload.experience_required.strip(),
        min_years=min_years,
        required_skills=cleaned_skills,
        description=payload.description.strip(),
        is_active=True,
        content_hash=content_hash,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _serialize_job(job, applicant_count=0)


@router.patch("/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobUpdate,
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.hr_id != current_hr.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own job postings.")

    if payload.title is not None:
        job.title = payload.title.strip()
    if payload.company is not None:
        job.company = payload.company.strip()
    if payload.location is not None:
        job.location = payload.location.strip()
    if payload.experience_required is not None:
        job.experience_required = payload.experience_required.strip()
        job.min_years = parse_min_years_from_str(job.experience_required)
    if payload.required_skills is not None:
        cleaned = [normalize_skill(s) for s in payload.required_skills if s.strip()]
        if not cleaned:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Required skills cannot be empty.")
        job.required_skills = cleaned
    if payload.description is not None:
        job.description = payload.description.strip()
    if payload.is_active is not None:
        job.is_active = payload.is_active

    job.content_hash = compute_job_content_hash(
        job.title, job.required_skills or [], job.experience_required, job.description
    )
    db.commit()
    db.refresh(job)

    count = db.query(func.count(Application.id)).filter(Application.job_id == job.id).scalar() or 0
    return _serialize_job(job, applicant_count=count)


@router.patch("/{job_id}/deactivate", response_model=JobOut)
def deactivate_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.hr_id != current_hr.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only deactivate your own jobs.")

    job.is_active = False
    db.commit()
    db.refresh(job)
    count = db.query(func.count(Application.id)).filter(Application.job_id == job.id).scalar() or 0
    return _serialize_job(job, applicant_count=count)


@router.patch("/{job_id}/activate", response_model=JobOut)
def activate_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.hr_id != current_hr.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only activate your own jobs.")

    job.is_active = True
    db.commit()
    db.refresh(job)
    count = db.query(func.count(Application.id)).filter(Application.job_id == job.id).scalar() or 0
    return _serialize_job(job, applicant_count=count)

