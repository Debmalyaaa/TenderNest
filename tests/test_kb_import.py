"""Knowledge-base upload: import, known clients, delete and the endpoints. Fake models, no network."""
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient

from app.main_app import app
from app.models.kb_document import KbDocument
from app.routers import knowledge_base as knowledge_base_router
from app.routers import rfps as rfps_router
from app.schemas.knowledge_base import ExtractedEntry
from app.services import kb_import_service
# Imported here, before the autouse fixture swaps it for the JSON-fixture version.
from app.services.knowledge_base_service import get_known_clients, get_vector_store

client = TestClient(app)

EXPECTED_METADATA_KEYS = {
    "source_type", "title", "section", "client", "industry", "category", "date", "approver", "version",
    "superseded", "client_specific", "answer_text", "normalized_question", "kb_document_id",
}


def entry(question: str, answer: str, section: str = "", category: str = "general", client_specific: bool = False) -> ExtractedEntry:
    return ExtractedEntry(section=section, question=question, answer=answer, category=category, client_specific=client_specific)


def make_docx(path: Path, text: str = "Some text the fake AI will ignore.") -> Path:
    document = docx.Document()
    document.add_paragraph(text)
    document.save(str(path))
    return path


def make_kb_document(db_session, tmp_path, doc_type="past_bid", status="processing", **fields) -> KbDocument:
    values = {
        "file_name": "bid.docx", "file_path": str(make_docx(tmp_path / "bid.docx")), "doc_type": doc_type,
        "client_name": "ICICI Bank", "client_industry": "banking", "doc_date": "2025-03-10", "status": status,
    }
    kb_document = KbDocument(**{**values, **fields})
    db_session.add(kb_document)
    db_session.commit()
    return kb_document


@pytest.fixture
def empty_store(fake_embeddings, tmp_path):
    return get_vector_store(embeddings=fake_embeddings, persist_directory=tmp_path / "chroma")


def fake_extraction(monkeypatch, entries: list[ExtractedEntry]) -> None:
    monkeypatch.setattr(kb_import_service, "extract_entries_from_chunk", lambda chunk, tail, doc_type: entries)


def test_past_bid_import(db_session, tmp_path, empty_store, monkeypatch) -> None:
    fake_extraction(monkeypatch, [
        entry("What is your backup schedule?", "We back up daily.", section="2.1"),
        entry("Provide your annual fee.", "Rs 10 lakh.", section="3.1", category="pricing"),
        entry("Describe the team.", "A team of 10.", section="", category="nonsense"),
        entry("Unanswered question?", "   ", section="9.9"),
        # The same question seen twice (chunk border): the cut-off first copy loses to the complete one.
        entry("What is your backup schedule?", "We back up daily to two sites.", section="2.1"),
    ])
    kb_document = make_kb_document(db_session, tmp_path)

    kb_import_service.import_kb_document(kb_document.id, empty_store)

    db_session.refresh(kb_document)
    assert kb_document.status == "ready"
    assert kb_document.entry_count == 3
    found = empty_store.get(include=["documents", "metadatas"])
    by_id = {ref_id: (text, metadata) for ref_id, text, metadata in zip(found["ids"], found["documents"], found["metadatas"])}
    assert sorted(by_id) == [f"past_bid:{kb_document.id}:{n}" for n in (1, 2, 3)]

    text, metadata = by_id[f"past_bid:{kb_document.id}:1"]
    assert text == "What is your backup schedule?"  # past bids embed the question only
    assert set(metadata) == EXPECTED_METADATA_KEYS
    assert metadata["answer_text"] == "We back up daily to two sites."
    assert metadata["title"] == "Past bid: ICICI Bank 2025"
    assert metadata["client"] == "ICICI Bank"
    assert metadata["industry"] == "banking"
    assert metadata["date"] == "2025-03-10"
    assert metadata["approver"] == "Bid Manager"
    assert metadata["section"] == "2.1"
    assert metadata["normalized_question"] == "what is your backup schedule"
    assert metadata["client_specific"] is False
    assert metadata["kb_document_id"] == kb_document.id

    # Pricing is always client-specific, even when the AI said it is not.
    assert by_id[f"past_bid:{kb_document.id}:2"][1]["client_specific"] is True
    # A missing section becomes the entry number; an unknown category becomes "general".
    assert by_id[f"past_bid:{kb_document.id}:3"][1]["section"] == "3"
    assert by_id[f"past_bid:{kb_document.id}:3"][1]["category"] == "general"


def test_company_doc_import(db_session, tmp_path, empty_store, monkeypatch) -> None:
    fake_extraction(monkeypatch, [
        entry("Company overview", "ABC Technologies was founded in 2008.", client_specific=True),
        entry("Support hours", "24x7 support."),
    ])
    kb_document = make_kb_document(
        db_session, tmp_path, doc_type="company_doc", title="Company profile", client_name="", client_industry=""
    )

    kb_import_service.import_kb_document(kb_document.id, empty_store)

    db_session.refresh(kb_document)
    assert kb_document.status == "ready"
    found = empty_store.get(include=["documents", "metadatas"])
    by_id = {ref_id: (text, metadata) for ref_id, text, metadata in zip(found["ids"], found["documents"], found["metadatas"])}
    text, metadata = by_id[f"company_doc:{kb_document.id}:1"]
    assert text == "Company overview\nABC Technologies was founded in 2008."  # heading + text
    assert set(metadata) == EXPECTED_METADATA_KEYS
    assert metadata["title"] == "Company doc: Company profile"
    assert metadata["client"] == ""
    assert metadata["client_specific"] is False  # company docs are never client-specific
    assert metadata["section"] == "1"
    assert metadata["normalized_question"] == ""


def test_import_failures_have_plain_messages(db_session, tmp_path, empty_store, monkeypatch) -> None:
    fake_extraction(monkeypatch, [])
    no_entries = make_kb_document(db_session, tmp_path)
    kb_import_service.import_kb_document(no_entries.id, empty_store)
    db_session.refresh(no_entries)
    assert no_entries.status == "failed"
    assert no_entries.error_message == kb_import_service.NO_ENTRIES_MESSAGE

    no_text = make_kb_document(db_session, tmp_path, file_path=str(make_docx(tmp_path / "blank.docx", text="")))
    kb_import_service.import_kb_document(no_text.id, empty_store)
    db_session.refresh(no_text)
    assert no_text.status == "failed"
    assert "no text" in no_text.error_message

    def break_the_model(chunk, tail, doc_type):
        raise RuntimeError("429 rate limit from the provider")

    monkeypatch.setattr(kb_import_service, "extract_entries_from_chunk", break_the_model)
    model_down = make_kb_document(db_session, tmp_path)
    kb_import_service.import_kb_document(model_down.id, empty_store)
    db_session.refresh(model_down)
    assert model_down.status == "failed"
    assert model_down.error_message == kb_import_service.GENERIC_FAILURE_MESSAGE  # the real error stays in the log
    assert empty_store.get()["ids"] == []


def test_known_clients_come_from_ready_past_bids(db_session, tmp_path) -> None:
    make_kb_document(db_session, tmp_path, status="ready", client_name="ICICI Bank", client_aliases="ICICI Bank, I-Sec")
    make_kb_document(db_session, tmp_path, status="ready", client_name="icici bank", client_aliases="ICICI, IB", client_industry="")
    make_kb_document(db_session, tmp_path, status="ready", client_name="Globex Retail", client_industry="retail")
    make_kb_document(db_session, tmp_path, status="ready", client_name="Ed", client_industry="retail")
    make_kb_document(db_session, tmp_path, status="failed", client_name="Broken Bank")
    make_kb_document(db_session, tmp_path, status="ready", doc_type="company_doc", client_name="")

    clients = {found["name"]: found for found in get_known_clients()}

    assert list(clients) == ["ICICI Bank", "Globex Retail", "Ed"]  # one per client, case-insensitive
    # Name + the user's names + the automatic short name; "IB" is too short to be useful.
    assert clients["ICICI Bank"]["aliases"] == ["ICICI Bank", "I-Sec", "ICICI"]
    assert clients["ICICI Bank"]["industry"] == "banking"
    assert clients["Globex Retail"]["aliases"] == ["Globex Retail", "Globex"]
    assert clients["Ed"]["aliases"] == []  # too short to match safely


def test_delete_removes_entries_file_and_row(db_session, tmp_path, empty_store, monkeypatch) -> None:
    monkeypatch.setattr(knowledge_base_router, "get_vector_store", lambda: empty_store)
    fake_extraction(monkeypatch, [entry("What is your backup schedule?", "We back up daily.")])
    kept = make_kb_document(db_session, tmp_path, client_name="Axis Bank", file_path=str(make_docx(tmp_path / "kept.docx")))
    deleted = make_kb_document(db_session, tmp_path)
    processing = make_kb_document(db_session, tmp_path, status="processing")
    kb_import_service.import_kb_document(kept.id, empty_store)
    kb_import_service.import_kb_document(deleted.id, empty_store)
    assert len(empty_store.get()["ids"]) == 2

    response = client.delete(f"/knowledge-base/documents/{deleted.id}")

    assert response.status_code == 200
    assert empty_store.get()["ids"] == [f"past_bid:{kept.id}:1"]
    assert not Path(deleted.file_path).exists()
    assert [item["id"] for item in client.get("/knowledge-base/documents").json()] == [processing.id, kept.id]
    assert client.delete(f"/knowledge-base/documents/{deleted.id}").status_code == 404

    assert client.delete(f"/knowledge-base/documents/{processing.id}").status_code == 409


def test_entries_endpoint_lists_the_document_in_order(db_session, tmp_path, empty_store, monkeypatch) -> None:
    monkeypatch.setattr(knowledge_base_router, "get_vector_store", lambda: empty_store)
    fake_extraction(monkeypatch, [entry(f"Question number {n}?", f"Answer {n}.", section=f"1.{n}") for n in range(1, 12)])
    kb_document = make_kb_document(db_session, tmp_path)
    kb_import_service.import_kb_document(kb_document.id, empty_store)

    response = client.get(f"/knowledge-base/documents/{kb_document.id}/entries")

    entries = response.json()
    assert [item["section"] for item in entries] == [f"1.{n}" for n in range(1, 12)]  # 10 comes after 9
    assert entries[0] == {
        "ref_id": f"past_bid:{kb_document.id}:1", "section": "1.1", "question": "Question number 1?",
        "answer": "Answer 1.", "category": "general", "client_specific": False,
    }
    assert client.get("/knowledge-base/documents/9999/entries").status_code == 404


@pytest.fixture
def upload_setup(db_session, tmp_path, empty_store, monkeypatch):
    """Uploads go to a temp folder, and the background import does nothing."""
    monkeypatch.setattr(rfps_router, "UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(knowledge_base_router, "get_vector_store", lambda: empty_store)
    started = []
    monkeypatch.setattr(knowledge_base_router, "import_kb_document", lambda kb_document_id: started.append(kb_document_id))
    return started


def upload(fields: dict, name: str = "bid.docx", content: bytes = b"data"):
    return client.post("/knowledge-base/documents", data=fields, files={"file": (name, content)})


def test_upload_validation(upload_setup) -> None:
    assert upload({"doc_type": "memo"}).status_code == 400
    missing_client = upload({"doc_type": "past_bid"})
    assert missing_client.status_code == 400
    assert missing_client.json()["detail"] == "Please enter the client name."
    assert upload({"doc_type": "past_bid", "client_name": "HSBC", "doc_date": "10/03/2025"}).status_code == 400
    assert upload({"doc_type": "company_doc"}, name="notes.txt").status_code == 400
    assert upload({"doc_type": "company_doc"}, content=b"").status_code == 400
    assert client.get("/knowledge-base/documents").json() == []
    assert upload_setup == []


def test_upload_past_bid_and_company_doc(upload_setup) -> None:
    past_bid = upload({
        "doc_type": "past_bid", "client_name": " HSBC ", "client_aliases": "HSBC UK, , H.S.B.C",
        "client_industry": "banking", "doc_date": "2025-03-10", "title": "ignored",
    })
    assert past_bid.status_code == 200
    body = past_bid.json()
    assert (body["client_name"], body["client_aliases"], body["title"]) == ("HSBC", "HSBC UK, H.S.B.C", "")
    assert body["status"] == "processing"

    # Company docs: the title defaults to the file name, the date to today, and no client is stored.
    company_doc = upload({"doc_type": "company_doc", "client_name": "Ignored"}, name="company profile.docx").json()
    assert company_doc["title"] == "company_profile.docx"
    assert company_doc["client_name"] == ""
    assert company_doc["doc_date"] != ""

    assert upload_setup == [body["id"], company_doc["id"]]
    assert [item["id"] for item in client.get("/knowledge-base/documents").json()] == [company_doc["id"], body["id"]]


def test_upload_without_embeddings_returns_503(monkeypatch) -> None:
    def fail_with_missing_key():
        raise RuntimeError("AI_KEY is not set in .env")

    monkeypatch.setattr(knowledge_base_router, "get_vector_store", fail_with_missing_key)
    response = upload({"doc_type": "company_doc"})
    assert response.status_code == 503
    assert "answer library isn't available" in response.json()["detail"]


def test_stuck_documents_are_marked_failed_at_startup(db_session, tmp_path) -> None:
    stuck = make_kb_document(db_session, tmp_path, status="processing")
    done = make_kb_document(db_session, tmp_path, status="ready")

    kb_import_service.mark_stuck_kb_documents_as_failed()

    db_session.expire_all()
    assert db_session.get(KbDocument, stuck.id).status == "failed"
    assert "restarted" in db_session.get(KbDocument, stuck.id).error_message
    assert db_session.get(KbDocument, done.id).status == "ready"
