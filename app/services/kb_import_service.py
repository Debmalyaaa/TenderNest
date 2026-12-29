"""Turns an uploaded PDF or Word document into answer-library entries: read, extract with the AI, store in Chroma."""
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.config import get_settings
from app.database import SessionLocal
from app.models.constants import (
    KB_DOC_TYPE_PAST_BID,
    KB_STATUS_FAILED,
    KB_STATUS_PROCESSING,
    KB_STATUS_READY,
)
from app.models.kb_document import KbDocument
from app.prompts import KB_COMPANY_DOC_PROMPT, KB_PAST_BID_PROMPT
from app.schemas.knowledge_base import ExtractedEntry, ExtractedEntryList
from app.services.ai_client import get_chat_model
from app.services.classifier_service import CATEGORIES, keyword_category
from app.services.knowledge_base_service import get_vector_store, normalize_question
from app.services.parser_service import CONTEXT_TAIL_CHARS, read_document_blocks, split_into_chunks

logger = logging.getLogger(__name__)

APPROVER = "Bid Manager"
NO_ENTRIES_MESSAGE = "We couldn't find any answers in this document. Please check you uploaded the right file."
GENERIC_FAILURE_MESSAGE = "We couldn't read this document. The file may be damaged. Please try another copy."


def extract_entries_from_chunk(chunk: str, previous_tail: str, doc_type: str) -> list[ExtractedEntry]:
    """Ask the fast model for the entries in one chunk (one model call)."""
    if doc_type == KB_DOC_TYPE_PAST_BID:
        prompt = KB_PAST_BID_PROMPT
    else:
        prompt = KB_COMPANY_DOC_PROMPT
    model = get_chat_model(fast=True).with_structured_output(ExtractedEntryList, method="function_calling")
    user_text = f"Previous text (context only):\n{previous_tail}\n\nText to extract from:\n{chunk}"
    result = model.invoke([SystemMessage(content=prompt), HumanMessage(content=user_text)])
    if result is None:  # some providers return nothing when function calling fails
        return []
    return result.entries


def extract_entries(chunks: list[str], doc_type: str) -> list[ExtractedEntry]:
    """One model call per chunk, at most AI_MAX_CONCURRENCY at a time. Entries keep the file order."""
    # Each chunk gets the end of the one before it, so an entry cut in two is not lost.
    previous_tails = [""] + [chunk[-CONTEXT_TAIL_CHARS:] for chunk in chunks[:-1]]
    with ThreadPoolExecutor(max_workers=get_settings().ai_max_concurrency) as executor:
        entries_per_chunk = executor.map(extract_entries_from_chunk, chunks, previous_tails, [doc_type] * len(chunks))
        return [entry for entries in entries_per_chunk for entry in entries]


def clean_entries(entries: list[ExtractedEntry]) -> list[ExtractedEntry]:
    """Drop empty and duplicate entries and fix the category."""
    kept: dict[str, ExtractedEntry] = {}
    for entry in entries:
        entry.question = " ".join(entry.question.split())
        entry.answer = entry.answer.strip()
        question_key = normalize_question(entry.question)
        if question_key == "" or entry.answer == "":
            continue

        # Keyword rules first, like the classifier: a price must never be tagged "general".
        entry.category = keyword_category(entry.question) or entry.category.strip().lower()
        if entry.category not in CATEGORIES:
            entry.category = "general"

        # A duplicate is usually the same entry seen twice at a chunk border. The longer copy is the complete one.
        if question_key not in kept or len(entry.answer) > len(kept[question_key].answer):
            kept[question_key] = entry
    return list(kept.values())


def build_chroma_documents(kb_document: KbDocument, entries: list[ExtractedEntry]) -> tuple[list[Document], list[str]]:
    """Chroma documents with the same metadata keys the whole app reads, plus kb_document_id."""
    is_past_bid = kb_document.doc_type == KB_DOC_TYPE_PAST_BID
    if is_past_bid:
        title = f"Past bid: {kb_document.client_name} {kb_document.doc_date[:4]}"
    else:
        title = f"Company doc: {kb_document.title}"

    documents: list[Document] = []
    ids: list[str] = []
    for number, entry in enumerate(entries, start=1):
        metadata = {
            "source_type": kb_document.doc_type,
            "title": title,
            "section": entry.section or str(number),
            "client": kb_document.client_name,
            "industry": kb_document.client_industry,
            "category": entry.category,
            "date": kb_document.doc_date,
            "approver": APPROVER,
            "version": 1,
            "superseded": False,
            "client_specific": False,
            "answer_text": entry.answer,
            "normalized_question": "",
            "kb_document_id": kb_document.id,
        }
        if is_past_bid:
            # Price answers belong to one client, so they are never reused for another.
            metadata["client_specific"] = entry.client_specific or entry.category == "pricing"
            metadata["normalized_question"] = normalize_question(entry.question)
            # Past bids embed the question only; the answer stays in the metadata.
            page_content = entry.question
        else:
            metadata["section"] = str(number)
            page_content = entry.question + "\n" + entry.answer
        documents.append(Document(page_content=page_content, metadata=metadata))
        ids.append(f"{kb_document.doc_type}:{kb_document.id}:{number}")
    return documents, ids


def import_kb_document(kb_document_id: int, vector_store: Chroma | None = None) -> None:
    """Runs in a background task. Never raises: problems are saved on the document as 'failed'."""
    session = SessionLocal()
    try:
        kb_document = session.get(KbDocument, kb_document_id)
        try:
            blocks = read_document_blocks(kb_document.file_path)
            chunks = split_into_chunks(blocks)
            entries = clean_entries(extract_entries(chunks, kb_document.doc_type))
            if len(entries) == 0:
                raise ValueError(NO_ENTRIES_MESSAGE)

            documents, ids = build_chroma_documents(kb_document, entries)
            if vector_store is None:
                vector_store = get_vector_store()
            vector_store.add_documents(documents=documents, ids=ids)
            kb_document.status = KB_STATUS_READY
            kb_document.entry_count = len(entries)
        except Exception as error:
            logger.exception("Importing knowledge-base document %s failed", kb_document_id)
            kb_document.status = KB_STATUS_FAILED
            # ValueErrors are our own readable messages (no text, no entries); the rest stay in the log.
            if type(error) is ValueError:
                kb_document.error_message = str(error)
            else:
                kb_document.error_message = GENERIC_FAILURE_MESSAGE
        session.commit()
    finally:
        session.close()


def delete_kb_document(session, kb_document: KbDocument, vector_store: Chroma) -> None:
    """Remove the document's library entries, its uploaded file and its row."""
    vector_store.delete(where={"kb_document_id": kb_document.id})
    Path(kb_document.file_path).unlink(missing_ok=True)
    session.delete(kb_document)
    session.commit()


def mark_stuck_kb_documents_as_failed() -> None:
    """At startup: a restart killed any import that was running."""
    session = SessionLocal()
    try:
        stuck_documents = session.scalars(select(KbDocument).where(KbDocument.status == KB_STATUS_PROCESSING))
        for kb_document in stuck_documents:
            kb_document.status = KB_STATUS_FAILED
            kb_document.error_message = "Server restarted while reading this document. Please upload it again."
        session.commit()
    finally:
        session.close()
