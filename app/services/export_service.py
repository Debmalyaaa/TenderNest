"""Builds the client-facing Word and Excel response. Never includes sources, scores or notes (golden rule 5)."""
import logging
import re
import zipfile
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import EXPORTS_DIR
from app.database import SessionLocal
from app.models.constants import (
    ANSWER_ORIGIN_CHAT,
    ANSWER_ORIGIN_CUSTOM,
    ANSWER_ORIGIN_OPTION,
    QUESTION_STATUS_APPROVED,
    QUESTION_STATUS_EDITED_AND_APPROVED,
    QUESTION_STATUS_NEEDS_REVIEW,
    QUESTION_STATUS_PENDING,
    QUESTION_STATUS_REJECTED,
    RFP_STATUS_COMPLETED,
    RFP_STATUS_FAILED,
    RFP_STATUS_IN_REVIEW,
)
from app.models.question import Question
from app.models.rfp import Rfp
from app.services.client_names import find_other_client_display_names, join_names
from app.services.knowledge_base_service import add_approved_answer, get_known_clients
from app.services.rfp_service import get_latest_answer

logger = logging.getLogger(__name__)

COMPANY_NAME = "ABC Technologies"
REJECTED_ANSWER_TEXT = "To be discussed with the client."
STATUS_ANSWERED = "Answered"
STATUS_TO_BE_DISCUSSED = "To be discussed"
EXPORT_FORMATS = ["docx", "xlsx", "both"]


class RfpNotFound(Exception):
    pass


class ExportNotReady(Exception):
    """The RFP has problems a person must fix first. The message is a plain summary."""


def get_export_rows(session: Session, rfp_id: int) -> list[dict]:
    """One row per question, in the original order, with only client-safe fields."""
    questions = session.scalars(
        select(Question).where(Question.rfp_id == rfp_id).order_by(Question.order_no)
    ).all()

    rows = []
    for question in questions:
        latest_answer = get_latest_answer(question)
        if question.status == QUESTION_STATUS_REJECTED or latest_answer is None:
            answer_text = REJECTED_ANSWER_TEXT
            compliance_status = STATUS_TO_BE_DISCUSSED
        else:
            answer_text = latest_answer.text
            compliance_status = STATUS_ANSWERED

        number = question.question_number
        if number == "":
            number = str(question.order_no)

        rows.append(
            {
                "question_id": question.id,
                "number": number,
                "section": question.section,
                "question": question.text,
                "answer": answer_text,
                "status": compliance_status,
            }
        )
    return rows


def make_issue(question: Question | None, problem: str, how_to_fix: str) -> dict:
    """One thing that blocks the export, written for a bid manager."""
    issue = {"question_id": None, "question_label": "", "question_text": "", "problem": problem, "how_to_fix": how_to_fix}
    if question is not None:
        number = question.question_number or str(question.order_no)
        preview = question.text if len(question.text) <= 80 else question.text[:80].rstrip() + "..."
        issue.update(question_id=question.id, question_label=f"Question {number}", question_text=preview)
    return issue


def find_export_issues(session: Session, rfp_id: int) -> list[dict]:
    """Everything that stops the export, all at once. An empty list means it is ready."""
    rfp = session.get(Rfp, rfp_id)
    if rfp is None:
        raise RfpNotFound(f"RFP {rfp_id} not found")

    if rfp.status == RFP_STATUS_FAILED:
        return [make_issue(None, "We couldn't finish reading this RFP.", "Upload the file again.")]
    if rfp.status not in [RFP_STATUS_IN_REVIEW, RFP_STATUS_COMPLETED]:
        return [make_issue(None, "We're still reading this RFP.", "Wait until processing finishes.")]

    issues = []
    open_statuses = [QUESTION_STATUS_PENDING, QUESTION_STATUS_NEEDS_REVIEW]
    open_ids = [question.id for question in rfp.questions if question.status in open_statuses]
    questions_by_id = {question.id: question for question in rfp.questions}
    for question in sorted(rfp.questions, key=lambda item: item.order_no):
        if question.id in open_ids:
            issues.append(
                make_issue(
                    question,
                    "This question still needs your decision.",
                    "Open its card in the chat and approve, edit or reject it.",
                )
            )

    # Safety net for golden rules 4 and 5: an answer must never name another client.
    known_clients = get_known_clients()
    for row in get_export_rows(session, rfp_id):
        if row["question_id"] in open_ids:
            continue  # already listed above; its draft is not exported anyway until decided
        names = find_other_client_display_names(row["answer"], rfp.client_name, known_clients)
        if len(names) > 0:
            issues.append(
                make_issue(
                    questions_by_id[row["question_id"]],
                    f"The answer mentions {join_names(names)}, another client.",
                    "Click the question, choose Edit answer and remove the name.",
                )
            )
    return issues


def build_docx(rfp: Rfp, rows: list[dict], path: Path) -> None:
    document = Document()
    document.add_heading(f"Response to {rfp.client_name} RFP", level=0)
    subtitle = document.add_paragraph(f"Prepared by {COMPANY_NAME} | {date.today():%d %B %Y}")
    subtitle.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # Rows arrive in question order, so a new heading starts whenever the section changes.
    current_section = None
    for row in rows:
        if row["section"] != current_section:
            current_section = row["section"]
            if current_section != "":
                document.add_heading(current_section, level=1)

        question_paragraph = document.add_paragraph()
        question_paragraph.add_run(f"{row['number']} {row['question']}").bold = True
        question_paragraph.paragraph_format.space_after = 0
        document.add_paragraph(row["answer"])

    document.save(str(path))


def build_xlsx(rfp: Rfp, rows: list[dict], path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Compliance Matrix"

    sheet.append(["No.", "Section", "Requirement / Question", "Response", "Status"])
    header_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
    sheet.freeze_panes = "A2"

    for row in rows:
        sheet.append([row["number"], row["section"], row["question"], row["answer"], row["status"]])

    # Wrap long text and align to the top so tall rows stay readable.
    for sheet_row in sheet.iter_rows():
        for cell in sheet_row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    column_widths = {"A": 8, "B": 24, "C": 50, "D": 70, "E": 18}
    for letter, width in column_widths.items():
        sheet.column_dimensions[letter].width = width

    workbook.save(str(path))


def make_export_stem(rfp: Rfp) -> str:
    safe_client = re.sub(r"[^A-Za-z0-9]+", "_", rfp.client_name).strip("_").lower()
    if safe_client == "":
        safe_client = "client"
    return f"{safe_client}_rfp_v{rfp.version}_response"


def export_rfp(rfp_id: int, export_format: str) -> Path:
    """Check, then write the file (or a zip with both) into EXPORTS_DIR and return its path."""
    if export_format not in EXPORT_FORMATS:
        raise ValueError(f"format must be one of: {', '.join(EXPORT_FORMATS)}")

    session = SessionLocal()
    try:
        issues = find_export_issues(session, rfp_id)
        if len(issues) > 0:
            count = len(issues)
            raise ExportNotReady(
                f"This RFP can't be exported yet: {count} {'thing needs' if count == 1 else 'things need'} fixing first."
            )
        rfp = session.get(Rfp, rfp_id)
        rows = get_export_rows(session, rfp_id)
        export_path = write_export_file(rfp, rows, export_format)

        # Learning loop: exporting is when answers become final, so this is when they
        # join the library. A library problem must never block the download.
        try:
            add_final_answers_to_knowledge_base(session, rfp)
        except Exception:
            logger.warning("Could not add the final answers of RFP %s to the knowledge base", rfp_id, exc_info=True)
        return export_path
    finally:
        session.close()


def write_export_file(rfp: Rfp, rows: list[dict], export_format: str) -> Path:
    """Write the .docx, the .xlsx, or a zip with both, and return its path."""
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stem = make_export_stem(rfp)
    docx_path = EXPORTS_DIR / f"{stem}.docx"
    xlsx_path = EXPORTS_DIR / f"{stem}.xlsx"

    if export_format == "docx":
        build_docx(rfp, rows, docx_path)
        return docx_path
    if export_format == "xlsx":
        build_xlsx(rfp, rows, xlsx_path)
        return xlsx_path

    build_docx(rfp, rows, docx_path)
    build_xlsx(rfp, rows, xlsx_path)
    zip_path = EXPORTS_DIR / f"{stem}.zip"
    with zipfile.ZipFile(zip_path, "w") as zip_file:
        zip_file.write(docx_path, docx_path.name)
        zip_file.write(xlsx_path, xlsx_path.name)
    return zip_path


# Only answers a person chose or wrote are learned. AI drafts nobody reviewed
# ("library"/"ai") and answers copied from an older version are not.
HUMAN_ANSWER_ORIGINS = [ANSWER_ORIGIN_OPTION, ANSWER_ORIGIN_CUSTOM, ANSWER_ORIGIN_CHAT]


def add_final_answers_to_knowledge_base(session: Session, rfp: Rfp, vector_store=None) -> int:
    """Add every final human-approved answer of this RFP to the library. Returns how many were added."""
    added = 0
    for question in rfp.questions:
        if question.status not in [QUESTION_STATUS_APPROVED, QUESTION_STATUS_EDITED_AND_APPROVED]:
            continue
        answer = get_latest_answer(question)
        if answer is None or answer.origin not in HUMAN_ANSWER_ORIGINS:
            continue
        # The checkbox on the latest review says whether this answer only fits this client.
        mark_client_specific = False
        if len(question.reviews) > 0:
            latest_review = max(question.reviews, key=lambda review: review.id)
            mark_client_specific = latest_review.mark_client_specific
        if add_approved_answer(question, answer, rfp, mark_client_specific, vector_store=vector_store):
            added += 1
    return added
