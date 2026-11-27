import os
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure isolated test environment before importing app
_tmp_dir = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(Path(_tmp_dir) / "uploads")
os.environ["LLM_PROVIDER"] = "none"

from app.config import Settings  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.security import rate_limiter  # noqa: E402

engine = create_engine(os.environ["DATABASE_URL"], connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    rate_limiter.reset()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def _build_minimal_pdf(text_lines: list[str]) -> bytes:
    """Create a valid minimal single-page PDF with extractable text."""
    escaped = []
    for i, line in enumerate(text_lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        dy = -14 if i > 0 else 0
        escaped.append(f"0 {dy} Td ({safe}) Tj")
    stream_body = "BT /F1 11 Tf 40 760 Td " + " ".join(escaped) + " ET"
    stream_bytes = stream_body.encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1") + stream_bytes + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(pdf)


def test_end_to_end_job_portal_workflow():
    client = TestClient(app)

    # 1. Register HR and Candidate
    hr_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Sarah HR",
            "email": "sarah@nexora.io",
            "password": "Password123!",
            "role": "hr",
            "company": "Nexora",
        },
    )
    assert hr_res.status_code == 201
    hr_token = hr_res.json()["access_token"]
    hr_headers = {"Authorization": f"Bearer {hr_token}"}

    cand_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alex Dev",
            "email": "alex@dev.io",
            "password": "Password123!",
            "role": "candidate",
        },
    )
    assert cand_res.status_code == 201
    cand_token = cand_res.json()["access_token"]
    cand_headers = {"Authorization": f"Bearer {cand_token}"}

    # Duplicate email returns 409
    dup_reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alex Dup",
            "email": "alex@dev.io",
            "password": "Password123!",
            "role": "candidate",
        },
    )
    assert dup_reg.status_code == 409

    # 2. RBAC: Candidate cannot create a job
    forbidden_job = client.post(
        "/api/jobs",
        headers=cand_headers,
        json={
            "title": "Unauthorized Job",
            "company": "Test",
            "location": "Remote",
            "experience_required": "1 year",
            "required_skills": ["Python"],
            "description": "This should fail due to candidate role.",
        },
    )
    assert forbidden_job.status_code == 403

    # 3. HR creates, edits, deactivates, and reactivates a job
    job_res = client.post(
        "/api/jobs",
        headers=hr_headers,
        json={
            "title": "Backend Python Engineer",
            "company": "Nexora",
            "location": "Remote",
            "experience_required": "2-4 years",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "description": "Build scalable REST APIs using FastAPI, Python, PostgreSQL, and Docker containers.",
        },
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    edit_res = client.patch(
        f"/api/jobs/{job_id}",
        headers=hr_headers,
        json={"location": "Remote / Hybrid"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["location"] == "Remote / Hybrid"

    # 4. Candidate uploads PDF resume (reject non-PDF first)
    bad_upload = client.post(
        "/api/resumes",
        headers=cand_headers,
        files={"file": ("resume.txt", b"plain text", "text/plain")},
    )
    assert bad_upload.status_code == 400

    pdf_bytes = _build_minimal_pdf([
        "Alex Dev",
        "Skills",
        "Python, FastAPI, React, Docker, SQL, Git",
        "Experience",
        "- Software Engineer at Acme (2022 - 2025): Built FastAPI services and Docker pipelines.",
        "Projects",
        "- Resume Matcher: Created an NLP pipeline in Python for document parsing.",
        "Education",
        "- B.S. Computer Science, State University (2022)",
    ])
    upload_res = client.post(
        "/api/resumes",
        headers=cand_headers,
        files={"file": ("alex_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_res.status_code == 201
    resume_data = upload_res.json()
    resume_id = resume_data["id"]
    assert "Python" in resume_data["extracted_skills"]
    assert "FastAPI" in resume_data["extracted_skills"]
    assert "Docker" in resume_data["extracted_skills"]
    assert resume_data["estimated_years_experience"] >= 2.0

    # 5. AI Resume Analysis + Cache verification
    ai_res = client.post(
        "/api/ai/analyze",
        headers=cand_headers,
        json={"resume_id": resume_id, "job_id": job_id},
    )
    assert ai_res.status_code == 200
    ai_data = ai_res.json()
    assert ai_data["cached"] is False
    assert ai_data["compatibility_score"] >= 60
    assert "Python" in ai_data["matching_skills"]
    assert "PostgreSQL" in ai_data["missing_skills"]
    assert len(ai_data["suggestions"]) >= 1

    # Second call hits cache
    ai_cached = client.post(
        "/api/ai/analyze",
        headers=cand_headers,
        json={"resume_id": resume_id, "job_id": job_id},
    )
    assert ai_cached.status_code == 200
    assert ai_cached.json()["cached"] is True

    # 6. Candidate applies & duplicate application is prevented
    apply_res = client.post(
        "/api/applications",
        headers=cand_headers,
        json={"job_id": job_id, "resume_id": resume_id, "cover_note": "Excited to join Nexora!"},
    )
    assert apply_res.status_code == 201
    app_id = apply_res.json()["id"]
    assert apply_res.json()["status"] == "Applied"

    dup_apply = client.post(
        "/api/applications",
        headers=cand_headers,
        json={"job_id": job_id, "resume_id": resume_id},
    )
    assert dup_apply.status_code == 409

    # 7. HR views ranked applicants & updates status
    applicants_res = client.get(f"/api/applications/job/{job_id}", headers=hr_headers)
    assert applicants_res.status_code == 200
    assert len(applicants_res.json()) == 1
    assert applicants_res.json()[0]["candidate_name"] == "Alex Dev"

    status_res = client.patch(
        f"/api/applications/{app_id}/status",
        headers=hr_headers,
        json={"status": "Shortlisted", "hr_notes": "Strong FastAPI and Docker fit."},
    )
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "Shortlisted"
    assert len(status_res.json()["history"]) == 2

    # 8. Candidate tracks application history
    my_apps = client.get("/api/applications/my", headers=cand_headers)
    assert my_apps.status_code == 200
    assert my_apps.json()[0]["status"] == "Shortlisted"
    assert my_apps.json()[0]["hr_notes"] == "Strong FastAPI and Docker fit."

    # 9. HR deactivates job -> hidden from candidate browse & direct GET
    deact = client.patch(f"/api/jobs/{job_id}/deactivate", headers=hr_headers)
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    hidden_get = client.get(f"/api/jobs/{job_id}", headers=cand_headers)
    assert hidden_get.status_code == 404


def test_security_headers_xss_sanitization_and_rate_limiting():
    client = TestClient(app)

    # 1. Security headers on health & auth
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" in health.headers
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    # 2. Weak password rejected
    weak_pw = client.post(
        "/api/auth/register",
        json={
            "full_name": "Weak User",
            "email": "weak@example.com",
            "password": "short",
            "role": "candidate",
        },
    )
    assert weak_pw.status_code == 422

    # 3. XSS payload sanitized on register & job creation
    xss_hr = client.post(
        "/api/auth/register",
        json={
            "full_name": "<script>alert(1)</script>Jane Recruiter",
            "email": "jane@secure.io",
            "password": "StrongPass123",
            "role": "hr",
            "company": "<b>SecureCorp</b>",
        },
    )
    assert xss_hr.status_code == 201
    assert "<script>" not in xss_hr.json()["user"]["full_name"]
    assert "<b>" not in xss_hr.json()["user"]["company"]
    assert xss_hr.headers.get("cache-control") == "no-store"

    hr_headers = {"Authorization": f"Bearer {xss_hr.json()['access_token']}"}
    xss_job = client.post(
        "/api/jobs",
        headers=hr_headers,
        json={
            "title": "<img src=x onerror=alert(1)>Security Engineer",
            "company": "SecureCorp",
            "location": "Remote",
            "experience_required": "2 years",
            "required_skills": ["Python", "<script>XSS</script>FastAPI"],
            "description": "<script>steal()</script>Build secure backend APIs and monitor threats.",
        },
    )
    assert xss_job.status_code == 201
    assert "<img" not in xss_job.json()["title"]
    assert "<script>" not in xss_job.json()["description"]

    # 4. Rate limiting on login (>10 attempts/min returns 429)
    for _ in range(10):
        resp = client.post(
            "/api/auth/login",
            json={"email": "jane@secure.io", "password": "WrongPassword1"},
        )
        assert resp.status_code == 401

    limited = client.post(
        "/api/auth/login",
        json={"email": "jane@secure.io", "password": "WrongPassword1"},
    )
    assert limited.status_code == 429
    assert "retry-after" in limited.headers

    # 5. Production mode refuses missing/weak JWT secret
    prod_settings = Settings(ENVIRONMENT="production", JWT_SECRET_KEY="")
    with pytest.raises(RuntimeError):
        _ = prod_settings.effective_jwt_secret


