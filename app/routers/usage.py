from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.usage import UsageSummary
from app.services.usage_service import get_usage_summary

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("", response_model=UsageSummary)
def get_usage(db: Session = Depends(get_db)) -> dict:
    return get_usage_summary(db)
