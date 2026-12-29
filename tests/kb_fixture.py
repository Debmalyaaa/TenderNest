"""Test-only helper: builds Chroma documents from the JSON files in tests/fixtures/knowledge_base/.

The app itself no longer reads JSON. Real entries come from uploaded documents (kb_import_service).
"""
import json
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from app.services.knowledge_base_service import normalize_question

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "knowledge_base"


def read_json_files(folder: Path) -> list[tuple[str, dict]]:
    """Return (file name without .json, content) for every JSON file, in a fixed order."""
    return [(path.stem, json.loads(path.read_text(encoding="utf-8"))) for path in sorted(folder.glob("*.json"))]


def build_documents_from_fixtures() -> tuple[list[Document], list[str]]:
    """Turn the fixture JSON files into Chroma documents plus a stable id for each."""
    documents: list[Document] = []
    ids: list[str] = []

    # Past bids: embed the question only, keep the answer in metadata.
    for file_name, bid in read_json_files(FIXTURE_DIR / "past_bids"):
        title = f"Past bid: {bid['client']} {bid['date'][:4]}"
        for item in bid["items"]:
            metadata = {
                "source_type": "past_bid",
                "title": title,
                "section": item["section"],
                "client": bid["client"],
                "industry": bid["industry"],
                "category": item["category"],
                "date": bid["date"],
                "approver": bid["approver"],
                "version": 1,
                "superseded": item.get("superseded", False),
                "client_specific": item["client_specific"],
                "answer_text": item["answer"],
                "normalized_question": normalize_question(item["question"]),
            }
            documents.append(Document(page_content=item["question"], metadata=metadata))
            ids.append(f"past_bid:{file_name}:{item['section']}")

    # Company documents: embed heading + text, the section text is the answer.
    for file_name, company_doc in read_json_files(FIXTURE_DIR / "company_docs"):
        title = f"Company doc: {company_doc['title']}"
        for section_number, section in enumerate(company_doc["sections"], start=1):
            metadata = {
                "source_type": "company_doc",
                "title": title,
                "section": str(section_number),
                "client": "",
                "industry": "",
                "category": company_doc["category"],
                "date": company_doc["date"],
                "approver": "",
                "version": 1,
                "superseded": False,
                "client_specific": False,
                "answer_text": section["text"],
                "normalized_question": "",
            }
            documents.append(Document(page_content=section["heading"] + "\n" + section["text"], metadata=metadata))
            ids.append(f"company_doc:{file_name}:{section_number}")

    return documents, ids


def load_fixture_documents(vector_store: Chroma) -> None:
    documents, ids = build_documents_from_fixtures()
    vector_store.add_documents(documents=documents, ids=ids)


def get_fixture_known_clients() -> list[dict]:
    """The clients of the fixture past bids: name, aliases and industry."""
    return [
        {"name": bid["client"], "aliases": bid["client_aliases"], "industry": bid["industry"]}
        for _, bid in read_json_files(FIXTURE_DIR / "past_bids")
    ]
