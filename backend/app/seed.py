from sqlalchemy.orm import Session

from .auth import hash_password
from .models import Job, User
from .services.ai_analyzer import compute_job_content_hash, parse_min_years_from_str


def seed_demo_data(db: Session) -> None:
    if db.query(User).count() > 0:
        return

    hr_user = User(
        full_name="Elena Vance (HR)",
        email="hr@talentpulse.demo",
        password_hash=hash_password("DemoPass123!"),
        role="hr",
        company="Nexora Labs",
    )
    candidate_user = User(
        full_name="Alex Rivera",
        email="candidate@talentpulse.demo",
        password_hash=hash_password("DemoPass123!"),
        role="candidate",
    )
    db.add_all([hr_user, candidate_user])
    db.flush()

    sample_jobs = [
        {
            "title": "Full-Stack Software Engineer (React & FastAPI)",
            "company": "Nexora Labs",
            "location": "Remote / Hybrid",
            "experience_required": "1-3 years",
            "required_skills": ["Python", "FastAPI", "React", "TypeScript", "SQL", "Docker", "Git"],
            "description": (
                "We are looking for a Full-Stack Software Engineer to build scalable web applications and AI-assisted "
                "developer tools. You will design REST APIs with FastAPI and Python, build responsive UIs in React and "
                "TypeScript, manage relational schemas in PostgreSQL/SQLite, and ship containerized services with Docker."
            ),
        },
        {
            "title": "Junior AI / ML Engineer",
            "company": "Nexora Labs",
            "location": "Bengaluru / Remote",
            "experience_required": "0-2 years",
            "required_skills": ["Python", "Machine Learning", "NLP", "LLMs", "Pytest", "REST APIs"],
            "description": (
                "Join our Applied AI team to develop document intelligence pipelines, semantic search, and LLM evaluation "
                "harnesses. Ideal candidates have hands-on projects in Python, NLP, or Machine Learning, write clean tested "
                "APIs, and care deeply about grounding and latency."
            ),
        },
        {
            "title": "Backend Platform Engineer",
            "company": "CloudScale Systems",
            "location": "San Francisco, CA (Hybrid)",
            "experience_required": "3-5 years",
            "required_skills": ["Python", "Go", "PostgreSQL", "Redis", "Docker", "Kubernetes", "CI/CD"],
            "description": (
                "Own high-throughput microservices, distributed caching, and automated deployment pipelines. You will "
                "collaborate with product teams to improve API reliability, database performance, and observability."
            ),
        },
    ]

    for item in sample_jobs:
        job = Job(
            hr_id=hr_user.id,
            title=item["title"],
            company=item["company"],
            location=item["location"],
            experience_required=item["experience_required"],
            min_years=parse_min_years_from_str(item["experience_required"]),
            required_skills=item["required_skills"],
            description=item["description"],
            is_active=True,
            content_hash=compute_job_content_hash(
                item["title"], item["required_skills"], item["experience_required"], item["description"]
            ),
        )
        db.add(job)

    db.commit()

