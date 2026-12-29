"""Phase 8: learning loop, RFP versions, carry-over. No keys, no network."""
import io

import pytest
from fastapi.testclient import TestClient

from app.main_app import app
from app.models.answer import Answer
from app.models.question import Question
from app.models.rfp import Rfp
from app.schemas.parsing import ParsedQuestion
from app.services import export_service, parser_service, pipeline_service, retrieval_service, review_service
from app.services.knowledge_base_service import add_approved_answer, get_knowledge_base_stats, get_vector_store
from tests.test_question_graph import make_question

client = TestClient(app)

QUESTION_TEXT = "How often do you back up data?"


@pytest.fixture
def empty_store(fake_embeddings, tmp_path):
    return get_vector_store(embeddings=fake_embeddings, persist_directory=tmp_path / "chroma")


def make_rfp(db_session, client_name: str = "HSBC", status: str = "in_review", **fields) -> Rfp:
    rfp = Rfp(client_name=client_name, client_industry="banking", file_name="a.docx", file_path="a.docx", status=status, **fields)
    db_session.add(rfp)
    db_session.commit()
    return rfp


def make_approved(db_session, rfp: Rfp, text: str = QUESTION_TEXT, category: str = "general", answer_text: str = "We back up daily."):
    """A question with one approved answer. Returns (question, answer)."""
    question = Question(rfp_id=rfp.id, order_no=1, question_number="2.1", text=text, category=category, status="approved")
    db_session.add(question)
    db_session.flush()
    answer = Answer(question_id=question.id, version=1, text=answer_text, origin="option", approved_by="Bid Manager",
                    source_refs=[{"ref_id": "x"}], match_score=0.9)
    db_session.add(answer)
    db_session.commit()
    return question, answer


# ---------- add_approved_answer ----------


def test_adds_document_with_metadata(db_session, empty_store) -> None:
    rfp = make_rfp(db_session)
    question, answer = make_approved(db_session, rfp)

    add_approved_answer(question, answer, rfp, False, vector_store=empty_store)

    found = empty_store.get(ids=[f"approved_in_app:{question.id}:v1"], include=["documents", "metadatas"])
    assert found["documents"] == [QUESTION_TEXT]
    metadata = found["metadatas"][0]
    assert metadata["source_type"] == "approved_in_app"
    assert metadata["section"] == "2.1"
    assert metadata["client"] == "HSBC"
    assert metadata["industry"] == "banking"
    assert metadata["approver"] == "Bid Manager"
    assert metadata["answer_text"] == "We back up daily."
    assert metadata["normalized_question"] == "how often do you back up data"
    assert metadata["superseded"] is False
    assert metadata["client_specific"] is False
    assert get_knowledge_base_stats(empty_store)["approved_in_app"] == 1


def test_pricing_and_checkbox_make_client_specific(db_session, empty_store) -> None:
    rfp = make_rfp(db_session)
    pricing, pricing_answer = make_approved(db_session, rfp, text="What is your fee?", category="pricing")
    add_approved_answer(pricing, pricing_answer, rfp, False, vector_store=empty_store)
    checked, checked_answer = make_approved(db_session, rfp, text="Other question?")
    add_approved_answer(checked, checked_answer, rfp, True, vector_store=empty_store)

    for question in [pricing, checked]:
        metadata = empty_store.get(ids=[f"approved_in_app:{question.id}:v1"], include=["metadatas"])["metadatas"][0]
        assert metadata["client_specific"] is True


def test_supersede_only_same_client_and_question(db_session, empty_store) -> None:
    hsbc = make_rfp(db_session, "HSBC")
    other = make_rfp(db_session, "Barclays")
    old_hsbc, old_answer = make_approved(db_session, hsbc)
    other_client, other_answer = make_approved(db_session, other)
    different, different_answer = make_approved(db_session, hsbc, text="Do you encrypt data?")
    for question, answer, rfp in [(old_hsbc, old_answer, hsbc), (other_client, other_answer, other), (different, different_answer, hsbc)]:
        add_approved_answer(question, answer, rfp, False, vector_store=empty_store)

    # A new approval for HSBC with the same question (different punctuation and case).
    new_question, new_answer = make_approved(db_session, hsbc, text="how often do you back up data", answer_text="Hourly.")
    add_approved_answer(new_question, new_answer, hsbc, False, vector_store=empty_store)

    def is_superseded(question) -> bool:
        return empty_store.get(ids=[f"approved_in_app:{question.id}:v1"], include=["metadatas"])["metadatas"][0]["superseded"]

    assert is_superseded(old_hsbc) is True
    assert is_superseded(other_client) is False
    assert is_superseded(different) is False
    assert is_superseded(new_question) is False

    # Retrieval no longer returns the superseded entry.
    matches = retrieval_service.search_many([QUESTION_TEXT], "HSBC", "banking", vector_store=empty_store, embeddings=empty_store._embedding_function)[0]
    ref_ids = [match["ref_id"] for match in matches]
    assert f"approved_in_app:{old_hsbc.id}:v1" not in ref_ids
    assert f"approved_in_app:{new_question.id}:v1" in ref_ids


# ---------- the learning loop runs at export, not at approval ----------


def test_approving_does_not_touch_the_library(db_session, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(export_service, "add_approved_answer", lambda *args, **kwargs: calls.append(args) or True)
    question_id = make_question(db_session, [{"ref_id": "doc-1", "answer_text": "Text.", "score": 0.9, "usable": True}])
    review_service.apply_decision(question_id, {"action": "approve", "option_id": "doc-1", "reviewer": "Me"})
    assert calls == []


def test_export_adds_only_human_approved_answers_once(db_session, empty_store, monkeypatch) -> None:
    monkeypatch.setattr(export_service, "add_approved_answer", add_approved_answer)
    rfp = make_rfp(db_session)
    make_approved(db_session, rfp)
    by_ai = Question(rfp_id=rfp.id, order_no=2, text="What are your support hours?", category="general", status="done_by_ai")
    db_session.add(by_ai)
    db_session.flush()
    db_session.add(Answer(question_id=by_ai.id, version=1, text="24x7.", origin="library", source_refs=[], match_score=0.95))
    db_session.commit()

    assert export_service.add_final_answers_to_knowledge_base(db_session, rfp, vector_store=empty_store) == 1
    # Exporting again adds nothing new.
    assert export_service.add_final_answers_to_knowledge_base(db_session, rfp, vector_store=empty_store) == 0
    assert get_knowledge_base_stats(vector_store=empty_store)["approved_in_app"] == 1


def test_learning_loop_failure_does_not_block_the_export(db_session, monkeypatch) -> None:
    def explode(*args, **kwargs):
        raise RuntimeError("embeddings down")

    monkeypatch.setattr(export_service, "add_approved_answer", explode)
    rfp = make_rfp(db_session, status="completed")
    make_approved(db_session, rfp)
    path = export_service.export_rfp(rfp.id, "docx")
    assert path.exists()


# ---------- versions endpoint ----------


def upload_version(rfp_id: int, name: str = "v2.docx", content: bytes = b"data"):
    return client.post(f"/rfps/{rfp_id}/versions", files={"file": (name, io.BytesIO(content))})


def test_versions_endpoint_validation(db_session, monkeypatch) -> None:
    monkeypatch.setattr("app.routers.rfps.run_rfp_pipeline", lambda rfp_id: None)
    parent = make_rfp(db_session)
    processing = make_rfp(db_session, status="parsing")

    assert upload_version(9999).status_code == 404
    assert upload_version(processing.id).status_code == 409
    assert upload_version(parent.id, name="notes.txt").status_code == 400
    assert upload_version(parent.id, content=b"").status_code == 400

    response = upload_version(parent.id)
    assert response.status_code == 200
    db_session.expire_all()
    child = db_session.get(Rfp, response.json()["rfp_id"])
    assert (child.parent_rfp_id, child.version, child.client_name) == (parent.id, 2, "HSBC")

    # The list shows only the latest version, and the old one links forward.
    assert [item["id"] for item in client.get("/rfps").json()] == [child.id, processing.id]
    assert client.get("/rfps").json()[0]["version"] == 2
    assert client.get(f"/rfps/{parent.id}").json()["newer_version_id"] == child.id
    assert client.get(f"/rfps/{child.id}").json()["newer_version_id"] is None


# ---------- carry-over ----------


def test_carry_over_and_rest_goes_through_pipeline(db_session, monkeypatch) -> None:
    parent = make_rfp(db_session, status="completed")
    approved, _ = make_approved(db_session, parent, category="general")
    waiting = Question(rfp_id=parent.id, order_no=2, text="Still open?", status="needs_review")
    db_session.add(waiting)
    db_session.commit()
    child = make_rfp(db_session, status="uploaded", parent_rfp_id=parent.id, version=2)

    texts = ["How often do you back up data??", "Still open?", "A brand new question"]
    monkeypatch.setattr(
        parser_service, "parse_rfp_file",
        lambda path: [ParsedQuestion(question_number=f"{i}", section="", text=t) for i, t in enumerate(texts, 1)],
    )
    seen = {}
    monkeypatch.setattr(pipeline_service, "classify_step", lambda rfp_id, skip_ids=(): seen.update(classify=list(skip_ids)))
    monkeypatch.setattr(pipeline_service, "retrieve_step", lambda rfp_id, skip_ids=(): seen.update(retrieve=list(skip_ids)))
    monkeypatch.setattr(pipeline_service, "draft_step", lambda rfp_id, skip_ids=(): seen.update(draft=list(skip_ids)))

    pipeline_service.run_rfp_pipeline(child.id)

    db_session.expire_all()
    questions = db_session.query(Question).filter(Question.rfp_id == child.id).order_by(Question.order_no).all()
    carried, still_open, new = questions
    assert carried.status == "approved"
    assert carried.category == "general"
    assert carried.needs_human is False
    assert len(carried.answers) == 1
    answer = carried.answers[0]
    assert (answer.origin, answer.text, answer.approved_by, answer.match_score) == ("carried_over", "We back up daily.", "Bid Manager", 0.9)
    assert answer.source_refs == [{"ref_id": "x"}]
    # The needs_review parent question is not carried over.
    assert still_open.status == "pending" and new.status == "pending"
    assert seen == {"classify": [carried.id], "retrieve": [carried.id], "draft": [carried.id]}
