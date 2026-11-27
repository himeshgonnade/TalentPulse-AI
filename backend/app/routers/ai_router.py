from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import require_candidate
from ..database import get_db
from ..models import AIAnalysis, Application, Job, Resume, User
from ..schemas import AIAnalysisOut, AnalyzeRequest, JobOut, JobRecommendationOut
from ..security import rate_limit
from ..services.ai_analyzer import (
    analyze_resume_against_job,
    compute_analysis_cache_key,
)

router = APIRouter(prefix="/api/ai", tags=["AI Resume Intelligence"])


def _to_analysis_out(record: AIAnalysis, cached: bool) -> AIAnalysisOut:
    return AIAnalysisOut(
        id=record.id,
        resume_id=record.resume_id,
        job_id=record.job_id,
        compatibility_score=record.compatibility_score,
        skills_score=record.skills_score,
        experience_score=record.experience_score,
        relevance_score=record.relevance_score,
        matching_skills=record.matching_skills or [],
        missing_skills=record.missing_skills or [],
        suggestions=record.suggestions or [],
        bullet_rewrites=record.bullet_rewrites or [],
        interview_questions=record.interview_questions or [],
        cover_note_draft=record.cover_note_draft or "",
        provider_used=record.provider_used,
        cached=cached,
        created_at=record.created_at,
    )


@router.post(
    "/analyze",
    response_model=AIAnalysisOut,
    dependencies=[rate_limit("ai_analyze", max_requests=20, window_seconds=60)],
)
def analyze_resume_for_job(
    payload: AnalyzeRequest,
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    resume = db.query(Resume).filter(Resume.id == payload.resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if resume.candidate_id != current_candidate.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only analyze your own resumes.")

    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if not job.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This job posting is no longer active.")

    cache_key = compute_analysis_cache_key(resume.file_hash, job.content_hash)
    existing = db.query(AIAnalysis).filter(AIAnalysis.cache_key == cache_key).first()

    if existing and not payload.force_refresh:
        return _to_analysis_out(existing, cached=True)

    result = analyze_resume_against_job(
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
        use_llm=True,
    )

    if existing:
        existing.compatibility_score = result["compatibility_score"]
        existing.skills_score = result["skills_score"]
        existing.experience_score = result["experience_score"]
        existing.relevance_score = result["relevance_score"]
        existing.matching_skills = result["matching_skills"]
        existing.missing_skills = result["missing_skills"]
        existing.suggestions = result["suggestions"]
        existing.bullet_rewrites = result["bullet_rewrites"]
        existing.interview_questions = result["interview_questions"]
        existing.cover_note_draft = result["cover_note_draft"]
        existing.provider_used = result["provider_used"]
        db.commit()
        db.refresh(existing)
        return _to_analysis_out(existing, cached=False)

    analysis = AIAnalysis(
        resume_id=resume.id,
        job_id=job.id,
        cache_key=cache_key,
        compatibility_score=result["compatibility_score"],
        skills_score=result["skills_score"],
        experience_score=result["experience_score"],
        relevance_score=result["relevance_score"],
        matching_skills=result["matching_skills"],
        missing_skills=result["missing_skills"],
        suggestions=result["suggestions"],
        bullet_rewrites=result["bullet_rewrites"],
        interview_questions=result["interview_questions"],
        cover_note_draft=result["cover_note_draft"],
        provider_used=result["provider_used"],
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return _to_analysis_out(analysis, cached=False)


@router.get("/recommendations/{resume_id}", response_model=List[JobRecommendationOut])
def recommend_jobs_for_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if resume.candidate_id != current_candidate.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    active_jobs = db.query(Job).filter(Job.is_active.is_(True)).all()
    applied_ids = {
        r[0]
        for r in db.query(Application.job_id).filter(Application.candidate_id == current_candidate.id).all()
    }

    recs: List[JobRecommendationOut] = []
    for job in active_jobs:
        # Use zero-cost local NLP scoring for fast ranking across all jobs
        result = analyze_resume_against_job(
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
        job_out = JobOut(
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
            applicant_count=0,
            has_applied=job.id in applied_ids,
        )
        recs.append(
            JobRecommendationOut(
                job=job_out,
                compatibility_score=result["compatibility_score"],
                matching_skills=result["matching_skills"],
                missing_skills=result["missing_skills"],
            )
        )

    recs.sort(key=lambda r: r.compatibility_score, reverse=True)
    return recs

