"""Helpers for RFPs: safe file names, question counts, latest answer, delete."""
import os
import re
from pathlib import Path

from sqlalchemy import delete

from app.graphs.checkpointer import get_checkpointer
from app.models.answer import Answer
from app.models.chat_message import ChatMessage
from app.models.constants import (
    QUESTION_STATUS_APPROVED,
    QUESTION_STATUS_DONE_BY_AI,
    QUESTION_STATUS_EDITED_AND_APPROVED,
    QUESTION_STATUS_NEEDS_REVIEW,
    QUESTION_STATUS_PENDING,
    QUESTION_STATUS_REJECTED,
)
from app.models.question import Question
from app.models.review import Review
from app.models.rfp import Rfp
from app.services.review_service import build_review_options


MAX_STEM_LENGTH = 100


def make_safe_file_name(original_name: str) -> str:
    """Drop folder parts and keep only letters, digits, dot, dash and underscore."""
    name_only = os.path.basename(original_name.replace("\\", "/"))
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", name_only)
    if safe_name.strip("._") == "":
        return "upload"
    # Long names would break the 255-character file system limit: cut the stem, keep the extension.
    stem, extension = os.path.splitext(safe_name)
    return stem[:MAX_STEM_LENGTH] + extension


def count_questions(questions: list[Question]) -> dict:
    resolved_statuses = [QUESTION_STATUS_APPROVED, QUESTION_STATUS_EDITED_AND_APPROVED, QUESTION_STATUS_REJECTED]
    counts = {"total": len(questions), "done_by_ai": 0, "needs_review": 0, "resolved": 0, "pending": 0}
    for question in questions:
        if question.status == QUESTION_STATUS_DONE_BY_AI:
            counts["done_by_ai"] += 1
        elif question.status == QUESTION_STATUS_NEEDS_REVIEW:
            counts["needs_review"] += 1
        elif question.status in resolved_statuses:
            counts["resolved"] += 1
        elif question.status == QUESTION_STATUS_PENDING:
            counts["pending"] += 1
    return counts


def get_latest_answer(question: Question) -> Answer | None:
    latest = None
    for answer in question.answers:
        if latest is None or answer.version > latest.version:
            latest = answer
    return latest


def build_question_dict(question: Question) -> dict:
    """The fields every question response has. Shared by the RFP and question endpoints."""
    latest = get_latest_answer(question)
    current_answer = None
    if latest is not None:
        current_answer = {
            "text": latest.text,
            "origin": latest.origin,
            "version": latest.version,
            "source_refs": latest.source_refs,
            "match_score": latest.match_score,
        }
    review_options = None
    if question.status == QUESTION_STATUS_NEEDS_REVIEW:
        review_options = build_review_options(question)
    return {
        "id": question.id,
        "order_no": question.order_no,
        "question_number": question.question_number,
        "section": question.section,
        "text": question.text,
        "category": question.category,
        "classifier_confidence": question.classifier_confidence,
        "status": question.status,
        "review_reason": question.review_reason,
        "retrieved_matches": question.retrieved_matches,
        "current_answer": current_answer,
        "review_options": review_options,
    }


def get_version_chain(session, rfp: Rfp) -> list[Rfp]:
    """This RFP plus every earlier version of it, newest first."""
    chain = [rfp]
    while chain[-1].parent_rfp_id is not None:
        chain.append(session.get(Rfp, chain[-1].parent_rfp_id))
    return chain


def delete_rfp_with_versions(session, rfp: Rfp) -> None:
    """Delete an RFP, its earlier versions, and everything that belongs to them.

    Answers already learned into the knowledge base stay there: they are approved company content.
    """
    checkpointer = get_checkpointer()
    # Newest first, so no row is deleted while a newer version still points at it.
    for version in get_version_chain(session, rfp):
        question_ids = [question.id for question in version.questions]
        for question_id in question_ids:
            # Remove the paused LangGraph state too, so nothing is left behind in checkpoints.db.
            checkpointer.delete_thread(f"question-{question_id}")
        session.execute(delete(Review).where(Review.question_id.in_(question_ids)))
        session.execute(delete(Answer).where(Answer.question_id.in_(question_ids)))
        session.execute(delete(Question).where(Question.rfp_id == version.id))
        session.execute(delete(ChatMessage).where(ChatMessage.rfp_id == version.id))
        Path(version.file_path).unlink(missing_ok=True)
        session.delete(version)
        session.flush()
    session.commit()
