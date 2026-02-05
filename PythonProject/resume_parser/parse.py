import re
from typing import List, Optional, Tuple

from resume_parser.base import (
    Resume,
    ContactInfo,
    ExperienceEntry,
    EducationEntry,
    ProjectEntry,
    CourseEntry,
)

_SPACY = None  # lazy-loaded NLP

# Recognized spoken/natural languages
SPOKEN_LANGUAGES = {
    "english", "hindi", "tamil", "telugu", "malayalam", "kannada",
    "bengali", "marathi", "urdu", "gujarati", "punjabi",
    "french", "german", "spanish", "arabic", "russian", "japanese", "chinese",
    "italian", "portuguese", "dutch", "korean", "mandarin", "cantonese"
}

# Common job titles/roles to filter out from name
JOB_INDICATORS = {
    "engineer", "developer", "designer", "manager", "analyst", "consultant",
    "architect", "specialist", "coordinator", "administrator", "executive",
    "director", "lead", "senior", "junior", "intern", "associate", "assistant",
    "software", "data", "web", "full", "stack", "backend", "frontend", "devops",
    "ml", "ai", "cloud", "product", "project", "business", "marketing", "sales"
}


def _load_spacy():
    global _SPACY
    if _SPACY is not None:
        return _SPACY
    try:
        import spacy
        try:
            _SPACY = spacy.load("en_core_web_trf")
        except Exception:
            try:
                _SPACY = spacy.load("en_core_web_sm")
            except Exception:
                _SPACY = None
    except Exception:
        _SPACY = None
    return _SPACY


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?:(?:\+?\d{1,3}[ \-]?)?(?:\(?\d{2,5}\)?[ \-]?)?\d{6,14})")
PHONE_SIMPLE_RE = re.compile(r"\b\+?\d{7,15}\b")
URL_RE = re.compile(r"\bhttps?://[^\s)]+", re.IGNORECASE)
LINKEDIN_RE = re.compile(r"(?:linkedin\.com/in/|linkedin\.com/pub/|linkedin\.com/)[^\s)]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"(?:github\.com/)[^\s)]+", re.IGNORECASE)

# Section aliases - UPDATED with courses/certifications
SECTION_ALIASES = {
    "summary": {
        "summary", "objective", "profile", "about", "about me", "about myself",
        "career objective", "professional summary", "career summary", "overview"
    },
    "skills": {
        "skills", "technical skills", "tech skills", "technical", "key skills",
        "tools", "core competencies", "expertise", "proficiencies"
    },
    "experience": {
        "experience", "work experience", "professional experience", "employment",
        "employment history", "work history", "career history"
    },
    "education": {
        "education", "academics", "academic", "qualifications", "educational background"
    },
    "projects": {
        "projects", "selected projects", "project experience", "key projects"
    },
    "courses": {
        "courses", "certifications", "certificates", "training", "professional development",
        "licenses", "credentials", "coursework", "online courses", "certifications & licenses"
    },
    "languages": {
        "languages", "known languages", "languages known", "spoken languages", "language proficiency"
    },
    "contact": {
        "contact", "contact information", "contact details", "personal details", "personal information"
    },
}

DATE_RANGE_RE = re.compile(
    r"(?P<start>(?:\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\b|\b\d{4}\b)(?:[/\-]\d{4})?)"
    r"\s*(?:–|-|to|—)\s*"
    r"(?P<end>(?:Present|Current|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\b|\b\d{4}\b)(?:[/\-]\d{4})?)",
    re.IGNORECASE,
)

SINGLE_DATE_RE = re.compile(
    r"\b(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+)?\d{4}\b",
    re.IGNORECASE
)


def _normalize_lines(text: str) -> List[str]:
    lines = []
    for raw in text.splitlines():
        s = raw.replace("•", "-").replace("–", "-").replace("—", "-").strip()
        s = re.sub(r"\s+", " ", s)
        if s:
            lines.append(s)
    return lines


def _is_section_title(line: str) -> Optional[str]:
    """Check if line is a section header and return canonical section name."""
    key = line.strip(": ").lower()
    for canonical, aliases in SECTION_ALIASES.items():
        if key in aliases:
            return canonical
    return None


def _split_sections(lines: List[str]) -> dict:
    """Split lines into sections, preventing data leakage between sections."""
    sections = {k: [] for k in SECTION_ALIASES.keys()}
    current = None
    buffer = []

    def flush_buffer():
        nonlocal buffer, current
        if current and buffer:
            # Filter out contact info if not in contact section
            if current != "contact":
                buffer = [
                    line for line in buffer
                    if not EMAIL_RE.fullmatch(line.strip())
                    and not PHONE_RE.fullmatch(line.strip())
                    and not line.lower().startswith(("phone:", "mail:", "email:", "mobile:", "tel:"))
                ]
            sections[current].extend(buffer)
        buffer = []

    for line in lines:
        sec = _is_section_title(line)
        if sec:
            flush_buffer()
            current = sec
            continue
        buffer.append(line)

    flush_buffer()
    return sections



def _extract_contact(text: str) -> ContactInfo:
    contact = ContactInfo()
    email = EMAIL_RE.search(text)
    if email:
        contact.email = email.group(0)

    phone = PHONE_RE.search(text)
    if phone:
        contact.phone = phone.group(0)
    else:
        phone_simple = PHONE_SIMPLE_RE.search(text)
        if phone_simple:
            contact.phone = phone_simple.group(0)

    urls = URL_RE.findall(text)
    for u in urls:
        if LINKEDIN_RE.search(u):
            contact.linkedin = u
        elif GITHUB_RE.search(u):
            contact.github = u
        else:
            if not contact.website:
                contact.website = u

    m_li = re.search(r"(linkedin\.com/[^\s,]+)", text, flags=re.IGNORECASE)
    if m_li and not contact.linkedin:
        contact.linkedin = "https://" + m_li.group(1)
    m_gh = re.search(r"(github\.com/[^\s,]+)", text, flags=re.IGNORECASE)
    if m_gh and not contact.github:
        contact.github = "https://" + m_gh.group(1)

    addr_match = re.search(r"(?:Address|Location|Residence|Lives in)[:\u2013\u2014\-]?\s*(.+)", text,
                           flags=re.IGNORECASE)
    if addr_match:
        contact.location = addr_match.group(1).strip()
    else:
        for line in text.splitlines()[:8]:
            low = line.lower()
            if any(tok in low for tok in
                   ("street", "st.", "road", "rd.", "city", "state", "pin", "postcode", "pincode", "country",
                    "district")):
                contact.location = line.strip()
                break

    return contact

def _clean_name(name: str) -> str:
    """Extract only the person's name, removing job titles and roles."""
    # Remove anything in parentheses or brackets
    name = re.sub(r"[\(\[].*?[\)\]]", "", name).strip()

    # Split into tokens
    tokens = name.split()

    # Filter out job-related terms from anywhere in the name
    clean_tokens = []
    for token in tokens:
        token_clean = token.strip(".,;:").lower()
        if token_clean in JOB_INDICATORS or any(ind in token_clean for ind in JOB_INDICATORS):
            continue
        clean_tokens.append(token)

    # Remove trailing role tokens if they appear at the end
    while clean_tokens and clean_tokens[-1].lower() in JOB_INDICATORS:
        clean_tokens.pop()

    # Return cleaned name (typically 2–4 words)
    result = " ".join(clean_tokens[:4])
    return result if result else name


def _guess_name(header_lines: List[str]) -> str:
    """Extract person's name from header, filtering out job titles."""
    nlp = _load_spacy()
    if nlp:
        doc = nlp("\n".join(header_lines[:6]))
        persons = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
        if persons:
            return _clean_name(persons[0])

    # Look for name in first few lines
    for line in header_lines[:3]:
        # Skip lines with email, phone, or URLs
        if EMAIL_RE.search(line) or PHONE_RE.search(line) or URL_RE.search(line):
            continue

        tokens = line.split()
        if 2 <= len(tokens) <= 6:
            caps = sum(1 for t in tokens if t and t[0].isupper())
            if caps >= 2:
                return _clean_name(line)

    return _clean_name(header_lines[0]) if header_lines else "Candidate"


def _parse_skills(lines: List[str]) -> List[str]:
    """Parse skills section, stopping at next section boundary."""
    if not lines:
        return []

    # Filter out contact information
    filtered_lines = []
    for line in lines:
        if EMAIL_RE.search(line) or PHONE_RE.search(line):
            continue
        if line.lower().startswith(("phone:", "mail:", "email:", "mobile:", "tel:")):
            continue
        filtered_lines.append(line)

    blob = " ".join(filtered_lines)
    parts = re.split(r"[|,;/•\-]\s*", blob)
    skills = [p.strip() for p in parts if p.strip() and len(p.strip()) > 1]
    return list(dict.fromkeys(skills))


def _split_experience_entries(lines: List[str]) -> List[List[str]]:
    """Split experience lines into individual job entries."""
    buckets: List[List[str]] = []
    cur: List[str] = []

    for line in lines:
        if DATE_RANGE_RE.search(line) and cur:
            buckets.append(cur)
            cur = [line]
        else:
            cur.append(line)

    if cur:
        buckets.append(cur)

    return buckets


def _parse_title_company(line: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract job title and company from a line."""
    if " at " in line.lower():
        parts = re.split(r"\bat\b", line, flags=re.IGNORECASE, maxsplit=1)
        left = parts[0].strip(" -|")
        right = parts[1].strip(" -|") if len(parts) > 1 else None
        return (left or None, right or None)

    if " | " in line:
        left, right = line.split(" | ", 1)
        return (left.strip() or None, right.strip() or None)

    if " - " in line:
        left, right = line.split(" - ", 1)
        return (left.strip() or None, right.strip() or None)

    return (line.strip() or None, None)


def _parse_experience(lines: List[str]) -> List[ExperienceEntry]:
    """Parse experience entries from lines."""
    # Filter out contact information first
    filtered_lines = []
    for line in lines:
        if EMAIL_RE.search(line) or PHONE_RE.search(line):
            continue
        if line.lower().startswith(("phone:", "mail:", "email:", "mobile:", "tel:")):
            continue
        filtered_lines.append(line)

    entries: List[ExperienceEntry] = []

    for bucket in _split_experience_entries(filtered_lines):
        if not bucket:
            continue

        start: Optional[str] = None
        end: Optional[str] = None
        bullets: List[str] = []
        date_line_idx = None

        # Find date line
        for i, l in enumerate(bucket):
            m = DATE_RANGE_RE.search(l)
            if m:
                start = m.group("start")
                end = m.group("end")
                date_line_idx = i
                break

        # Identify header line(s)
        header_candidates = []
        if date_line_idx is None:
            header_candidates = bucket[:1]
        else:
            if date_line_idx > 0:
                header_candidates.append(bucket[date_line_idx - 1])
            if date_line_idx + 1 < len(bucket):
                header_candidates.append(bucket[date_line_idx + 1])

        job_title, company = None, None
        for hc in header_candidates:
            jt, co = _parse_title_company(hc)
            if jt and not job_title:
                job_title = jt
            if co and not company:
                company = co

        # Extract bullets
        skip_indices = set()
        if date_line_idx is not None:
            skip_indices.add(date_line_idx)
        for hc in header_candidates:
            if hc in bucket:
                skip_indices.add(bucket.index(hc))

        for i, l in enumerate(bucket):
            if i in skip_indices:
                continue
            if l.startswith("-") or l.startswith("*") or l.startswith("•"):
                bullets.append(l.lstrip("-*• ").strip())
            elif not any(l == hc for hc in header_candidates):
                bullets.append(l)

        entries.append(
            ExperienceEntry(
                job_title=job_title or "Experience",
                company=company,
                location=None,
                start_date=start,
                end_date=end,
                bullets=[b for b in bullets if b],
            )
        )

    return entries


def _parse_education(lines: List[str]) -> List[EducationEntry]:
    """Parse education entries from lines, filtering out contact info."""
    entries: List[EducationEntry] = []
    block: List[str] = []

    for l in lines:
        # Skip lines that are clearly contact information
        if EMAIL_RE.search(l) or PHONE_RE.search(l):
            continue
        if l.lower().startswith("phone:") or l.lower().startswith("mail:"):
            continue
        if l.lower().startswith("email:") or l.lower().startswith("mobile:"):
            continue

        if DATE_RANGE_RE.search(l) and block:
            edu_entry = _edu_from_block(block)
            if edu_entry:
                entries.append(edu_entry)
            block = [l]
        else:
            block.append(l)

    if block:
        edu_entry = _edu_from_block(block)
        if edu_entry:
            entries.append(edu_entry)

    return entries


def _edu_from_block(lines: List[str]) -> Optional[EducationEntry]:
    if not lines:
        return None

    # Filter out contact info
    clean_lines = []
    for l in lines:
        if EMAIL_RE.search(l) or PHONE_RE.search(l):
            continue
        if l.lower().startswith(("phone:", "mail:", "email:", "mobile:")):
            continue
        clean_lines.append(l.strip())

    if not clean_lines:
        return None

    # Combine all lines to search for dates
    text = " ".join(clean_lines)
    start, end = None, None
    m = DATE_RANGE_RE.search(text)
    if m:
        start, end = m.group("start"), m.group("end")

    # Extract institution and degree
    institution = None
    degree = None

    for line in clean_lines:
        # Look for degree keywords
        if not degree and re.search(r"\b(Bachelor|Master|Diploma|PhD|MBA|B\.Tech|M\.Tech|BSc|MSc)\b", line, re.IGNORECASE):
            degree = line.strip()
        # Look for institution keywords
        if not institution and re.search(r"(University|College|Institute|School)", line, re.IGNORECASE):
            institution = line.strip()

    # Fallbacks if not found
    if not institution and clean_lines:
        institution = clean_lines[0]
    if not degree and len(clean_lines) > 1:
        degree = clean_lines[1]

    # Clean up location prefix from degree line
    if degree and "-" in degree:
        parts = degree.split("-", 1)
        if len(parts) == 2:
            degree = parts[1].strip()

    # Extract details (everything else)
    details = [l for l in clean_lines if l != institution and l != degree and not DATE_RANGE_RE.search(l)]

    return EducationEntry(
        institution=institution,
        degree=degree,
        field_of_study=None,
        start_date=start,
        end_date=end,
        details=details
    )



def _parse_projects(lines: List[str]) -> List[ProjectEntry]:
    """Parse project entries from lines."""
    filtered_lines = []
    for line in lines:
        if EMAIL_RE.search(line) or PHONE_RE.search(line):
            continue
        if line.lower().startswith(("phone:", "mail:", "email:", "mobile:", "tel:")):
            continue
        filtered_lines.append(line)

    projects: List[ProjectEntry] = []
    current: Optional[ProjectEntry] = None

    for l in filtered_lines:
        # Stop parsing if line looks like a new section
        if _is_section_title(l):
            break

        if l.startswith("-") or l.startswith("*") or l.startswith("•"):
            if current is None:
                current = ProjectEntry(name="Project")
            current.bullets.append(l.lstrip("-*• ").strip())
        else:
            if current:
                projects.append(current)
            name = l
            link_match = re.search(r"\((https?://[^\s)]+)\)", l)
            link = link_match.group(1) if link_match else None
            current = ProjectEntry(name=name, link=link, bullets=[])

    if current:
        projects.append(current)

    return projects


    return projects


def _parse_courses(lines: List[str]) -> List[CourseEntry]:
    """Parse courses and certifications from lines."""
    courses: List[CourseEntry] = []

    for line in lines:
        if not line:
            continue

        # Skip contact information
        if EMAIL_RE.search(line) or PHONE_RE.search(line):
            continue
        if line.lower().startswith(("phone:", "mail:", "email:", "mobile:", "tel:")):
            continue

        # Extract date if present
        date = None
        date_match = SINGLE_DATE_RE.search(line) or DATE_RANGE_RE.search(line)
        if date_match:
            date = date_match.group(0)

        # Extract issuer if present (text after "from", "by", "-", "|")
        issuer = None
        for sep in [" from ", " by ", " - ", " | "]:
            if sep in line.lower():
                parts = line.split(sep, 1)
                if len(parts) == 2:
                    issuer = parts[1].strip()
                    line = parts[0].strip()
                break

        # Clean the course name
        name = re.sub(r"\(.*?\)", "", line).strip()
        name = re.sub(r"\d{4}", "", name).strip()

        if name:
            courses.append(CourseEntry(
                name=name,
                issuer=issuer,
                date=date,
                details=[]
            ))

    return courses


def _parse_languages(lines: List[str], existing_skills: Optional[List[str]] = None) -> Tuple[List[str], List[str]]:
    """Parse Languages section: natural languages vs technical skills."""
    spoken_languages = []
    additional_skills = existing_skills or []

    blob = " ".join(lines)
    parts = re.split(r"[|,;/•\n]", blob)

    for part in parts:
        token = part.strip().strip(".").strip()
        if not token:
            continue

        token_clean = re.sub(r"\(.*?\)", "", token).strip()
        lower_token = token_clean.lower()

        if lower_token in SPOKEN_LANGUAGES:
            if token_clean.capitalize() not in spoken_languages:
                spoken_languages.append(token_clean.capitalize())
        else:
            if token_clean and token_clean not in additional_skills:
                additional_skills.append(token_clean)

    return spoken_languages, additional_skills


def parse_resume_text(text: str) -> Resume:
    """Main parsing function to extract all resume information."""
    lines = _normalize_lines(text)

    # Extract header (everything before first section)
    header = []
    for l in lines:
        if _is_section_title(l):
            break
        header.append(l)

    # Extract name and contact from header
    name = _guess_name(header)
    contact = _extract_contact("\n".join(header) + "\n" + text)

    # Split into sections
    sections = _split_sections(lines)

    # Additional pass: Remove any contact info that leaked into sections
    for section_name, section_lines in sections.items():
        if section_name == "contact":
            continue
        cleaned = []
        for line in section_lines:
            # Skip if line is ONLY contact info
            if EMAIL_RE.fullmatch(line.strip()):
                continue
            if PHONE_RE.fullmatch(line.strip()):
                continue
            if line.lower().strip() in ["phone:", "email:", "mail:", "mobile:", "tel:"]:
                continue
            # Skip lines that start with contact labels
            if line.lower().startswith(("phone:", "mail:", "email:", "mobile:", "tel:")):
                continue
            cleaned.append(line)
        sections[section_name] = cleaned

    # Parse summary
    summary = None
    if sections.get("summary"):
        summary = " ".join(sections["summary"]) if sections["summary"] else None

    # Parse each section
    skills = _parse_skills(sections.get("skills", []))
    experience = _parse_experience(sections.get("experience", []))
    education = _parse_education(sections.get("education", []))
    projects = _parse_projects(sections.get("projects", []))
    courses = _parse_courses(sections.get("courses", []))

    # Handle languages
    known_languages = []
    if sections.get("languages"):
        spoken, skills = _parse_languages(sections.get("languages"), existing_skills=skills)
        known_languages.extend(spoken)

    # Extract headline if present
    headline = None
    if len(header) >= 2:
        second = header[1]
        if len(second.split()) <= 8 and not EMAIL_RE.search(second) and not PHONE_RE.search(second):
            headline = second

    return Resume(
        name=name,
        headline=headline,
        summary=summary,
        skills=skills,
        experience=experience,
        education=education,
        projects=projects,
        courses=courses,
        contact=contact,
        known_languages=known_languages,
    )