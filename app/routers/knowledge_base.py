import logging
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from langchain_chroma import Chroma
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.constants import KB_DOC_TYPE_COMPANY_DOC, KB_DOC_TYPE_PAST_BID, KB_STATUS_PROCESSING
from app.models.kb_document import KbDocument
from app.routers.rfps import save_uploaded_file
from app.schemas.knowledge_base import KbDocumentOut, KbEntryOut, KnowledgeBaseStats
from app.services.kb_import_service import delete_kb_document, import_kb_document
from app.services.knowledge_base_service import get_knowledge_base_stats, get_vector_store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/knowledge-base", tags=["knowledge-base"])


def open_vector_store_or_503() -> Chroma:
    """Opening the store needs the embedding model; explain clearly if it is not set up."""
    try:
        return get_vector_store()
    except RuntimeError:
        logger.warning("Embeddings are not configured", exc_info=True)
        raise HTTPException(
            503,
            "The answer library isn't available right now. Please ask your administrator to check the AI settings.",
        )


def find_kb_document_or_404(db: Session, kb_document_id: int) -> KbDocument:
    kb_document = db.get(KbDocument, kb_document_id)
    if kb_document is None:
        raise HTTPException(404, "We couldn't find this document.")
    return kb_document


@router.get("/stats", response_model=KnowledgeBaseStats)
def knowledge_base_stats() -> KnowledgeBaseStats:
    vector_store = open_vector_store_or_503()
    return KnowledgeBaseStats(**get_knowledge_base_stats(vector_store))


@router.get("/documents", response_model=list[KbDocumentOut])
def list_kb_documents(db: Session = Depends(get_db)) -> list[KbDocument]:
    return db.scalars(select(KbDocument).order_by(KbDocument.created_at.desc(), KbDocument.id.desc())).all()


@router.post("/documents", response_model=KbDocumentOut)
def upload_kb_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    doc_type: str = Form(...),
    title: str = Form(""),
    client_name: str = Form(""),
    client_aliases: str = Form(""),
    client_industry: str = Form(""),
    doc_date: str = Form(""),
    db: Session = Depends(get_db),
) -> KbDocument:
    # Fail early (before saving the file) if the library cannot be used.
    open_vector_store_or_503()
    if doc_type not in [KB_DOC_TYPE_PAST_BID, KB_DOC_TYPE_COMPANY_DOC]:
        raise HTTPException(400, "Please choose the document type: past bid response or company document.")
    if doc_type == KB_DOC_TYPE_PAST_BID and client_name.strip() == "":
        raise HTTPException(400, "Please enter the client name.")

    doc_date = doc_date.strip()
    if doc_date == "":
        doc_date = date.today().isoformat()
    try:
        date.fromisoformat(doc_date)
    except ValueError:
        raise HTTPException(400, "Please enter the date as year-month-day, for example 2025-03-10.")

    safe_name, file_path = save_uploaded_file(file)

    kb_document = KbDocument(file_name=safe_name, file_path=str(file_path), doc_type=doc_type, doc_date=doc_date)
    if doc_type == KB_DOC_TYPE_PAST_BID:
        kb_document.client_name = client_name.strip()
        kb_document.client_industry = client_industry.strip()
        kb_document.client_aliases = ", ".join(name.strip() for name in client_aliases.split(",") if name.strip() != "")
    else:
        # Company documents belong to no client; the title defaults to the file name.
        kb_document.title = title.strip() or safe_name
    db.add(kb_document)
    db.commit()

    background_tasks.add_task(import_kb_document, kb_document.id)
    return kb_document


@router.get("/documents/{kb_document_id}/entries", response_model=list[KbEntryOut])
def list_kb_document_entries(kb_document_id: int, db: Session = Depends(get_db)) -> list[dict]:
    kb_document = find_kb_document_or_404(db, kb_document_id)
    vector_store = open_vector_store_or_503()
    found = vector_store.get(where={"kb_document_id": kb_document.id}, include=["documents", "metadatas"])

    entries = []
    for ref_id, page_content, metadata in zip(found["ids"], found["documents"], found["metadatas"]):
        entries.append(
            {
                "ref_id": ref_id,
                "section": metadata["section"],
                # A past bid embeds the question; a company doc embeds "heading\ntext".
                "question": page_content.split("\n", 1)[0],
                "answer": metadata["answer_text"],
                "category": metadata["category"],
                "client_specific": metadata["client_specific"],
            }
        )
    # Ids end with the entry's position in the file.
    entries.sort(key=lambda entry: int(entry["ref_id"].rsplit(":", 1)[1]))
    return entries


@router.delete("/documents/{kb_document_id}")
def delete_kb_document_endpoint(kb_document_id: int, db: Session = Depends(get_db)) -> dict:
    kb_document = find_kb_document_or_404(db, kb_document_id)
    # The background import is still writing to this document.
    if kb_document.status == KB_STATUS_PROCESSING:
        raise HTTPException(409, "This document is still being read. Please wait until it finishes.")

    delete_kb_document(db, kb_document, open_vector_store_or_503())
    return {"deleted": True}
