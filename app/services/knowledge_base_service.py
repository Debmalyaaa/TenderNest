"""Builds and manages the knowledge base (the Chroma collection of approved answers)."""
import re
from datetime import date
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from sqlalchemy import select

from app.config import CHROMA_DIR
from app.database import SessionLocal
from app.models.constants import KB_DOC_TYPE_PAST_BID, KB_STATUS_READY
from app.models.kb_document import KbDocument
from app.services.ai_client import get_embeddings
from app.services.client_names import GENERIC_WORDS

COLLECTION_NAME = "approved_answers"


def get_vector_store(embeddings: Embeddings | None = None, persist_directory: Path | None = None) -> Chroma:
    """Open the Chroma collection. Tests pass a fake embedding and a temp folder."""
    if embeddings is None:
        embeddings = get_embeddings()
    if persist_directory is None:
        persist_directory = CHROMA_DIR
    persist_directory.mkdir(parents=True, exist_ok=True)

    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(persist_directory),
        # Cosine distance: 0 means identical text, bigger means less similar.
        collection_metadata={"hnsw:space": "cosine"},
    )


def normalize_question(text: str) -> str:
    """Lowercase, remove punctuation and extra spaces, so equal questions compare equal."""
    lowered = text.lower()
    without_punctuation = re.sub(r"[^a-z0-9\s]", "", lowered)
    return re.sub(r"\s+", " ", without_punctuation).strip()


def get_knowledge_base_stats(vector_store: Chroma | None = None) -> dict:
    """Count documents in the collection, in total and per source type."""
    if vector_store is None:
        vector_store = get_vector_store()

    all_metadata = vector_store.get(include=["metadatas"])["metadatas"]
    stats = {"documents": len(all_metadata), "past_bid": 0, "company_doc": 0, "approved_in_app": 0}
    for metadata in all_metadata:
        source_type = metadata["source_type"]
        stats[source_type] = stats.get(source_type, 0) + 1
    return stats


def add_approved_answer(
    question,
    answer,
    rfp,
    mark_client_specific: bool,
    vector_store: Chroma | None = None,
) -> bool:
    """Learning loop: add a final approved answer to the library, and retire older ones it replaces.

    Returns False when the answer is already in the library (exporting twice adds nothing new).
    """
    if vector_store is None:
        vector_store = get_vector_store()

    document_id = f"approved_in_app:{question.id}:v{answer.version}"
    if len(vector_store.get(ids=[document_id])["ids"]) > 0:
        return False

    normalized = normalize_question(question.text)

    # Find live entries for the same question. Chroma cannot compare text ignoring case,
    # so the client is checked here in Python.
    same_question = vector_store.get(
        where={"$and": [{"normalized_question": normalized}, {"superseded": False}]},
        include=["documents", "metadatas"],
    )
    old_documents: list[Document] = []
    old_ids: list[str] = []
    for old_id, old_text, old_metadata in zip(same_question["ids"], same_question["documents"], same_question["metadatas"]):
        if old_metadata["client"].lower() == rfp.client_name.lower():
            # Chroma has no public metadata-only update, so update_documents re-embeds these few entries.
            old_documents.append(Document(page_content=old_text, metadata={**old_metadata, "superseded": True}))
            old_ids.append(old_id)
    if len(old_ids) > 0:
        vector_store.update_documents(ids=old_ids, documents=old_documents)

    metadata = {
        "source_type": "approved_in_app",
        "title": f"Approved answer: {rfp.client_name} {rfp.created_at.year}",
        "section": question.question_number or str(question.order_no),
        "client": rfp.client_name,
        "industry": rfp.client_industry or "",
        "category": question.category or "",
        "date": date.today().isoformat(),
        "approver": answer.approved_by or "",
        "version": answer.version,
        "superseded": False,
        "client_specific": question.category == "pricing" or mark_client_specific,
        "answer_text": answer.text,
        "normalized_question": normalized,
    }
    new_document = Document(page_content=question.text, metadata=metadata)
    vector_store.add_documents(documents=[new_document], ids=[document_id])
    return True


def get_known_clients() -> list[dict]:
    """List every client that has a finished past bid: name, aliases and industry.

    A client uploaded twice (or with different capital letters) is one entry, with the aliases merged.
    """
    session = SessionLocal()
    try:
        past_bids = session.scalars(
            select(KbDocument)
            .where(KbDocument.doc_type == KB_DOC_TYPE_PAST_BID, KbDocument.status == KB_STATUS_READY)
            .order_by(KbDocument.id)
        ).all()
    finally:
        session.close()

    clients: dict[str, dict] = {}
    for past_bid in past_bids:
        name = past_bid.client_name
        # The name without words like "Bank" is how people usually say it: "ICICI Bank" -> "ICICI".
        short_name = " ".join(word for word in name.split() if word.lower() not in GENERIC_WORDS)
        new_aliases = [name] + past_bid.client_aliases.split(",") + [short_name]

        client = clients.setdefault(name.lower(), {"name": name, "aliases": [], "industry": ""})
        if client["industry"] == "":
            client["industry"] = past_bid.client_industry
        for alias in new_aliases:
            alias = alias.strip()
            already_listed = alias.lower() in [existing.lower() for existing in client["aliases"]]
            # Names under 3 characters would match too much ordinary text.
            if len(alias) >= 3 and not already_listed:
                client["aliases"].append(alias)
    return list(clients.values())


MAX_CONTEXT_ITEMS = 5


def get_source_with_context(vector_store: Chroma, ref_id: str) -> dict | None:
    """One knowledge-base entry plus up to 5 other entries of the same document. None if not found."""
    found = vector_store.get(ids=[ref_id], include=["metadatas"])
    if len(found["ids"]) == 0:
        return None
    metadata = found["metadatas"][0]

    siblings = vector_store.get(where={"title": metadata["title"]}, include=["metadatas"])
    context = []
    for sibling_id, sibling in zip(siblings["ids"], siblings["metadatas"]):
        if sibling_id == ref_id or sibling["superseded"]:
            continue
        context.append({"section": sibling["section"], "text": sibling["answer_text"]})
    # Plain text order of the section labels is good enough for a preview.
    context.sort(key=lambda item: item["section"])

    return {
        "ref_id": ref_id,
        "title": metadata["title"],
        "section": metadata["section"],
        "client": metadata["client"],
        "category": metadata["category"],
        "text": metadata["answer_text"],
        "context": context[:MAX_CONTEXT_ITEMS],
    }
