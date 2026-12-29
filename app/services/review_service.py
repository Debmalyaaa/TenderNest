"""Saves answers and the bid manager's decisions. Answers are never overwritten, only added."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models.answer import Answer
from app.models.chat_message import ChatMessage
from app.models.constants import (
    ANSWER_ORIGIN_AI,
    ANSWER_ORIGIN_CUSTOM,
    ANSWER_ORIGIN_OPTION,
    CHAT_ROLE_ASSISTANT,
    CHAT_TYPE_COMPLETION,
    QUESTION_STATUS_APPROVED,
    QUESTION_STATUS_EDITED_AND_APPROVED,
    QUESTION_STATUS_NEEDS_REVIEW,
    QUESTION_STATUS_PENDING,
    QUESTION_STATUS_REJECTED,
    REVIEW_DECISION_APPROVE,
    REVIEW_DECISION_EDIT,
    REVIEW_DECISION_REJECT,
    RFP_STATUS_COMPLETED,
    RFP_STATUS_IN_REVIEW,
    SENSITIVE_CATEGORIES,
)
from app.models.question import Question
from app.models.review import Review
from app.models.rfp import Rfp
from app.services.client_names import find_other_client_display_names, join_names
from app.services.knowledge_base_service import get_known_clients

logger = logging.getLogger(__name__)

AI_DRAFT_OPTION_ID = "ai_draft"
CUSTOM_OPTION_ID = "custom"


def save_answer(
    session: Session,
    question: Question,
    text: str,
    origin: str,
    source_refs: list[dict],
    match_score: float | None,
    approved_by: str | None,
) -> Answer:
    """Add a new answer version. The caller commits."""
    existing_versions = session.scalars(select(Answer.version).where(Answer.question_id == question.id)).all()
    next_version = max(existing_versions, default=0) + 1

    answer = Answer(
        question_id=question.id,
        version=next_version,
        text=text,
        source_refs=source_refs,
        match_score=match_score,
        origin=origin,
        approved_by=approved_by,
    )
    session.add(answer)
    session.flush()
    return answer


def find_latest_ai_answer(session: Session, question_id: int) -> Answer | None:
    return session.scalars(
        select(Answer)
        .where(Answer.question_id == question_id, Answer.origin == ANSWER_ORIGIN_AI)
        .order_by(Answer.version.desc())
    ).first()


def find_option(session: Session, question: Question, option_id: str) -> tuple[str, list[dict], float | None]:
    """Return (text, source_refs, match_score) of the chosen option, or raise ValueError."""
    if option_id == AI_DRAFT_OPTION_ID:
        if question.category in SENSITIVE_CATEGORIES:
            raise ValueError(f"The AI draft can't be used for a {question.category.replace('_', ' ')} question. Please write the answer yourself.")
        ai_answer = find_latest_ai_answer(session, question.id)
        if ai_answer is None:
            raise ValueError("There is no AI draft for this question.")
        return ai_answer.text, ai_answer.source_refs, ai_answer.match_score

    for match in question.retrieved_matches:
        # Reference-only matches (another client's client-specific answer) can never be copied.
        if match["ref_id"] == option_id and match["usable"]:
            return match["answer_text"], [match], match["score"]
    raise ValueError("That answer option is not available for this question. Please pick another one.")


def check_no_other_client(session: Session, question: Question, text: str) -> None:
    """Golden rule 4: an answer may never name another client. The message is for bid managers."""
    rfp = session.get(Rfp, question.rfp_id)
    names = find_other_client_display_names(text, rfp.client_name, get_known_clients())
    if len(names) > 0:
        raise ValueError(
            f"This answer mentions {join_names(names)}, another client. "
            "Edit the text to remove the name, then approve."
        )


def prepare_decision(session: Session, question: Question, decision: dict) -> tuple[str, dict | None]:
    """Check a decision and work out what it would do. Writes nothing.

    Returns (new_status, answer_fields). answer_fields is None for a reject.
    Raises ValueError when the decision is not allowed.
    """
    action = decision.get("action", "")
    option_id = decision.get("option_id") or ""

    if action == REVIEW_DECISION_REJECT:
        return QUESTION_STATUS_REJECTED, None

    if action == REVIEW_DECISION_APPROVE:
        text, source_refs, match_score = find_option(session, question, option_id)
        check_no_other_client(session, question, text)
        answer_fields = {
            "text": text, "origin": ANSWER_ORIGIN_OPTION, "source_refs": source_refs, "match_score": match_score,
        }
        return QUESTION_STATUS_APPROVED, answer_fields

    if action == REVIEW_DECISION_EDIT:
        edited_text = (decision.get("text") or "").strip()
        if edited_text == "":
            raise ValueError("Please type the answer text before saving.")
        check_no_other_client(session, question, edited_text)
        answer_fields = {
            "text": edited_text, "origin": ANSWER_ORIGIN_CUSTOM, "source_refs": [], "match_score": None,
        }
        # No option (or "custom") means the bid manager wrote it from scratch.
        if option_id not in ["", CUSTOM_OPTION_ID]:
            _, source_refs, match_score = find_option(session, question, option_id)
            answer_fields["origin"] = ANSWER_ORIGIN_OPTION
            answer_fields["source_refs"] = source_refs
            answer_fields["match_score"] = match_score
        return QUESTION_STATUS_EDITED_AND_APPROVED, answer_fields

    raise ValueError("That decision is not recognised. Please approve, edit or reject.")


def validate_decision(question_id: int, decision: dict) -> None:
    """Raise ValueError if apply_decision would refuse this decision. Used before resuming a graph."""
    session = SessionLocal()
    try:
        question = session.get(Question, question_id)
        if question is None:
            raise ValueError("We couldn't find this question.")
        prepare_decision(session, question, decision)
    finally:
        session.close()


def apply_decision(question_id: int, decision: dict) -> None:
    """Record the decision: a review row, plus a new answer version unless rejected."""
    reviewer = decision.get("reviewer") or ""

    session = SessionLocal()
    try:
        question = session.get(Question, question_id)
        if question is None:
            raise ValueError("We couldn't find this question.")

        new_status, answer_fields = prepare_decision(session, question, decision)
        if answer_fields is not None:
            # The chat assistant passes origin "chat" so its answers can be told apart.
            if decision.get("origin"):
                answer_fields["origin"] = decision["origin"]
            save_answer(
                session, question, answer_fields["text"], answer_fields["origin"],
                answer_fields["source_refs"], answer_fields["match_score"], reviewer,
            )

        session.add(
            Review(
                question_id=question.id,
                decision=decision["action"],
                chosen_option=decision.get("option_id") or "",
                reviewer=reviewer,
                mark_client_specific=bool(decision.get("mark_client_specific", False)),
            )
        )
        question.status = new_status
        question.needs_human = False
        session.flush()
        # Same transaction: the answer, the review and the RFP status are saved together.
        refresh_rfp_status(session, question.rfp_id)
        session.commit()
        # The learning loop does NOT run here: an answer can still be changed after a click.
        # Final answers are added to the library when the RFP is exported (export_service).
    finally:
        session.close()


def build_source_label(match: dict) -> str:
    return f"{match['title']}, section {match['section']}"


def build_review_options(question: Question) -> dict:
    """The choices shown on the approval card. "Write my own" is added by the frontend, last."""
    is_sensitive = question.category in SENSITIVE_CATEGORIES
    settings = get_settings()
    known_clients = get_known_clients()
    client_name = question.rfp.client_name
    options: list[dict] = []
    reference_only: list[dict] = []

    if not is_sensitive:
        latest_ai_answer = None
        for answer in question.answers:
            if answer.origin == ANSWER_ORIGIN_AI:
                latest_ai_answer = answer  # answers are ordered by version, so the last one wins
        if latest_ai_answer is not None:
            source_count = len(latest_ai_answer.source_refs)
            options.append(
                {
                    "option_id": AI_DRAFT_OPTION_ID,
                    "text": latest_ai_answer.text,
                    "source_label": f"AI draft based on {source_count} sources",
                    "score": None,
                    "ref_id": "",
                    "client_specific": False,
                    "other_client_names": find_other_client_display_names(
                        latest_ai_answer.text, client_name, known_clients
                    ),
                }
            )

    for match in question.retrieved_matches:
        # Weak matches are noise: do not show them at all, not even as references.
        if match["score"] < settings.min_match_score:
            continue
        card_fields = {
            "text": match["answer_text"],
            "source_label": build_source_label(match),
            "score": match["score"],
            "ref_id": match["ref_id"],
            "client_specific": match["client_specific"],
            "other_client_names": find_other_client_display_names(match["answer_text"], client_name, known_clients),
        }
        if match["usable"]:
            options.append({"option_id": match["ref_id"], **card_fields})
        else:
            reference_only.append(card_fields)

    # Never nudge a person towards a weak answer: an option is pre-selected only when it is
    # a very strong match. Otherwise (and always for sensitive topics) "Write my own" is selected.
    default_option_id = CUSTOM_OPTION_ID
    if not is_sensitive and len(options) > 0:
        best_score = options[0]["score"]
        if best_score is not None and best_score >= settings.reuse_match_score:
            default_option_id = options[0]["option_id"]
    return {"options": options, "reference_only": reference_only, "default_option_id": default_option_id}


def refresh_rfp_status(session: Session, rfp_id: int) -> None:
    """completed when nothing waits for a person, otherwise in_review. The caller commits."""
    rfp = session.get(Rfp, rfp_id)
    # While the pipeline is still running, its own steps own the status.
    if rfp is None or rfp.status not in [RFP_STATUS_IN_REVIEW, RFP_STATUS_COMPLETED]:
        return

    was_completed = rfp.status == RFP_STATUS_COMPLETED
    open_statuses = [QUESTION_STATUS_PENDING, QUESTION_STATUS_NEEDS_REVIEW]
    open_question = session.scalars(
        select(Question.id).where(Question.rfp_id == rfp_id, Question.status.in_(open_statuses)).limit(1)
    ).first()
    if open_question is None:
        rfp.status = RFP_STATUS_COMPLETED
        if not was_completed:
            add_completion_message(session, rfp_id)
    else:
        rfp.status = RFP_STATUS_IN_REVIEW


def add_completion_message(session: Session, rfp_id: int) -> None:
    """Tell the bid manager everything is checked. Only once per RFP. The caller commits."""
    already_sent = session.scalars(
        select(ChatMessage.id)
        .where(ChatMessage.rfp_id == rfp_id, ChatMessage.message_type == CHAT_TYPE_COMPLETION)
        .limit(1)
    ).first()
    if already_sent is not None:
        return
    session.add(
        ChatMessage(
            rfp_id=rfp_id,
            role=CHAT_ROLE_ASSISTANT,
            content="Everything is checked. Do you want anything more?",
            message_type=CHAT_TYPE_COMPLETION,
        )
    )
