from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from ..auth import get_current_user, require_candidate, require_hr
from ..config import get_settings
from ..database import get_db
from ..models import Application, ApplicationStatusHistory, Job, Resume, User
from ..schemas import ApplicationCreate, ApplicationHistoryOut, ApplicationOut, ApplicationStatusUpdate
from ..services.ai_analyzer import analyze_resume_against_job

router = APIRouter(prefix="/api/applications", tags=["Applications"])
settings = get_settings()


def _serialize_application(app: Application) -> ApplicationOut:
    job = app.job
    candidate = app.candidate
    resume = app.resume

    # Compute matching/missing skills quickly if job & resume exist
    matching_skills: List[str] = []
    missing_skills: List[str] = []
    if job and resume:
        quick = analyze_resume_against_job(
            resume_text=resume.raw_text,
            resume_skills=resume.extracted_skills or [],
            resume_experience=resume.extracted_experience or [],
            resume_projects=resume.extracted_projects or [],
            resume_years=resume.estimated_years_experience,
            job_title=job.title,
            job_company=job.company,
            job_required_skills=job.required_skills or [],
            job_min_years=job.min_years,
            job_experience_required=job.experience_required,
            job_description=job.description,
            use_llm=False,
        )
        matching_skills = quick["matching_skills"]
        missing_skills = quick["missing_skills"]

    return ApplicationOut(
        id=app.id,
        job_id=app.job_id,
        candidate_id=app.candidate_id,
        resume_id=app.resume_id,
        status=app.status,
        cover_note=app.cover_note,
        hr_notes=app.hr_notes,
        compatibility_score=app.compatibility_score,
        created_at=app.created_at,
        updated_at=app.updated_at,
        job_title=job.title if job else "",
        job_company=job.company if job else "",
        job_location=job.location if job else "",
        candidate_name=candidate.full_name if candidate else "",
        candidate_email=candidate.email if candidate else "",
        resume_filename=resume.filename if resume else "",
        candidate_skills=(resume.extracted_skills or []) if resume else [],
        matching_skills=matching_skills,
        missing_skills=missing_skills,
        history=[ApplicationHistoryOut.model_validate(h) for h in (app.history or [])],
    )


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_for_job(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if not job.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This job posting is no longer active.")

    resume = db.query(Resume).filter(Resume.id == payload.resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if resume.candidate_id != current_candidate.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only apply with your own resume.")

    duplicate = (
        db.query(Application)
        .filter(Application.job_id == job.id, Application.candidate_id == current_candidate.id)
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied for this job.",
        )

    quick_score = analyze_resume_against_job(
        resume_text=resume.raw_text,
        resume_skills=resume.extracted_skills or [],
        resume_experience=resume.extracted_experience or [],
        resume_projects=resume.extracted_projects or [],
        resume_years=resume.estimated_years_experience,
        job_title=job.title,
        job_company=job.company,
        job_required_skills=job.required_skills or [],
        job_min_years=job.min_years,
        job_experience_required=job.experience_required,
        job_description=job.description,
        use_llm=False,
    )

    app = Application(
        job_id=job.id,
        candidate_id=current_candidate.id,
        resume_id=resume.id,
        status="Applied",
        cover_note=payload.cover_note.strip() if payload.cover_note else None,
        compatibility_score=quick_score["compatibility_score"],
    )
    db.add(app)
    db.flush()

    history_entry = ApplicationStatusHistory(
        application_id=app.id,
        status="Applied",
        note="Application submitted by candidate",
        changed_by_id=current_candidate.id,
    )
    db.add(history_entry)
    db.commit()
    db.refresh(app)

    loaded = (
        db.query(Application)
        .options(
            joinedload(Application.job),
            joinedload(Application.candidate),
            joinedload(Application.resume),
            joinedload(Application.history),
        )
        .filter(Application.id == app.id)
        .first()
    )
    return _serialize_application(loaded)


@router.get("/my", response_model=List[ApplicationOut])
def get_my_applications(
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    apps = (
        db.query(Application)
        .options(
            joinedload(Application.job),
            joinedload(Application.candidate),
            joinedload(Application.resume),
            joinedload(Application.history),
        )
        .filter(Application.candidate_id == current_candidate.id)
        .order_by(Application.created_at.desc())
        .all()
    )
    return [_serialize_application(a) for a in apps]


@router.get("/job/{job_id}", response_model=List[ApplicationOut])
def get_job_applicants(
    job_id: int,
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.hr_id != current_hr.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only view applicants for your own jobs.")

    apps = (
        db.query(Application)
        .options(
            joinedload(Application.job),
            joinedload(Application.candidate),
            joinedload(Application.resume),
            joinedload(Application.history),
        )
        .filter(Application.job_id == job_id)
        .order_by(Application.compatibility_score.desc(), Application.created_at.desc())
        .all()
    )
    return [_serialize_application(a) for a in apps]


@router.patch("/{application_id}/status", response_model=ApplicationOut)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_hr: User = Depends(require_hr),
):
    app = (
        db.query(Application)
        .options(
            joinedload(Application.job),
            joinedload(Application.candidate),
            joinedload(Application.resume),
            joinedload(Application.history),
        )
        .filter(Application.id == application_id)
        .first()
    )
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if app.job.hr_id != current_hr.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only update applications for your own jobs.")

    app.status = payload.status
    if payload.hr_notes is not None:
        app.hr_notes = payload.hr_notes.strip()

    history_entry = ApplicationStatusHistory(
        application_id=app.id,
        status=payload.status,
        note=payload.hr_notes.strip() if payload.hr_notes else f"Status updated to {payload.status}",
        changed_by_id=current_hr.id,
    )
    db.add(history_entry)
    db.commit()
    db.refresh(app)
    return _serialize_application(app)


@router.get("/{application_id}/resume/download")
def download_application_resume(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = (
        db.query(Application)
        .options(joinedload(Application.job), joinedload(Application.resume))
        .filter(Application.id == application_id)
        .first()
    )
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    is_candidate_owner = current_user.role == "candidate" and app.candidate_id == current_user.id
    is_hr_owner = current_user.role == "hr" and app.job.hr_id == current_user.id
    if not (is_candidate_owner or is_hr_owner):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    upload_root = settings.upload_path.resolve()
    file_path = Path(app.resume.stored_path).resolve()
    if not file_path.is_relative_to(upload_root) or not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume file not found")

    return FileResponse(
        path=str(file_path),
        filename=Path(app.resume.filename).name,
        media_type="application/pdf",
        content_disposition_type="attachment",
    )

