"""Handles a bid manager's decision: resume a paused question graph, or apply it directly (spec 3.11)."""
from langgraph.types import Command

from app.database import SessionLocal
from app.graphs import question_graph
from app.models.constants import QUESTION_STATUS_NEEDS_REVIEW, REVIEW_DECISION_EDIT
from app.models.question import Question
from app.services import review_service


class QuestionNotFound(LookupError):
    """The question id does not exist (the API answers 404)."""


class ReviewConflict(Exception):
    """The decision does not fit the question's current state (the API answers 409)."""


def is_graph_paused(question_id: int) -> bool:
    graph = question_graph.get_question_graph()
    state = graph.get_state(question_graph.question_thread_config(question_id))
    return len(state.next) > 0


def submit_review(question_id: int, decision: dict) -> None:
    """Raises QuestionNotFound, ReviewConflict, or ValueError (bad decision, the API answers 400)."""
    session = SessionLocal()
    try:
        question = session.get(Question, question_id)
        if question is None:
            raise QuestionNotFound("We couldn't find this question.")
        status = question.status
    finally:
        session.close()

    if status == QUESTION_STATUS_NEEDS_REVIEW:
        # Check first: an invalid decision must never be swallowed by the interrupt.
        review_service.validate_decision(question_id, decision)
        if is_graph_paused(question_id):
            graph = question_graph.get_question_graph()
            graph.invoke(Command(resume=decision), question_graph.question_thread_config(question_id))
        else:
            # Nothing is paused (for example a processing error), so apply it directly.
            review_service.apply_decision(question_id, decision)
        return

    # Already answered (by AI or by a person): only a new answer version (edit) is allowed.
    if status != "pending" and decision.get("action") == REVIEW_DECISION_EDIT:
        review_service.apply_decision(question_id, decision)
        return
    if status == "pending":
        raise ReviewConflict("This question is still being processed. Please try again in a moment.")
    raise ReviewConflict("This question already has a decision. Use Edit answer to change it.")
