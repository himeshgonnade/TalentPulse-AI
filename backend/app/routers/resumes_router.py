from pathlib import Path
from typing import List
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..auth import require_candidate
from ..config import get_settings
from ..database import get_db
from ..models import Application, Resume, User
from ..schemas import ResumeOut
from ..security import rate_limit, sanitize_text
from ..services.pdf_parser import compute_sha256, parse_pdf_resume

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])
settings = get_settings()


def _serialize_resume(resume: Resume) -> ResumeOut:
    return ResumeOut(
        id=resume.id,
        candidate_id=resume.candidate_id,
        filename=resume.filename,
        extracted_skills=resume.extracted_skills or [],
        extracted_experience=resume.extracted_experience or [],
        extracted_education=resume.extracted_education or [],
        extracted_projects=resume.extracted_projects or [],
        estimated_years_experience=resume.estimated_years_experience,
        created_at=resume.created_at,
        raw_text_preview=(resume.raw_text or "")[:600],
    )


@router.post(
    "",
    response_model=ResumeOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[rate_limit("resume_upload", max_requests=15, window_seconds=60)],
)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    filename = file.filename or "resume.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF files are accepted.")

    content = await file.read()
    max_bytes = settings.MAX_RESUME_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded PDF file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Resume exceeds maximum allowed size of {settings.MAX_RESUME_SIZE_MB} MB.",
        )
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid PDF file header.")

    try:
        raw_text, parsed = parse_pdf_resume(content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    file_hash = compute_sha256(content)
    safe_name = f"{current_candidate.id}_{uuid.uuid4().hex[:12]}.pdf"
    dest_path = settings.upload_path / safe_name
    dest_path.write_bytes(content)

    resume = Resume(
        candidate_id=current_candidate.id,
        filename=sanitize_text(Path(filename).name, max_length=255) or "resume.pdf",
        stored_path=str(dest_path),
        file_hash=file_hash,
        raw_text=raw_text,
        extracted_skills=parsed["skills"],
        extracted_experience=parsed["experience"],
        extracted_education=parsed["education"],
        extracted_projects=parsed["projects"],
        estimated_years_experience=parsed["estimated_years_experience"],
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _serialize_resume(resume)


@router.get("", response_model=List[ResumeOut])
def list_my_resumes(
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    resumes = (
        db.query(Resume)
        .filter(Resume.candidate_id == current_candidate.id)
        .order_by(Resume.created_at.desc())
        .all()
    )
    return [_serialize_resume(r) for r in resumes]


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if resume.candidate_id != current_candidate.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return _serialize_resume(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_candidate: User = Depends(require_candidate),
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if resume.candidate_id != current_candidate.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    in_use = db.query(Application).filter(Application.resume_id == resume.id).first()
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a resume that is attached to an existing job application.",
        )

    try:
        Path(resume.stored_path).unlink(missing_ok=True)
    except OSError:
        pass

    db.delete(resume)
    db.commit()
    return None

