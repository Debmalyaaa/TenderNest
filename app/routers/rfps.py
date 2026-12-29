import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import UPLOADS_DIR
from app.database import get_db
from app.models.rfp import Rfp
from app.schemas.rfp import RenameRequest, RfpDetail, RfpSummary, UploadResponse
from app.services.pipeline_service import PROCESSING_STATUSES, run_rfp_pipeline
from app.services.rfp_service import (
    build_question_dict,
    count_questions,
    delete_rfp_with_versions,
    get_version_chain,
    make_safe_file_name,
)

router = APIRouter(prefix="/rfps", tags=["rfps"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = [".pdf", ".docx"]


def build_summary(rfp: Rfp) -> dict:
    return {
        "id": rfp.id,
        "client_name": rfp.client_name,
        "client_industry": rfp.client_industry,
        "file_name": rfp.file_name,
        "version": rfp.version,
        "parent_rfp_id": rfp.parent_rfp_id,
        "status": rfp.status,
        "error_message": rfp.error_message,
        "created_at": rfp.created_at,
        "counts": count_questions(rfp.questions),
    }


def save_uploaded_file(file: UploadFile) -> tuple[str, Path]:
    """Check an uploaded file and store it. Returns (safe file name, saved path)."""
    safe_name = make_safe_file_name(file.filename or "")
    if Path(safe_name).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Please upload a PDF (.pdf) or Word (.docx) file.")

    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) == 0:
        raise HTTPException(400, "That file is empty. Please choose another one.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(400, "That file is larger than 20 MB. Please upload a smaller one.")

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    file_path = UPLOADS_DIR / f"{uuid.uuid4().hex}_{safe_name}"
    file_path.write_bytes(content)
    return safe_name, file_path


@router.post("", response_model=UploadResponse)
def upload_rfp(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    client_name: str = Form(...),
    client_industry: str = Form(""),
    db: Session = Depends(get_db),
) -> UploadResponse:
    if client_name.strip() == "":
        raise HTTPException(400, "Please enter the client name.")
    safe_name, file_path = save_uploaded_file(file)

    rfp = Rfp(
        client_name=client_name.strip(),
        client_industry=client_industry.strip(),
        file_name=safe_name,
        file_path=str(file_path),
    )
    db.add(rfp)
    db.commit()

    background_tasks.add_task(run_rfp_pipeline, rfp.id)
    return UploadResponse(rfp_id=rfp.id)


@router.post("/{rfp_id}/versions", response_model=UploadResponse)
def upload_new_version(
    rfp_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> UploadResponse:
    parent = db.get(Rfp, rfp_id)
    if parent is None:
        raise HTTPException(404, "We couldn't find this RFP.")
    if parent.status in PROCESSING_STATUSES:
        raise HTTPException(409, "This RFP is still being processed. Please wait until it finishes.")
    safe_name, file_path = save_uploaded_file(file)

    new_rfp = Rfp(
        client_name=parent.client_name,
        client_industry=parent.client_industry,
        file_name=safe_name,
        file_path=str(file_path),
        version=parent.version + 1,
        parent_rfp_id=parent.id,
    )
    db.add(new_rfp)
    db.commit()

    background_tasks.add_task(run_rfp_pipeline, new_rfp.id)
    return UploadResponse(rfp_id=new_rfp.id)


@router.get("", response_model=list[RfpSummary])
def list_rfps(db: Session = Depends(get_db)) -> list[dict]:
    # Only the latest version of each RFP: hide any RFP that a newer version points at.
    has_newer_version = select(Rfp.parent_rfp_id).where(Rfp.parent_rfp_id.is_not(None))
    rfps = db.scalars(
        select(Rfp).where(Rfp.id.not_in(has_newer_version)).order_by(Rfp.created_at.desc(), Rfp.id.desc())
    ).all()
    return [build_summary(rfp) for rfp in rfps]


@router.get("/{rfp_id}", response_model=RfpDetail)
def get_rfp(rfp_id: int, db: Session = Depends(get_db)) -> dict:
    rfp = db.get(Rfp, rfp_id)
    if rfp is None:
        raise HTTPException(404, "We couldn't find this RFP.")

    question_details = [build_question_dict(question) for question in rfp.questions]
    newer_version_id = db.scalars(select(Rfp.id).where(Rfp.parent_rfp_id == rfp_id).order_by(Rfp.id.desc())).first()
    return {**build_summary(rfp), "newer_version_id": newer_version_id, "questions": question_details}


@router.patch("/{rfp_id}", response_model=RfpSummary)
def rename_rfp(rfp_id: int, request: RenameRequest, db: Session = Depends(get_db)) -> dict:
    """Change the client name. Earlier versions are renamed too, so they stay one RFP."""
    rfp = db.get(Rfp, rfp_id)
    if rfp is None:
        raise HTTPException(404, "We couldn't find this RFP.")
    new_name = request.client_name.strip()
    if new_name == "":
        raise HTTPException(400, "Please enter the client name.")
    if rfp.status in PROCESSING_STATUSES:
        raise HTTPException(409, "This RFP is still being processed. Please wait until it finishes.")

    for version in get_version_chain(db, rfp):
        version.client_name = new_name
    db.commit()
    return build_summary(rfp)


@router.delete("/{rfp_id}")
def delete_rfp(rfp_id: int, db: Session = Depends(get_db)) -> dict:
    """Delete the RFP, its earlier versions, questions, answers, chat and uploaded file."""
    rfp = db.get(Rfp, rfp_id)
    if rfp is None:
        raise HTTPException(404, "We couldn't find this RFP.")
    # Deleting mid-processing would pull rows out from under the background pipeline.
    if rfp.status in PROCESSING_STATUSES:
        raise HTTPException(409, "This RFP is still being processed. Please wait until it finishes.")

    delete_rfp_with_versions(db, rfp)
    return {"deleted": True}
