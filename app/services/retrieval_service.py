"""Searches the knowledge base and marks which matches are safe to use."""
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.services.ai_client import get_embeddings
from app.services.knowledge_base_service import get_vector_store

# Two scores closer than this count as a tie, and the same-industry match wins.
TIE_MARGIN = 0.02
SNIPPET_LENGTH = 300


def distance_to_similarity(distance: float) -> float:
    """Chroma gives a cosine DISTANCE (0 = identical). Users see similarity (1 = identical)."""
    return round(max(0.0, 1.0 - distance), 2)


def build_match(document: Document, distance: float, rfp_client: str) -> dict:
    """Turn one Chroma result into the match dict stored in questions.retrieved_matches."""
    metadata = document.metadata
    answer_text = metadata["answer_text"]

    # Another client's client-specific answer (e.g. their price) may only be a reference.
    is_other_client = metadata["client"].lower() != rfp_client.lower()
    reference_only = metadata["client_specific"] and is_other_client

    return {
        "ref_id": document.id,
        "title": metadata["title"],
        "section": metadata["section"],
        "client": metadata["client"],
        "category": metadata["category"],
        "client_specific": metadata["client_specific"],
        "score": distance_to_similarity(distance),
        "answer_text": answer_text,
        "snippet": answer_text[:SNIPPET_LENGTH],
        "usable": not reference_only,
        "reference_only": reference_only,
    }


def sort_matches(matches: list[dict], industries: dict[str, str], rfp_industry: str) -> list[dict]:
    """Best score first; when two neighbours are within TIE_MARGIN, same industry goes first.

    industries maps ref_id -> industry (it is not part of the match dict).
    """
    matches = sorted(matches, key=lambda match: match["score"], reverse=True)

    swapped = True
    while swapped:
        swapped = False
        for index in range(len(matches) - 1):
            upper = matches[index]
            lower = matches[index + 1]
            is_tie = upper["score"] - lower["score"] <= TIE_MARGIN
            upper_same_industry = industries[upper["ref_id"]].lower() == rfp_industry.lower()
            lower_same_industry = industries[lower["ref_id"]].lower() == rfp_industry.lower()
            if is_tie and lower_same_industry and not upper_same_industry:
                matches[index] = lower
                matches[index + 1] = upper
                swapped = True
    return matches


def search_many(
    question_texts: list[str],
    rfp_client: str,
    rfp_industry: str,
    vector_store: Chroma | None = None,
    embeddings: Embeddings | None = None,
    top_k: int = 5,
) -> list[list[dict]]:
    """Find the best matches for every question. Returns one list of matches per question."""
    if len(question_texts) == 0:
        return []
    if embeddings is None:
        embeddings = get_embeddings()
    if vector_store is None:
        vector_store = get_vector_store(embeddings=embeddings)

    # One embedding call for all questions is much cheaper than one call each.
    vectors = embeddings.embed_documents(question_texts)

    all_results: list[list[dict]] = []
    for vector in vectors:
        # Despite the name, for our cosine collection the number returned is the
        # distance (0 = identical text), verified in tests/test_retrieval.py.
        found = vector_store.similarity_search_by_vector_with_relevance_scores(
            vector, k=top_k, filter={"superseded": False}
        )
        matches = []
        industries = {}
        for document, distance in found:
            matches.append(build_match(document, distance, rfp_client))
            industries[document.id] = document.metadata["industry"]
        all_results.append(sort_matches(matches, industries, rfp_industry))
    return all_results


def search_approved_answers(
    question_text: str,
    rfp_client: str,
    rfp_industry: str,
    vector_store: Chroma | None = None,
    embeddings: Embeddings | None = None,
    top_k: int = 5,
) -> list[dict]:
    """Search for a single question."""
    results = search_many([question_text], rfp_client, rfp_industry, vector_store, embeddings, top_k)
    return results[0]
