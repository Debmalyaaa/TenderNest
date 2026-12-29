import json
from typing import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.chat_message import ChatMessage
from app.models.rfp import Rfp
from app.schemas.chat import ChatMessageOut, ChatRequest
from app.services import chat_service

router = APIRouter(prefix="/rfps", tags=["chat"])


def get_rfp_or_404(db: Session, rfp_id: int) -> Rfp:
    rfp = db.get(Rfp, rfp_id)
    if rfp is None:
        raise HTTPException(404, "We couldn't find this RFP.")
    return rfp


def make_event(event: dict) -> str:
    """One Server-Sent Event: a "data:" line followed by a blank line."""
    return f"data: {json.dumps(event)}\n\n"


@router.get("/{rfp_id}/chat", response_model=list[ChatMessageOut])
def get_chat_history(rfp_id: int, db: Session = Depends(get_db)) -> list[ChatMessage]:
    get_rfp_or_404(db, rfp_id)
    return list(db.scalars(select(ChatMessage).where(ChatMessage.rfp_id == rfp_id).order_by(ChatMessage.id)))


@router.post("/{rfp_id}/chat")
def send_chat_message(rfp_id: int, body: ChatRequest, db: Session = Depends(get_db)) -> StreamingResponse:
    get_rfp_or_404(db, rfp_id)

    def generate_events() -> Iterator[str]:
        chat_answers_before = chat_service.count_chat_answers(rfp_id)
        for event in chat_service.stream_chat_reply(rfp_id, body.message):
            yield make_event(event)
        # A new "chat" answer version means the UI must reload the questions.
        answer_changed = chat_service.count_chat_answers(rfp_id) > chat_answers_before
        yield make_event({"type": "done", "answer_changed": answer_changed})

    # no-cache and X-Accel-Buffering stop browsers and proxies from holding events back, so each one shows at once.
    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
