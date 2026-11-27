import hashlib
import io
import re
from datetime import datetime
from typing import Dict, List, Tuple
from pypdf import PdfReader

# Canonical skill -> list of aliases/patterns
SKILL_CATALOG: Dict[str, List[str]] = {
    "Python": ["python", "py"],
    "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript", "ts"],
    "Java": ["java"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "Go": ["golang", "go"],
    "Rust": ["rust"],
    "SQL": ["sql"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "React": ["react", "reactjs", "react.js"],
    "Next.js": ["next.js", "nextjs"],
    "Vue.js": ["vue", "vuejs", "vue.js"],
    "Angular": ["angular", "angularjs"],
    "Node.js": ["node.js", "nodejs", "node"],
    "Express.js": ["express", "express.js", "expressjs"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Spring Boot": ["spring boot", "springboot", "spring"],
    "Tailwind CSS": ["tailwind", "tailwindcss", "tailwind css"],
    "REST APIs": ["rest api", "rest apis", "restful", "rest"],
    "GraphQL": ["graphql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "SQLite": ["sqlite", "sqlite3"],
    "Docker": ["docker", "dockerfile"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Azure": ["azure", "microsoft azure"],
    "Git": ["git", "github", "gitlab"],
    "CI/CD": ["ci/cd", "cicd", "github actions", "jenkins"],
    "Linux": ["linux", "ubuntu", "bash"],
    "Machine Learning": ["machine learning", "ml", "scikit-learn", "sklearn"],
    "Deep Learning": ["deep learning", "dl", "pytorch", "tensorflow", "keras"],
    "NLP": ["nlp", "natural language processing", "spacy", "nltk", "hugging face", "huggingface"],
    "LLMs": ["llm", "llms", "large language models", "langchain", "rag", "openai", "gemini"],
    "Data Analysis": ["data analysis", "pandas", "numpy", "matplotlib", "seaborn", "power bi", "tableau"],
    "Pytest": ["pytest", "unit testing", "unittest"],
    "Jest": ["jest", "vitest", "testing library"],
    "Playwright": ["playwright", "cypress", "selenium"],
    "Microservices": ["microservices", "microservice"],
    "System Design": ["system design", "distributed systems"],
    "Agile": ["agile", "scrum", "kanban", "jira"],
    "Figma": ["figma", "ui/ux"],
}

# Build reverse lookup for fast normalization
ALIAS_TO_CANONICAL: Dict[str, str] = {}
for canonical, aliases in SKILL_CATALOG.items():
    ALIAS_TO_CANONICAL[canonical.lower()] = canonical
    for alias in aliases:
        ALIAS_TO_CANONICAL[alias.lower()] = canonical

SECTION_PATTERNS = {
    "skills": re.compile(
        r"^(?:technical\s+skills|core\s+competencies|skills|technologies|tech\s+stack)\b[:\s]*$",
        re.IGNORECASE,
    ),
    "experience": re.compile(
        r"^(?:work\s+experience|professional\s+experience|experience|employment\s+history|internships?)\b[:\s]*$",
        re.IGNORECASE,
    ),
    "education": re.compile(
        r"^(?:education|academic\s+background|qualifications?|certifications?\s*&\s*education)\b[:\s]*$",
        re.IGNORECASE,
    ),
    "projects": re.compile(
        r"^(?:projects|personal\s+projects|key\s+projects|academic\s+projects|selected\s+projects)\b[:\s]*$",
        re.IGNORECASE,
    ),
    "other": re.compile(
        r"^(?:summary|profile|objective|certifications?|awards?|achievements?|publications?|interests?)\b[:\s]*$",
        re.IGNORECASE,
    ),
}


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_skill(skill: str) -> str:
    cleaned = skill.strip()
    return ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


def extract_skills_from_text(text: str) -> List[str]:
    lowered = text.lower()
    found: List[str] = []
    seen = set()

    for canonical, aliases in SKILL_CATALOG.items():
        for alias in aliases:
            # Skip ultra-short ambiguous aliases like "go" or "py" unless exact capitalized or unambiguous
            if alias in ("go", "py", "js", "ts", "ml", "dl"):
                pattern = r"(?<![A-Za-z0-9_])" + re.escape(alias) + r"(?![A-Za-z0-9_])"
                flags = 0 if alias == "go" else re.IGNORECASE
                target = text if alias == "go" else lowered
            elif canonical == "C++":
                pattern = r"(?<![A-Za-z0-9_])c\+\+(?![A-Za-z0-9_])"
                flags = re.IGNORECASE
                target = lowered
            elif canonical == "C#":
                pattern = r"(?<![A-Za-z0-9_])c#(?![A-Za-z0-9_])"
                flags = re.IGNORECASE
                target = lowered
            else:
                pattern = r"(?<![A-Za-z0-9_])" + re.escape(alias) + r"(?![A-Za-z0-9_])"
                flags = re.IGNORECASE
                target = lowered

            if re.search(pattern, target, flags=flags):
                if canonical not in seen:
                    seen.add(canonical)
                    found.append(canonical)
                break

    return found


def estimate_years_experience(text: str) -> float:
    # 1. Explicit mentions like "3+ years of experience" or "4 years experience"
    explicit_matches = re.findall(
        r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)?",
        text,
        flags=re.IGNORECASE,
    )
    explicit_years = [float(m) for m in explicit_matches if float(m) <= 40]

    # 2. Date ranges like "2021 - 2024" or "2022 - Present"
    current_year = datetime.now().year
    range_matches = re.findall(
        r"\b(20\d{2}|199\d)\s*[-–—to]+\s*(20\d{2}|present|current|now)\b",
        text,
        flags=re.IGNORECASE,
    )
    total_range_years = 0.0
    for start_str, end_str in range_matches:
        start_y = int(start_str)
        end_y = current_year if end_str.lower() in ("present", "current", "now") else int(end_str)
        if 1990 <= start_y <= end_y <= current_year + 1:
            total_range_years += max(0.5, float(end_y - start_y))

    best = max(explicit_years + [total_range_years, 0.0])
    return round(min(best, 40.0), 1)


def _split_sections(text: str) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {
        "skills": [],
        "experience": [],
        "education": [],
        "projects": [],
        "other": [],
    }
    current_section = "other"

    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue

        cleaned_header = line.strip(":-•●▪* ").strip()
        matched_section = None
        if len(cleaned_header) <= 45:
            for sec_name, pattern in SECTION_PATTERNS.items():
                if pattern.match(cleaned_header):
                    matched_section = sec_name
                    break

        if matched_section:
            current_section = matched_section
            continue

        sections[current_section].append(line)

    return sections


def _group_entries(lines: List[str], max_items: int = 8) -> List[str]:
    if not lines:
        return []
    entries: List[str] = []
    buffer = ""
    for line in lines:
        is_bullet = line.startswith(("•", "-", "*", "▪", "●"))
        if is_bullet and buffer:
            entries.append(buffer.strip())
            buffer = line.lstrip("•-*▪● ").strip()
        elif not is_bullet and len(line) < 90 and buffer and len(buffer) > 80:
            entries.append(buffer.strip())
            buffer = line
        else:
            clean_line = line.lstrip("•-*▪● ").strip()
            buffer = f"{buffer} {clean_line}".strip() if buffer else clean_line
    if buffer:
        entries.append(buffer.strip())
    return [e for e in entries if len(e) > 8][:max_items]


def parse_pdf_resume(pdf_bytes: bytes) -> Tuple[str, Dict]:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError(f"Could not read PDF file: {exc}") from exc

    pages_text: List[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        if extracted.strip():
            pages_text.append(extracted)

    raw_text = "\n".join(pages_text).strip()
    if len(raw_text) < 30:
        raise ValueError(
            "PDF contains too little extractable text. Please upload a text-based PDF (not a scanned image)."
        )

    sections = _split_sections(raw_text)
    skills = extract_skills_from_text(raw_text)

    # Also parse comma/pipe-separated tokens inside explicit Skills section
    for line in sections["skills"]:
        tokens = re.split(r"[,|•/]+", re.sub(r"^[A-Za-z\s]+:\s*", "", line))
        for tok in tokens:
            t = tok.strip()
            if 2 <= len(t) <= 30:
                norm = normalize_skill(t)
                if norm not in skills and norm in ALIAS_TO_CANONICAL.values():
                    skills.append(norm)

    experience = _group_entries(sections["experience"], max_items=10)
    education = _group_entries(sections["education"], max_items=6)
    projects = _group_entries(sections["projects"], max_items=8)
    years_exp = estimate_years_experience(raw_text)

    parsed = {
        "skills": skills,
        "experience": experience,
        "education": education,
        "projects": projects,
        "estimated_years_experience": years_exp,
    }
    return raw_text, parsed

