"""Request/response shapes for the /questions endpoints."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.review_options import ReviewOptions
from app.schemas.rfp import QuestionDetail


class ReviewRequest(BaseModel):
    action: Literal["approve", "edit", "reject"]
    option_id: str = ""
    text: str = ""
    mark_client_specific: bool = False


class AnswerHistoryItem(BaseModel):
    version: int
    text: str
    origin: str
    approved_by: str | None
    created_at: datetime


class ReviewHistoryItem(BaseModel):
    decision: str
    chosen_option: str | None
    reviewer: str | None
    mark_client_specific: bool
    created_at: datetime


class QuestionFullDetail(QuestionDetail):
    rfp_id: int
    answer_history: list[AnswerHistoryItem]
    review_history: list[ReviewHistoryItem]
