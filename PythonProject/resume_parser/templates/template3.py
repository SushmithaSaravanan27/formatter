import io
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING

from resume_parser.base import Resume

ACCENT = RGBColor(0x24, 0x5C, 0xA6)  # blue accent


def _heading(doc: Document, text: str):
    p = doc.add_paragraph()
    p.space_before = Pt(6)
    p.space_after = Pt(3)
    r = p.add_run(text.upper())
    r.bold = True
    r.font.size = Pt(12)
    r.font.color.rgb = ACCENT
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT


def _lines(doc: Document, lines, size=10):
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
    for section in doc.sections:
        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)


def _add_header(doc: Document, name: str):
    for section in doc.sections:
        header = section.header
        paragraph = header.paragraphs[0]
        run = paragraph.add_run(name or "Candidate")
        run.font.size = Pt(10)
        run.font.color.rgb = ACCENT
        run.bold = True
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def generate_template3_docx(resume: Resume) -> io.BytesIO:
    doc = Document()
    _set_margins(doc)
    _add_header(doc, resume.name)

    # Summary
    if resume.summary:
        _heading(doc, "Summary")
        _add_text_line(doc, resume.summary, size=10)

    # Education + Skills in two columns
    if resume.education or resume.skills:
        _heading(doc, "Education & Skills")
        table = doc.add_table(rows=1, cols=2)
        table.autofit = True
        table.allow_autofit = True

        edu_cell = table.rows[0].cells[0]
        skill_cell = table.rows[0].cells[1]

        # Left Column: Education
        if resume.education:
            for edu in resume.education:
                degree = edu.degree or ""
                if "-" in degree:
                    degree = degree.split("-", 1)[-1].strip()

                institution = edu.institution or ""
                if "-" in institution:
                    institution = institution.split("-", 1)[-1].strip()

                year = ""
                if edu.start_date and edu.end_date:
                    year = f"{edu.start_date} - {edu.end_date}"
                elif edu.start_date:
                    year = edu.start_date
                elif edu.end_date:
                    year = edu.end_date

                edu_text = f"{degree}\n{institution}\n{year}"
                para = edu_cell.add_paragraph()
                run = para.add_run(edu_text + "\n\n")
                run.font.size = Pt(10)

        # Right Column: Skills
        if resume.skills:
            skills_text = ", ".join(resume.skills)
            para = skill_cell.add_paragraph()
            run = para.add_run(skills_text)
            run.font.size = Pt(10)

    # Projects
    if resume.projects:
        _heading(doc, "Projects")
        for p in resume.projects:
            title = p.name or ""
            if p.link:
                title += f" ({p.link})"
            _add_text_line(doc, title, size=10)
            _lines(doc, p.bullets)

    # Contact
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

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf
