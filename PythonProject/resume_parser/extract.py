import io
from typing import IO, List
from pdfminer.high_level import extract_text as pdf_extract_text
from docx import Document as DocxDocument


def _extract_pdf_text(file_stream: IO[bytes]) -> str:
    from pdfminer.layout import LAParams

    file_stream.seek(0)
    try:
        laparams = LAParams()
        laparams.line_margin = 0.1  # tighter line grouping
        laparams.char_margin = 2.0  # allow some spacing within words
        laparams.word_margin = 0.1
        laparams.detect_vertical = False
        # extract with parameters
        text = pdf_extract_text(file_stream, laparams=laparams) or ""
    except Exception:
        file_stream.seek(0)
        text = pdf_extract_text(file_stream) or ""

    if not text:
        return ""

    lines = text.splitlines()

    # Enhanced column detection with multiple strategies
    split_idx = _detect_column_split(lines)

    if split_idx is None:
        # No clear column split detected, return as-is
        return text

    # Split columns
    left_col: List[str] = []
    right_col: List[str] = []

    for raw in lines:
        if len(raw) > split_idx + 3:
            # Check if there's whitespace at the split point
            gap_region = raw[split_idx:split_idx + 5]
            if gap_region.strip() == "" or gap_region.count(" ") >= 3:
                left = raw[:split_idx].rstrip()
                right = raw[split_idx:].strip()
                if left:
                    left_col.append(left)
                if right:
                    right_col.append(right)
            else:
                # No gap at expected position, treat as single column
                left_col.append(raw)
        else:
            # Line is too short for split, keep in left
            if raw.strip():
                left_col.append(raw)

    # Return left column first, then right column with separation
    # This prevents mixing of adjacent sections
    normalized = "\n".join([*left_col, "\n", *right_col])
    return normalized


def _detect_column_split(lines: List[str]) -> int:
    """
    Detect the most likely column split position in a two-column layout.
    Returns None if no clear split is detected.
    """
    if not lines:
        return None

    # Strategy 1: Find consistent large gaps (5+ spaces)
    gap_positions = {}

    for line in lines:
        if len(line) < 40:  # Too short to be two-column
            continue

        # Find large gaps in the line
        max_gap_start = None
        max_gap_length = 0
        current_gap_start = None
        current_gap_length = 0

        for i, ch in enumerate(line):
            if ch == ' ':
                if current_gap_start is None:
                    current_gap_start = i
                    current_gap_length = 1
                else:
                    current_gap_length += 1
            else:
                if current_gap_length > max_gap_length:
                    max_gap_length = current_gap_length
                    max_gap_start = current_gap_start
                current_gap_start = None
                current_gap_length = 0

        # Check last gap
        if current_gap_length > max_gap_length:
            max_gap_length = current_gap_length
            max_gap_start = current_gap_start

        # Only consider gaps of 5+ spaces
        if max_gap_length >= 5 and max_gap_start is not None:
            gap_positions[max_gap_start] = gap_positions.get(max_gap_start, 0) + 1

    if not gap_positions:
        return None

    # Find the most frequent gap position (with tolerance of ±5 chars)
    clustered_gaps = {}
    for pos, count in gap_positions.items():
        # Find if there's a nearby cluster
        found_cluster = False
        for cluster_pos in list(clustered_gaps.keys()):
            if abs(pos - cluster_pos) <= 5:
                clustered_gaps[cluster_pos] += count
                found_cluster = True
                break
        if not found_cluster:
            clustered_gaps[pos] = count

    if not clustered_gaps:
        return None

    # Get the most common position
    max_count = max(clustered_gaps.values())

    # Only consider it a valid split if it appears in at least 20% of lines
    if max_count < len(lines) * 0.15:
        return None

    split_pos = max(clustered_gaps.items(), key=lambda x: x[1])[0]
    return split_pos


def _extract_docx_text(file_stream: IO[bytes]) -> str:
    """Extract text from DOCX files, handling tables and columns."""
    file_stream.seek(0)
    doc = DocxDocument(file_stream)
    parts = []

    # Extract from paragraphs
    for p in doc.paragraphs:
        if p.text:
            parts.append(p.text)

    # Extract from tables (common in structured resumes)
    for tbl in doc.tables:
        for row in tbl.rows:
            row_texts = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                if cell_text:
                    row_texts.append(cell_text)
            # Join cells in a row with separator to maintain structure
            if row_texts:
                parts.append(" | ".join(row_texts))

    return "\n".join(parts)


def extract_text_from_upload(file_stream: IO[bytes], filename: str) -> str:
    """
    Extract text from uploaded resume file (PDF or DOCX).
    Handles single-column and multi-column layouts.
    """
    name = filename.lower().strip()
    if name.endswith(".pdf"):
        return _extract_pdf_text(file_stream)
    if name.endswith(".docx"):
        return _extract_docx_text(file_stream)
    raise ValueError("Unsupported file type; only PDF and DOCX are supported.")