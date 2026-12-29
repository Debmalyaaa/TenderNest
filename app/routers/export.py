from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.export_service import (
    EXPORT_FORMATS,
    ExportNotReady,
    RfpNotFound,
    export_rfp,
    find_export_issues,
)

router = APIRouter(prefix="/rfps", tags=["export"])

MEDIA_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".zip": "application/zip",
}


@router.get("/{rfp_id}/export/check")
def check_export(rfp_id: int, db: Session = Depends(get_db)) -> dict:
    """Tells the screen whether the export can start, and what to fix if not."""
    try:
        issues = find_export_issues(db, rfp_id)
    except RfpNotFound:
        raise HTTPException(404, "We couldn't find this RFP.")
    return {"ready": len(issues) == 0, "issues": issues}


@router.get("/{rfp_id}/export")
def export_response(rfp_id: int, format: str = "docx") -> FileResponse:
    if format not in EXPORT_FORMATS:
        raise HTTPException(400, "Choose Word, Excel or both.")
    try:
        file_path = export_rfp(rfp_id, format)
    except RfpNotFound:
        raise HTTPException(404, "We couldn't find this RFP.")
    except ExportNotReady as error:
        raise HTTPException(409, str(error))

    return FileResponse(file_path, media_type=MEDIA_TYPES[file_path.suffix], filename=file_path.name)
