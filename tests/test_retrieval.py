"""Knowledge base and retrieval tests. Fake embeddings: only exact-text matches are meaningful."""
import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import DeterministicFakeEmbedding

from app.main_app import app
from app.routers import knowledge_base as knowledge_base_router
from app.services.knowledge_base_service import get_knowledge_base_stats, get_vector_store, normalize_question
from app.services.retrieval_service import search_approved_answers, search_many, sort_matches
from tests.kb_fixture import build_documents_from_fixtures, load_fixture_documents

ICICI_CERT_QUESTION = "List the security and quality certifications your organisation holds."
AXIS_CERT_QUESTION = "Which information security certifications do you have?"
ICICI_PRICE_QUESTION = "Provide your commercial proposal with the rate card and total contract value."
AXIS_PRICE_QUESTION = (
    "Please provide the price for the proposed solution, including annual cost and unit rates."
)


@pytest.fixture
def embeddings() -> DeterministicFakeEmbedding:
    return DeterministicFakeEmbedding(size=64)


@pytest.fixture
def loaded_store(embeddings, tmp_path):
    vector_store = get_vector_store(embeddings=embeddings, persist_directory=tmp_path)
    load_fixture_documents(vector_store)
    return vector_store


def test_normalize_question() -> None:
    assert normalize_question("  What is your  RTO/RPO?? ") == "what is your rtorpo"


def test_fixture_documents_have_expected_counts_and_clean_metadata() -> None:
    documents, ids = build_documents_from_fixtures()
    assert len(documents) == len(ids)
    assert len(set(ids)) == len(ids)  # ids must be unique
    assert "past_bid:icici_bank_2025:4.2" in ids
    assert "company_doc:standard_sla:2" in ids

    past_bids = [d for d in documents if d.metadata["source_type"] == "past_bid"]
    company_docs = [d for d in documents if d.metadata["source_type"] == "company_doc"]
    assert len(past_bids) >= 45
    assert len(company_docs) >= 20
    for document in documents:
        for key, value in document.metadata.items():
            assert value is not None, key
    # Past bids embed the question only, company docs embed heading + text.
    assert past_bids[0].page_content != past_bids[0].metadata["answer_text"]
    assert "\n" in company_docs[0].page_content


def test_load_and_stats(loaded_store) -> None:
    stats = get_knowledge_base_stats(loaded_store)
    documents, _ = build_documents_from_fixtures()
    assert stats["documents"] == len(documents)
    assert stats["past_bid"] + stats["company_doc"] == len(documents)


def test_identical_text_gives_similarity_one(loaded_store, embeddings) -> None:
    # This proves the number Chroma returns is a DISTANCE: identical text has
    # distance 0, and 1 - 0 = similarity 1.0.
    raw = loaded_store.similarity_search_by_vector_with_relevance_scores(
        embeddings.embed_query(ICICI_CERT_QUESTION), k=1
    )
    assert raw[0][1] == pytest.approx(0.0, abs=1e-4)

    matches = search_approved_answers(
        ICICI_CERT_QUESTION, "HSBC", "banking", vector_store=loaded_store, embeddings=embeddings
    )
    assert matches[0]["score"] == 1.0
    assert matches[0]["ref_id"] == "past_bid:icici_bank_2025:5.3"
    assert set(matches[0].keys()) == {
        "ref_id", "title", "section", "client", "category", "client_specific", "score",
        "answer_text", "snippet", "usable", "reference_only",
    }
    assert matches[0]["title"] == "Past bid: ICICI Bank 2025"


def test_search_many_returns_one_list_per_question(loaded_store, embeddings) -> None:
    results = search_many(
        [ICICI_CERT_QUESTION, AXIS_PRICE_QUESTION], "HSBC", "banking",
        vector_store=loaded_store, embeddings=embeddings, top_k=3,
    )
    assert len(results) == 2
    assert len(results[0]) == 3


def test_superseded_answer_is_never_returned(loaded_store, embeddings) -> None:
    matches = search_approved_answers(
        AXIS_CERT_QUESTION, "HSBC", "banking", vector_store=loaded_store, embeddings=embeddings, top_k=50
    )
    returned_ids = [match["ref_id"] for match in matches]
    assert "past_bid:axis_bank_2024:D3" not in returned_ids
    assert len(returned_ids) > 10  # the search itself still worked


def test_other_clients_specific_answer_is_reference_only(loaded_store, embeddings) -> None:
    matches = search_approved_answers(
        ICICI_PRICE_QUESTION, "HSBC", "banking", vector_store=loaded_store, embeddings=embeddings
    )
    top_match = matches[0]
    assert top_match["client"] == "ICICI Bank"
    assert top_match["reference_only"] is True
    assert top_match["usable"] is False


def test_same_clients_specific_answer_is_usable(loaded_store, embeddings) -> None:
    matches = search_approved_answers(
        ICICI_PRICE_QUESTION, "icici bank", "banking", vector_store=loaded_store, embeddings=embeddings
    )
    assert matches[0]["usable"] is True
    assert matches[0]["reference_only"] is False


def test_same_industry_wins_a_tie() -> None:
    matches = [
        {"ref_id": "retail-doc", "score": 0.80},
        {"ref_id": "bank-doc", "score": 0.79},
        {"ref_id": "far-doc", "score": 0.50},
    ]
    industries = {"retail-doc": "retail", "bank-doc": "banking", "far-doc": "banking"}

    banking_first = sort_matches(matches, industries, "banking")
    assert [m["ref_id"] for m in banking_first] == ["bank-doc", "retail-doc", "far-doc"]

    retail_first = sort_matches(matches, industries, "retail")
    assert [m["ref_id"] for m in retail_first] == ["retail-doc", "bank-doc", "far-doc"]

    # A real gap (more than 0.02) is never overruled by industry.
    gap = [{"ref_id": "retail-doc", "score": 0.90}, {"ref_id": "bank-doc", "score": 0.70}]
    assert sort_matches(gap, industries, "banking")[0]["ref_id"] == "retail-doc"


def test_stats_endpoint_with_patched_vector_store(loaded_store, monkeypatch) -> None:
    monkeypatch.setattr(knowledge_base_router, "get_vector_store", lambda: loaded_store)
    response = TestClient(app).get("/knowledge-base/stats")
    assert response.status_code == 200
    assert response.json()["documents"] > 0


def test_stats_endpoint_without_keys_returns_503(monkeypatch) -> None:
    def fail_with_missing_key():
        raise RuntimeError("AI_KEY is not set in .env")

    monkeypatch.setattr(knowledge_base_router, "get_vector_store", fail_with_missing_key)
    response = TestClient(app).get("/knowledge-base/stats")
    assert response.status_code == 503
    assert "answer library isn't available" in response.json()["detail"]
    assert "AI_KEY" not in response.json()["detail"]
