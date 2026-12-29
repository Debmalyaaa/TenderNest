"""Request/response shapes for the /rfps endpoints."""
from datetime import datetime

from pydantic import BaseModel

from app.schemas.review_options import ReviewOptions


class UploadResponse(BaseModel):
    rfp_id: int


class RenameRequest(BaseModel):
    client_name: str


class QuestionCounts(BaseModel):
    total: int
    done_by_ai: int
    needs_review: int
    resolved: int
    pending: int


class CurrentAnswer(BaseModel):
    text: str
    origin: str
    version: int
    source_refs: list[dict]
    match_score: float | None


class RfpSummary(BaseModel):
    id: int
    client_name: str
    client_industry: str
    file_name: str
    version: int
    parent_rfp_id: int | None
    status: str
    error_message: str | None
    created_at: datetime
    counts: QuestionCounts


class QuestionDetail(BaseModel):
    id: int
    order_no: int
    question_number: str
    section: str
    text: str
    category: str | None
    classifier_confidence: float | None
    status: str
    review_reason: str | None
    retrieved_matches: list[dict]
    current_answer: CurrentAnswer | None
    # Only filled while the question needs review (saves a request per approval card).
    review_options: ReviewOptions | None = None


class RfpDetail(RfpSummary):
    # Set when a revised upload exists, so the UI can link forward.
    newer_version_id: int | None = None
    questions: list[QuestionDetail]
