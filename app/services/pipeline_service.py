"""The RFP pipeline: parse, classify, retrieve, then start one question graph per question."""
import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.config import get_settings
from app.database import SessionLocal
from app.graphs import question_graph
from app.models.constants import (
    ANSWER_ORIGIN_CARRIED_OVER,
    QUESTION_STATUS_APPROVED,
    QUESTION_STATUS_EDITED_AND_APPROVED,
    QUESTION_STATUS_NEEDS_REVIEW,
    RFP_STATUS_CLASSIFYING,
    RFP_STATUS_DRAFTING,
    RFP_STATUS_FAILED,
    RFP_STATUS_IN_REVIEW,
    RFP_STATUS_PARSING,
    RFP_STATUS_RETRIEVING,
    RFP_STATUS_UPLOADED,
)
from app.models.question import Question
from app.models.rfp import Rfp
from app.services import chat_service, classifier_service, parser_service, retrieval_service, review_service
from app.services.knowledge_base_service import normalize_question
from app.services.rfp_service import get_latest_answer

logger = logging.getLogger(__name__)

PROCESSING_STATUSES = [RFP_STATUS_UPLOADED, RFP_STATUS_PARSING, RFP_STATUS_CLASSIFYING, RFP_STATUS_RETRIEVING, RFP_STATUS_DRAFTING]
MAX_ERROR_LENGTH = 300


def set_rfp_status(rfp_id: int, status: str) -> None:
    session = SessionLocal()
    try:
        session.get(Rfp, rfp_id).status = status
        session.commit()
    finally:
        session.close()


def parse_step(rfp_id: int) -> None:
    session = SessionLocal()
    try:
        rfp = session.get(Rfp, rfp_id)
        parsed_questions = parser_service.parse_rfp_file(rfp.file_path)
        if len(parsed_questions) == 0:
            raise ValueError("We couldn't find any questions in this file. Please check you uploaded the right RFP.")
        for order_no, parsed in enumerate(parsed_questions, start=1):
            session.add(
                Question(
                    rfp_id=rfp_id,
                    order_no=order_no,
                    question_number=parsed.question_number,
                    section=parsed.section,
                    text=parsed.text,
                )
            )
        session.commit()
    finally:
        session.close()


def load_questions(session, rfp_id: int, skip_ids: list[int] = ()) -> list[Question]:
    """All questions of the RFP in file order, except the ones in skip_ids (already handled)."""
    questions = session.scalars(select(Question).where(Question.rfp_id == rfp_id).order_by(Question.order_no))
    return [question for question in questions if question.id not in skip_ids]


def carry_over_step(rfp_id: int) -> list[int]:
    """For a revised RFP: copy the approved answer of every unchanged question. Returns the ids it handled."""
    session = SessionLocal()
    try:
        rfp = session.get(Rfp, rfp_id)
        if rfp.parent_rfp_id is None:
            return []

        # Normalized text -> the parent's approved answer. Later duplicates overwrite earlier ones.
        parent_answers = {}
        parent_questions = load_questions(session, rfp.parent_rfp_id)
        for parent_question in parent_questions:
            is_approved = parent_question.status in [QUESTION_STATUS_APPROVED, QUESTION_STATUS_EDITED_AND_APPROVED]
            parent_answer = get_latest_answer(parent_question)
            if is_approved and parent_answer is not None:
                parent_answers[normalize_question(parent_question.text)] = (parent_question, parent_answer)

        handled_ids = []
        for question in load_questions(session, rfp_id):
            found = parent_answers.get(normalize_question(question.text))
            if found is None:
                continue
            parent_question, parent_answer = found
            review_service.save_answer(
                session, question, parent_answer.text, ANSWER_ORIGIN_CARRIED_OVER,
                parent_answer.source_refs, parent_answer.match_score, parent_answer.approved_by,
            )
            question.category = parent_question.category
            question.classifier_confidence = parent_question.classifier_confidence
            question.status = QUESTION_STATUS_APPROVED
            question.needs_human = False
            handled_ids.append(question.id)
        session.commit()
        return handled_ids
    finally:
        session.close()


def classify_step(rfp_id: int, skip_ids: list[int] = ()) -> None:
    session = SessionLocal()
    try:
        questions = load_questions(session, rfp_id, skip_ids)
        if len(questions) == 0:
            return
        results = classifier_service.classify_questions([question.text for question in questions])
        for question, result in zip(questions, results):
            question.category = result["category"]
            question.classifier_confidence = result["confidence"]
        session.commit()
    finally:
        session.close()


def retrieve_step(rfp_id: int, skip_ids: list[int] = ()) -> None:
    session = SessionLocal()
    try:
        rfp = session.get(Rfp, rfp_id)
        questions = load_questions(session, rfp_id, skip_ids)
        all_matches = retrieval_service.search_many(
            [question.text for question in questions], rfp.client_name, rfp.client_industry
        )
        for question, matches in zip(questions, all_matches):
            question.retrieved_matches = matches
        session.commit()
    finally:
        session.close()


def run_one_question(question_id: int, client_name: str) -> None:
    """Run one question graph. A failure here must never stop the other questions."""
    try:
        question_graph.run_question_graph(question_id, client_name)
    except Exception as error:
        logger.exception("Question %s failed", question_id)
        session = SessionLocal()
        try:
            question = session.get(Question, question_id)
            question.status = QUESTION_STATUS_NEEDS_REVIEW
            question.needs_human = True
            question.review_reason = f"Processing error: {error}"[:MAX_ERROR_LENGTH]
            session.commit()
        finally:
            session.close()


def draft_step(rfp_id: int, skip_ids: list[int] = ()) -> None:
    session = SessionLocal()
    try:
        client_name = session.get(Rfp, rfp_id).client_name
        question_ids = [question.id for question in load_questions(session, rfp_id, skip_ids)]
    finally:
        session.close()

    # Build the shared graph once here, so worker threads never race to create it.
    question_graph.get_question_graph()

    # Threads let one slow AI call run next to others, up to AI_MAX_CONCURRENCY.
    with ThreadPoolExecutor(max_workers=get_settings().ai_max_concurrency) as executor:
        for question_id in question_ids:
            executor.submit(run_one_question, question_id, client_name)


def run_rfp_pipeline(rfp_id: int) -> None:
    """Runs in a background task. Never raises: problems are saved on the RFP as 'failed'."""
    try:
        set_rfp_status(rfp_id, RFP_STATUS_PARSING)
        parse_step(rfp_id)
        # Unchanged questions of a revised RFP keep their approved answer and skip the AI steps.
        carried_over_ids = carry_over_step(rfp_id)
        set_rfp_status(rfp_id, RFP_STATUS_CLASSIFYING)
        classify_step(rfp_id, carried_over_ids)
        set_rfp_status(rfp_id, RFP_STATUS_RETRIEVING)
        retrieve_step(rfp_id, carried_over_ids)
        set_rfp_status(rfp_id, RFP_STATUS_DRAFTING)
        draft_step(rfp_id, carried_over_ids)

        # in_review first, then refresh turns it into completed if nothing waits for a person.
        set_rfp_status(rfp_id, RFP_STATUS_IN_REVIEW)
        # The welcome goes in before the refresh, so it comes before any completion message.
        chat_service.create_welcome_message(rfp_id)
        session = SessionLocal()
        try:
            review_service.refresh_rfp_status(session, rfp_id)
            session.commit()
        finally:
            session.close()
    except Exception as error:
        logger.exception("Pipeline failed for RFP %s", rfp_id)
        session = SessionLocal()
        try:
            rfp = session.get(Rfp, rfp_id)
            rfp.status = RFP_STATUS_FAILED
            # ValueErrors are our own readable messages (no text layer, no questions); the rest stay in the log.
            if type(error) is ValueError:  # not subclasses such as pydantic errors
                rfp.error_message = str(error)[:MAX_ERROR_LENGTH]
            else:
                rfp.error_message = "We couldn't finish processing this file. Please try uploading it again."
            session.commit()
        finally:
            session.close()


def mark_stuck_rfps_as_failed() -> None:
    """At startup: a restart killed any pipeline that was running."""
    session = SessionLocal()
    try:
        stuck_rfps = session.scalars(select(Rfp).where(Rfp.status.in_(PROCESSING_STATUSES)))
        for rfp in stuck_rfps:
            rfp.status = RFP_STATUS_FAILED
            rfp.error_message = "Server restarted during processing. Please upload again."
        session.commit()
    finally:
        session.close()
