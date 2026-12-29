from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.question import Question
from app.schemas.questions import QuestionFullDetail, ReviewRequest
from app.services import review_flow_service
from app.services.review_flow_service import QuestionNotFound, ReviewConflict
from app.services.rfp_service import build_question_dict

router = APIRouter(prefix="/questions", tags=["questions"])

# There are no user accounts yet, so every decision is made by this person.
DEFAULT_REVIEWER = "Bid Manager"


def build_full_detail(question: Question) -> dict:
    # Newest first, so the history panel shows the latest change on top.
    answer_history = sorted(question.answers, key=lambda answer: answer.version, reverse=True)
    review_history = sorted(question.reviews, key=lambda review: review.id, reverse=True)
    return {
        **build_question_dict(question),
        "rfp_id": question.rfp_id,
        "answer_history": [
            {
                "version": answer.version,
                "text": answer.text,
                "origin": answer.origin,
                "approved_by": answer.approved_by,
                "created_at": answer.created_at,
            }
            for answer in answer_history
        ],
        "review_history": [
            {
                "decision": review.decision,
                "chosen_option": review.chosen_option,
                "reviewer": review.reviewer,
                "mark_client_specific": review.mark_client_specific,
                "created_at": review.created_at,
            }
            for review in review_history
        ],
    }


def get_question_or_404(db: Session, question_id: int) -> Question:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(404, "We couldn't find this question.")
    return question


@router.get("/{question_id}", response_model=QuestionFullDetail)
def get_question(question_id: int, db: Session = Depends(get_db)) -> dict:
    return build_full_detail(get_question_or_404(db, question_id))


@router.post("/{question_id}/review", response_model=QuestionFullDetail)
def review_question(question_id: int, body: ReviewRequest, db: Session = Depends(get_db)) -> dict:
    decision = {
        "action": body.action,
        "option_id": body.option_id,
        "text": body.text,
        "mark_client_specific": body.mark_client_specific,
        "reviewer": DEFAULT_REVIEWER,
    }
    try:
        review_flow_service.submit_review(question_id, decision)
    except QuestionNotFound:
        raise HTTPException(404, "We couldn't find this question.")
    except ReviewConflict as error:
        raise HTTPException(409, str(error))
    except ValueError as error:
        raise HTTPException(400, str(error))

    # The decision was saved by other sessions, so drop what this one cached.
    db.expire_all()
    return build_full_detail(get_question_or_404(db, question_id))
