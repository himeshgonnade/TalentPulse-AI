# TalentPulse AI — Job Management & Resume Intelligence Platform

A full-stack, zero-cost, AI-powered mini job portal built with **FastAPI**, **SQLite**, and **React + TypeScript + Tailwind CSS**.

---

## Core Features

1. **Authentication & Role-Based Access Control (RBAC)**
   - JWT-based registration and login with `bcrypt` password hashing.
   - Two roles: **Candidate** and **HR**.
   - Strict route-level and ownership-level authorization (e.g. only HR can create/edit/deactivate their own jobs and update applicant statuses; only Candidates can upload resumes and apply).
2. **Job Management (HR)**
   - Create, edit, deactivate, and reactivate job postings (`title`, `company`, `location`, `experience_required`, `required_skills`, `description`).
   - View all applicants for each job, **automatically ranked by AI Compatibility Score**.
   - Download candidate PDF resumes and update application statuses with HR notes.
3. **Resume Intelligence (Candidate)**
   - Upload PDF resumes (validated by extension, `%PDF` magic bytes, and size limit).
   - Automatic extraction of **Skills**, **Experience**, **Education**, **Projects**, and **Estimated Years of Experience** using `pypdf` + canonical skill normalization.
   - Select any active job and run AI compatibility analysis:
     - **Overall Compatibility Score (0–100)** with sub-scores: Skills Match (55%), Experience Fit (25%), Domain & Project Relevance (20%).
     - **Matching Skills** & **Missing Skills**.
     - **Evidence-Grounded Improvement Suggestions** strictly referencing the candidate's actual resume entries (never fabricating experience).
4. **Job Applications & Tracking**
   - Apply directly using an uploaded PDF resume and optional cover note.
   - Duplicate application prevention enforced at both API and database (`UniqueConstraint(job_id, candidate_id)`) levels.
   - Full **Application Status Timeline** (`Applied` → `Under Review` → `Shortlisted` → `Interview` → `Offered` / `Rejected`) with HR feedback.

## Innovative Features Implemented

- **Hybrid Zero-Cost AI Engine + SHA-256 Analysis Caching**:
  - Works **100% offline at \$0 cost** out of the box using a deterministic NLP & skill-alias scoring engine.
  - Optionally connects to **free-tier cloud LLMs** (Groq `llama-3.3-70b-versatile` or Google Gemini `gemini-2.0-flash`) via `.env` with strict JSON grounding prompts and automatic fallback.
  - Analyses are cached in SQLite using `sha256(resume_file_hash + ":" + job_content_hash)` so repeated analyses consume **0 API calls**.
- **Grounded Resume Bullet Rewriter**: Reframes the candidate's *actual* experience/project lines into impact-oriented phrasing aligned with the target job without inventing metrics or skills.
- **Tailored Interview Prep & Honest Cover Note Draft**: Generates role-specific interview questions based on the candidate's real projects and missing skills, plus a copyable 3-sentence cover note.
- **Smart Job Recommendations**: Automatically scores and displays an AI Fit badge on every open job posting for candidates.

---

## Architecture & Tech Stack

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| **Backend API** | Python 3.13, FastAPI, Pydantic v2 | Fast async-ready API, automatic OpenAPI docs (`/docs`), strict schema validation |
| **Database** | SQLite + SQLAlchemy 2.0 | Zero infrastructure cost, single-file persistence, easy migration to PostgreSQL |
| **Auth & Security** | PyJWT + `bcrypt` | Stateless JWT tokens, salted password hashing, RBAC dependencies |
| **PDF & AI** | `pypdf` + Local NLP Engine (+ optional Groq/Gemini) | Reliable text extraction and \$0 default inference with optional free-tier LLM enrichment |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS v4, Lucide Icons | Responsive, fast SPA with clean Candidate and HR workflows |
| **Testing** | `pytest` + FastAPI `TestClient` | End-to-end integration tests with isolated temporary SQLite DB |

---

## Database Schema

- **`users`**: `id`, `full_name`, `email` (unique), `password_hash`, `role` (`candidate` | `hr`), `company`, `created_at`
- **`jobs`**: `id`, `hr_id` (FK → `users.id`), `title`, `company`, `location`, `experience_required`, `min_years`, `required_skills` (JSON), `description`, `is_active`, `content_hash`, `created_at`, `updated_at`
- **`resumes`**: `id`, `candidate_id` (FK → `users.id`), `filename`, `stored_path`, `file_hash`, `raw_text`, `extracted_skills` (JSON), `extracted_experience` (JSON), `extracted_education` (JSON), `extracted_projects` (JSON), `estimated_years_experience`, `created_at`
- **`applications`**: `id`, `job_id` (FK → `jobs.id`), `candidate_id` (FK → `users.id`), `resume_id` (FK → `resumes.id`), `status`, `cover_note`, `hr_notes`, `compatibility_score`, `created_at`, `updated_at` — `UniqueConstraint(job_id, candidate_id)`
- **`application_status_history`**: `id`, `application_id` (FK → `applications.id`), `status`, `note`, `changed_by_id` (FK → `users.id`), `changed_at`
- **`ai_analyses`**: `id`, `resume_id`, `job_id`, `cache_key` (unique), `compatibility_score`, `skills_score`, `experience_score`, `relevance_score`, `matching_skills`, `missing_skills`, `suggestions`, `bullet_rewrites`, `interview_questions`, `cover_note_draft`, `provider_used`, `created_at`

---

## API Documentation

Interactive Swagger UI is available at `http://127.0.0.1:8000/docs` when the backend is running.

| Method | Endpoint | Role | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Register as `candidate` or `hr` |
| `POST` | `/api/auth/login` | Public | Authenticate and receive JWT |
| `GET` | `/api/auth/me` | Any Auth | Get current user profile |
| `GET` | `/api/jobs` | Public/Auth | List active jobs (with search `q`, `location`) |
| `GET` | `/api/jobs/my` | HR | List HR's own jobs with applicant counts |
| `POST` | `/api/jobs` | HR | Create a new job posting |
| `PATCH` | `/api/jobs/{job_id}` | HR (Owner) | Edit job details |
| `PATCH` | `/api/jobs/{job_id}/deactivate` | HR (Owner) | Deactivate a job posting |
| `PATCH` | `/api/jobs/{job_id}/activate` | HR (Owner) | Reactivate a job posting |
| `POST` | `/api/resumes` | Candidate | Upload & parse a PDF resume |
| `GET` | `/api/resumes` | Candidate | List candidate's uploaded resumes |
| `DELETE` | `/api/resumes/{resume_id}` | Candidate | Delete an unused resume |
| `POST` | `/api/ai/analyze` | Candidate | Analyze resume vs. job (cached by content hash) |
| `GET` | `/api/ai/recommendations/{resume_id}` | Candidate | Rank all active jobs for a resume |
| `POST` | `/api/applications` | Candidate | Apply to a job (prevents duplicates) |
| `GET` | `/api/applications/my` | Candidate | Track own applications & status history |
| `GET` | `/api/applications/job/{job_id}` | HR (Owner) | View AI-ranked applicants for a job |
| `PATCH` | `/api/applications/{id}/status` | HR (Owner) | Update application status & HR notes |
| `GET` | `/api/applications/{id}/resume/download` | Owner/HR | Download applicant's PDF resume |

---

## AI Services & Estimated Running Cost

- **Default Mode (`LLM_PROVIDER=none`)**: Uses the built-in deterministic NLP + skill taxonomy engine (`local-nlp`). **Estimated cost: \$0.00 / month** (0 external API calls).
- **Optional Free-Tier Cloud LLM (`LLM_PROVIDER=groq` or `gemini`)**:
  - Groq free tier (`llama-3.3-70b-versatile`) or Google Gemini free tier (`gemini-2.0-flash`): **\$0.00 / month** within free-tier rate limits.
  - Combined with SHA-256 result caching (`ai_analyses`), repeat views of the same resume + job pair make **zero** LLM requests.

---

## Assumptions & Design Decisions

1. **Text-Based PDFs**: Resumes are expected to be standard text-based PDFs (not scanned images requiring OCR) to avoid heavy native OCR dependencies.
2. **Zero-Config Demo**: On first startup, the backend seeds one HR account (`hr@talentpulse.demo` / `DemoPass123!`), one Candidate account (`candidate@talentpulse.demo` / `DemoPass123!`), and 3 sample job postings so reviewers can test immediately.
3. **Single-File SQLite**: SQLite is used by default for zero-cost local setup; switching `DATABASE_URL` in `.env` allows deploying to PostgreSQL without code changes.
4. **Strict Grounding**: All AI suggestions and bullet rewrites are constrained to only reference skills, projects, and experience present in the uploaded resume.

---

## Setup & Run Instructions

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env if you want to set a custom JWT_SECRET_KEY or optional LLM_API_KEY
```

### 2. Backend Setup (FastAPI)
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### 4. Run Automated Tests
```bash
cd backend
.venv\Scripts\python -m pytest -v
```

