import hashlib
import json
import re
from typing import Any, Dict, List, Optional
import httpx

from ..config import get_settings
from .pdf_parser import extract_skills_from_text, normalize_skill

settings = get_settings()

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "will", "your",
    "you", "are", "our", "all", "can", "into", "about", "work", "team", "role",
    "experience", "skills", "required", "preferred", "using", "build", "building",
    "years", "year", "strong", "good", "ability", "knowledge", "working",
}


def compute_job_content_hash(title: str, required_skills: List[str], experience_required: str, description: str) -> str:
    payload = json.dumps(
        {
            "title": title.strip().lower(),
            "skills": sorted([s.strip().lower() for s in required_skills]),
            "exp": experience_required.strip().lower(),
            "desc": description.strip(),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_analysis_cache_key(resume_hash: str, job_content_hash: str) -> str:
    return hashlib.sha256(f"{resume_hash}:{job_content_hash}".encode("utf-8")).hexdigest()


def parse_min_years_from_str(exp_str: str) -> float:
    nums = re.findall(r"(\d+(?:\.\d+)?)", exp_str)
    if not nums:
        return 0.0
    return float(nums[0])


def _tokenize_keywords(text: str) -> set:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text.lower())
    return {t for t in tokens if t not in STOPWORDS}


def _local_grounded_analysis(
    resume_text: str,
    resume_skills: List[str],
    resume_experience: List[str],
    resume_projects: List[str],
    resume_years: float,
    job_title: str,
    job_company: str,
    job_required_skills: List[str],
    job_min_years: float,
    job_description: str,
) -> Dict[str, Any]:
    # Normalize both candidate and job skills
    cand_skills_norm = {normalize_skill(s).lower(): normalize_skill(s) for s in resume_skills}
    for s in extract_skills_from_text(resume_text):
        cand_skills_norm.setdefault(s.lower(), s)

    matching_skills: List[str] = []
    missing_skills: List[str] = []
    lower_resume = resume_text.lower()

    for req in job_required_skills:
        norm_req = normalize_skill(req)
        req_key = norm_req.lower()
        if req_key in cand_skills_norm or re.search(r"(?<![a-z0-9_])" + re.escape(req.lower()) + r"(?![a-z0-9_])", lower_resume):
            matching_skills.append(norm_req)
        else:
            missing_skills.append(norm_req)

    # 1. Skills score (0-100)
    total_req = max(len(job_required_skills), 1)
    skills_score = round((len(matching_skills) / total_req) * 100)

    # 2. Experience score (0-100)
    if job_min_years <= 0:
        experience_score = 90 if resume_years >= 0 else 80
    elif resume_years >= job_min_years:
        experience_score = 100
    elif resume_years > 0:
        experience_score = max(35, round((resume_years / job_min_years) * 100))
    else:
        experience_score = 45 if resume_experience or resume_projects else 25

    # 3. Domain & project keyword relevance (0-100)
    jd_tokens = _tokenize_keywords(f"{job_title} {job_description}")
    resume_tokens = _tokenize_keywords(resume_text)
    overlap = jd_tokens & resume_tokens
    relevance_score = min(100, round((len(overlap) / max(min(len(jd_tokens), 25), 1)) * 100))

    compatibility_score = round(0.55 * skills_score + 0.25 * experience_score + 0.20 * relevance_score)
    compatibility_score = max(0, min(100, compatibility_score))

    # Evidence-grounded suggestions (strictly citing actual resume content)
    suggestions: List[str] = []
    evidence_items = resume_experience + resume_projects

    if matching_skills:
        suggestions.append(
            f"Highlight your verified {', '.join(matching_skills[:4])} experience prominently in your top summary so recruiters scanning for {job_title} see it immediately."
        )

    if missing_skills:
        suggestions.append(
            f"Address the missing job requirements ({', '.join(missing_skills[:5])}) only if you have genuine exposure to them; otherwise, consider building a small proof-of-work project before applying."
        )

    if evidence_items:
        sample_item = evidence_items[0][:110].rstrip(".")
        suggestions.append(
            f"Quantify impact in your existing entry (\"{sample_item}...\") with concrete metrics such as latency reduction, test coverage, or user scale."
        )
    else:
        suggestions.append(
            "Add structured Experience or Projects headings with bullet points describing the tools you used and measurable outcomes."
        )

    if job_min_years > resume_years:
        suggestions.append(
            f"The role asks for {job_min_years:g}+ years while your resume reflects ~{resume_years:g} years. Emphasize end-to-end ownership and complexity of your existing projects to bridge the gap."
        )

    # Grounded bullet rewrites from actual resume lines
    bullet_rewrites: List[Dict[str, str]] = []
    for item in evidence_items[:2]:
        trimmed = item[:140].strip()
        matched_in_item = [s for s in matching_skills if s.lower() in item.lower()]
        tech_hint = f" using {', '.join(matched_in_item)}" if matched_in_item else ""
        bullet_rewrites.append(
            {
                "original_context": trimmed,
                "suggested_rewrite": f"Architected and delivered {trimmed[0].lower() + trimmed[1:] if len(trimmed) > 1 else trimmed}{tech_hint}, aligning deliverables with {job_title} engineering standards and measurable reliability.",
                "rationale": "Reframes your existing work with action-oriented impact language without adding unverified skills.",
            }
        )

    # Tailored interview prep questions
    interview_questions: List[str] = []
    if resume_projects:
        proj_snippet = resume_projects[0][:85]
        interview_questions.append(
            f"Walk me through the architecture and trade-offs in your project: \"{proj_snippet}...\"."
        )
    if matching_skills:
        interview_questions.append(
            f"How have you applied {matching_skills[0]} in production or project work, and what performance or debugging challenges did you solve?"
        )
    if missing_skills:
        interview_questions.append(
            f"This role requires {missing_skills[0]}. Based on your background, how would you ramp up on it and how does it compare to tools you already use?"
        )
    interview_questions.append(
        f"What attracted you to the {job_title} role at {job_company}, and which of your past experiences best prepares you for it?"
    )

    # Grounded cover note draft
    top_skills_str = ", ".join(matching_skills[:4]) if matching_skills else ", ".join(resume_skills[:3]) or "software development"
    cover_note_draft = (
        f"I am excited to apply for the {job_title} position at {job_company}. "
        f"My background includes hands-on experience with {top_skills_str}"
        + (f", demonstrated in work such as \"{evidence_items[0][:90]}...\"." if evidence_items else ".")
        + f" I look forward to contributing these skills to your team."
    )

    return {
        "compatibility_score": compatibility_score,
        "skills_score": skills_score,
        "experience_score": experience_score,
        "relevance_score": relevance_score,
        "matching_skills": matching_skills,
        "missing_skills": missing_skills,
        "suggestions": suggestions,
        "bullet_rewrites": bullet_rewrites,
        "interview_questions": interview_questions,
        "cover_note_draft": cover_note_draft,
        "provider_used": "local-nlp",
    }


def _call_optional_llm(
    resume_text: str,
    job_title: str,
    job_company: str,
    job_required_skills: List[str],
    job_experience_required: str,
    job_description: str,
    baseline: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    provider = (settings.LLM_PROVIDER or "none").lower().strip()
    api_key = (settings.LLM_API_KEY or "").strip()
    if provider == "none" or not api_key:
        return None

    prompt = (
        "You are an honest, grounded career coach and technical recruiter. "
        "Analyze the candidate's resume against the job description.\n"
        "CRITICAL RULE: Base ALL suggestions, bullet rewrites, and cover note strictly on facts, projects, and experience explicitly present in the RESUME TEXT. "
        "NEVER invent jobs, degrees, metrics, or skills the candidate does not have.\n\n"
        f"JOB: {job_title} at {job_company} (Experience: {job_experience_required})\n"
        f"REQUIRED SKILLS: {', '.join(job_required_skills)}\n"
        f"JOB DESCRIPTION:\n{job_description[:2000]}\n\n"
        f"RESUME TEXT:\n{resume_text[:3500]}\n\n"
        "Return ONLY valid JSON with these exact keys:\n"
        '{"suggestions": ["..."], "bullet_rewrites": [{"original_context": "...", "suggested_rewrite": "...", "rationale": "..."}], '
        '"interview_questions": ["..."], "cover_note_draft": "..."}'
    )

    try:
        if provider == "groq":
            model = settings.LLM_MODEL or "llama-3.3-70b-versatile"
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
        elif provider == "gemini":
            model = settings.LLM_MODEL or "gemini-2.0-flash"
            resp = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            content = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        else:
            return None

        parsed = json.loads(content)
        enriched = dict(baseline)
        if isinstance(parsed.get("suggestions"), list) and parsed["suggestions"]:
            enriched["suggestions"] = [str(x) for x in parsed["suggestions"][:5]]
        if isinstance(parsed.get("bullet_rewrites"), list) and parsed["bullet_rewrites"]:
            enriched["bullet_rewrites"] = [
                {
                    "original_context": str(b.get("original_context", "")),
                    "suggested_rewrite": str(b.get("suggested_rewrite", "")),
                    "rationale": str(b.get("rationale", "")),
                }
                for b in parsed["bullet_rewrites"][:3]
                if b.get("suggested_rewrite")
            ]
        if isinstance(parsed.get("interview_questions"), list) and parsed["interview_questions"]:
            enriched["interview_questions"] = [str(x) for x in parsed["interview_questions"][:5]]
        if isinstance(parsed.get("cover_note_draft"), str) and parsed["cover_note_draft"].strip():
            enriched["cover_note_draft"] = parsed["cover_note_draft"].strip()
        enriched["provider_used"] = provider
        return enriched
    except Exception:
        return None


def analyze_resume_against_job(
    resume_text: str,
    resume_skills: List[str],
    resume_experience: List[str],
    resume_projects: List[str],
    resume_years: float,
    job_title: str,
    job_company: str,
    job_required_skills: List[str],
    job_min_years: float,
    job_experience_required: str,
    job_description: str,
    use_llm: bool = True,
) -> Dict[str, Any]:
    baseline = _local_grounded_analysis(
        resume_text=resume_text,
        resume_skills=resume_skills,
        resume_experience=resume_experience,
        resume_projects=resume_projects,
        resume_years=resume_years,
        job_title=job_title,
        job_company=job_company,
        job_required_skills=job_required_skills,
        job_min_years=job_min_years,
        job_description=job_description,
    )
    if use_llm:
        llm_result = _call_optional_llm(
            resume_text=resume_text,
            job_title=job_title,
            job_company=job_company,
            job_required_skills=job_required_skills,
            job_experience_required=job_experience_required,
            job_description=job_description,
            baseline=baseline,
        )
        if llm_result:
            return llm_result
    return baseline

