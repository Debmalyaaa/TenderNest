from fastapi import APIRouter, HTTPException

from app.routers.knowledge_base import open_vector_store_or_503
from app.schemas.sources import SourceDetail
from app.services.knowledge_base_service import get_source_with_context

router = APIRouter(prefix="/sources", tags=["sources"])


# ":path" because ref_ids contain colons and dots, e.g. past_bid:icici_bank_2025:4.2
@router.get("/{ref_id:path}", response_model=SourceDetail)
def get_source(ref_id: str) -> dict:
    source = get_source_with_context(open_vector_store_or_503(), ref_id)
    if source is None:
        raise HTTPException(404, "We couldn't find that source.")
    return source
