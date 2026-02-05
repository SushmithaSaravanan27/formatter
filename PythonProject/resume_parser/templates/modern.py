import io
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING

from resume_parser.base import Resume

ACCENT = RGBColor(0x24, 0x5C, 0xA6)  # blue accent


def _heading(doc: Document, text: str):
    """Create a section heading with proper spacing."""
    p = doc.add_paragraph()
    p.space_before = Pt(6)
    p.space_after = Pt(3)
    r = p.add_run(text.upper())
    r.bold = True
    r.font.size = Pt(12)
    r.font.color.rgb = ACCENT
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT


def _lines(doc: Document, lines, size=10):
    """Add multiple lines as paragraphs with minimal spacing."""
    for b in lines:
        if not b:
            continue
        para = doc.add_paragraph(b)
        para.space_before = Pt(0)
        para.space_after = Pt(2)
        para.line_spacing_rule = WD_LINE_SPACING.SINGLE
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for r in para.runs:
            r.font.size = Pt(size)


def _add_text_line(doc: Document, text: str, size=10, bold=False):
    """Add a single line of text with consistent spacing."""
    para = doc.add_paragraph(text)
    para.space_before = Pt(0)
    para.space_after = Pt(2)
    para.line_spacing_rule = WD_LINE_SPACING.SINGLE
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for r in para.runs:
        r.font.size = Pt(size)
        r.bold = bold
    return para


def _set_margins(doc: Document):
    """Set document margins."""
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)


def generate_modern_docx(resume: Resume) -> io.BytesIO:
    """Generate a modern styled DOCX resume."""
    doc = Document()
    _set_margins(doc)

    # Header - Name
    p = doc.add_paragraph()
    p.space_after = Pt(2)
    r = p.add_run(resume.name or "Candidate")
    r.bold = True
    r.font.size = Pt(22)
    r.font.color.rgb = ACCENT
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # Headline
    if resume.headline:
        h = doc.add_paragraph(resume.headline)
        h.space_after = Pt(4)
        h.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for rr in h.runs:
            rr.font.size = Pt(10)

    # Contact Section
    _heading(doc, "Contact")
    c = resume.contact
    contact_lines = []
    if c.phone:
        contact_lines.append(f"Mobile: {c.phone}")
    if c.email:
        contact_lines.append(f"Email: {c.email}")
    if c.github:
        contact_lines.append(f"GitHub: {c.github}")
    if c.linkedin:
        contact_lines.append(f"LinkedIn: {c.linkedin}")
    if c.location:
        contact_lines.append(f"Address: {c.location}")
    if c.website:
        contact_lines.append(f"Website: {c.website}")

    if contact_lines:
        _lines(doc, contact_lines, size=9)

    # Summary Section
    if resume.summary:
        _heading(doc, "Summary")
        _add_text_line(doc, resume.summary, size=10)

    # Skills Section
    if resume.skills:
        _heading(doc, "Skills")
        _add_text_line(doc, ", ".join(resume.skills), size=10)

    # Experience Section
    if resume.experience:
        _heading(doc, "Experience")
        for e in resume.experience:
            header = e.job_title or ""
            if e.company:
                header += f" at {e.company}"
            if e.start_date or e.end_date:
                header += f" [{(e.start_date or '').strip()} - {(e.end_date or '').strip()}]"
            _add_text_line(doc, header, size=10)
            _lines(doc, e.bullets)

    # Projects Section
    if resume.projects:
        _heading(doc, "Projects")
        for p in resume.projects:
            title = p.name or ""
            if p.link:
                title += f" ({p.link})"
            _add_text_line(doc, title, size=10)
            _lines(doc, p.bullets)

    # Education Section
    if resume.education:
        _heading(doc, "Education")
        for edu in resume.education:
            header = edu.institution or ""
            if edu.degree:
                header += f" — {edu.degree}"
            if edu.start_date or edu.end_date:
                header += f" [{(edu.start_date or '').strip()} - {(edu.end_date or '').strip()}]"
            _add_text_line(doc, header, size=10)
            _lines(doc, edu.details)

    # Courses Section
    if resume.courses:
        _heading(doc, "Courses & Certifications")
        for course in resume.courses:
            course_line = course.name or ""
            if course.issuer:
                course_line += f" — {course.issuer}"
            if course.date:
                course_line += f" ({course.date})"
            _add_text_line(doc, course_line, size=10)
            if course.details:
                _lines(doc, course.details)

    # Known Languages
    if resume.known_languages:
        _heading(doc, "Languages")
        _add_text_line(doc, ", ".join(resume.known_languages), size=10)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf
