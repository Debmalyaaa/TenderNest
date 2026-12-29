"""Phase 4: review options, POST /questions/{id}/review, GET /questions/{id}, GET /sources."""
import pytest
from fastapi.testclient import TestClient

from app.graphs import question_graph
from app.graphs.question_graph import question_thread_config, run_question_graph
from app.main_app import app
from app.models.question import Question
from app.models.rfp import Rfp
from app.routers import knowledge_base as knowledge_base_router
from app.services import review_service
from app.services.review_service import build_review_options
from tests.test_question_graph import make_match, make_question

client = TestClient(app)


@pytest.fixture
def graph(question_graph_for_tests, monkeypatch):
    monkeypatch.setattr(question_graph, "get_question_graph", lambda: question_graph_for_tests)
    return question_graph_for_tests


def make_paused_question(db_session, category: str = "legal") -> int:
    """A question that went through the graph and now waits at human_review."""
    matches = [
        make_match(0.7, ref_id="doc-1", answer_text="Approved text."),
        make_match(0.65, ref_id="other-price", answer_text="Other client's price.", usable=False),
    ]
    question_id = make_question(db_session, matches, category=category)
    run_question_graph(question_id, "HSBC")
    return question_id


def is_paused(graph, question_id: int) -> bool:
    return graph.get_state(question_thread_config(question_id)).next == ("human_review",)


def review(question_id: int, action: str, **fields):
    return client.post(f"/questions/{question_id}/review", json={"action": action, **fields})


# ---------- build_review_options ----------


def test_options_for_sensitive_question(db_session) -> None:
    matches = [make_match(0.7, ref_id="doc-1"), make_match(0.65, ref_id="x", usable=False)]
    question_id = make_question(db_session, matches, category="pricing")
    question = db_session.get(Question, question_id)
    review_service.save_answer(db_session, question, "AI text", "ai", [], None, None)
    db_session.commit()

    result = build_review_options(question)
    assert [option["option_id"] for option in result["options"]] == ["doc-1"]  # no ai_draft
    assert result["default_option_id"] == "custom"
    assert [item["ref_id"] for item in result["reference_only"]] == ["x"]
    assert "option_id" not in result["reference_only"][0]
    assert result["options"][0]["source_label"] == "Past bid: Axis 2024, section C1"


def test_options_for_normal_question_start_with_ai_draft(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.8, ref_id="doc-1")])
    question = db_session.get(Question, question_id)
    review_service.save_answer(db_session, question, "AI text", "ai", [make_match(0.8)], 0.8, None)
    db_session.commit()
    db_session.refresh(question)

    result = build_review_options(question)
    assert [option["option_id"] for option in result["options"]] == ["ai_draft", "doc-1"]
    assert result["options"][0]["text"] == "AI text"
    assert result["options"][0]["score"] is None
    assert result["options"][0]["source_label"] == "AI draft based on 1 sources"
    # An AI draft has no match score, so nothing is pre-selected for the person.
    assert result["default_option_id"] == "custom"


def test_options_without_matches_default_to_custom(db_session) -> None:
    question = db_session.get(Question, make_question(db_session, []))
    assert build_review_options(question) == {"options": [], "reference_only": [], "default_option_id": "custom"}


def test_only_a_very_strong_match_is_pre_selected(db_session) -> None:
    weak = db_session.get(Question, make_question(db_session, [make_match(0.7, ref_id="doc-1")]))
    assert build_review_options(weak)["default_option_id"] == "custom"
    strong = db_session.get(Question, make_question(db_session, [make_match(0.95, ref_id="doc-2")]))
    assert build_review_options(strong)["default_option_id"] == "doc-2"


def test_weak_matches_are_not_offered_at_all(db_session) -> None:
    matches = [
        make_match(0.7, ref_id="good"),
        make_match(0.3, ref_id="weak"),
        make_match(0.2, ref_id="weak-ref", usable=False),
        make_match(0.65, ref_id="strong-ref", usable=False),
    ]
    question = db_session.get(Question, make_question(db_session, matches))
    result = build_review_options(question)
    assert [option["option_id"] for option in result["options"]] == ["good"]
    assert [item["ref_id"] for item in result["reference_only"]] == ["strong-ref"]


def test_options_name_other_clients_once_with_full_name(db_session) -> None:
    text = "We have supported ICICI Bank programs since 2019. ICICI trusts us."
    matches = [make_match(0.7, ref_id="icici", answer_text=text), make_match(0.7, ref_id="clean")]
    question = db_session.get(Question, make_question(db_session, matches))
    review_service.save_answer(db_session, question, "Like we did for Axis Bank.", "ai", [], None, None)
    db_session.commit()
    db_session.refresh(question)

    options = {option["option_id"]: option for option in build_review_options(question)["options"]}
    assert options["icici"]["other_client_names"] == ["ICICI Bank"]
    assert options["clean"]["other_client_names"] == []
    assert options["ai_draft"]["other_client_names"] == ["Axis Bank"]


# ---------- POST /questions/{id}/review ----------


def test_approve_resumes_paused_graph(db_session, graph) -> None:
    question_id = make_paused_question(db_session)
    assert is_paused(graph, question_id)

    response = review(question_id, "approve", option_id="doc-1")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["current_answer"]["text"] == "Approved text."
    assert body["current_answer"]["origin"] == "option"
    assert [item["version"] for item in body["answer_history"]] == [1]
    assert body["review_history"][0]["reviewer"] == "Bid Manager"
    assert not is_paused(graph, question_id)
    # It was the last open question, so the RFP is completed.
    db_session.expire_all()
    assert db_session.get(Rfp, body["rfp_id"]).status == "completed"


def test_edit_and_reject(db_session, graph) -> None:
    edited_id = make_paused_question(db_session)
    body = review(edited_id, "edit", option_id="custom", text="My own words.", mark_client_specific=True).json()
    assert body["status"] == "edited_and_approved"
    assert body["current_answer"]["origin"] == "custom"
    assert body["review_history"][0]["mark_client_specific"] is True

    rejected_id = make_paused_question(db_session)
    body = review(rejected_id, "reject").json()
    assert body["status"] == "rejected"
    assert body["current_answer"] is None


def test_double_submit_is_409_and_edit_makes_a_new_version(db_session, graph) -> None:
    question_id = make_paused_question(db_session)
    assert review(question_id, "approve", option_id="doc-1").status_code == 200

    assert review(question_id, "approve", option_id="doc-1").status_code == 409
    assert review(question_id, "reject").status_code == 409

    edited = review(question_id, "edit", option_id="custom", text="Better words.")
    assert edited.status_code == 200
    body = edited.json()
    assert body["status"] == "edited_and_approved"
    assert [item["version"] for item in body["answer_history"]] == [2, 1]  # newest first
    assert body["answer_history"][0]["text"] == "Better words."


def test_invalid_decision_is_400_and_graph_stays_paused(db_session, graph) -> None:
    question_id = make_paused_question(db_session, category="pricing")
    bad_decisions = [
        {"action": "approve", "option_id": "nope"},
        {"action": "approve", "option_id": "other-price"},  # reference-only
        {"action": "approve", "option_id": "ai_draft"},  # sensitive
        {"action": "approve"},
        {"action": "edit", "option_id": "custom", "text": "   "},
    ]
    for bad_decision in bad_decisions:
        assert client.post(f"/questions/{question_id}/review", json=bad_decision).status_code == 400
        assert is_paused(graph, question_id)

    assert db_session.get(Question, question_id).status == "needs_review"
    assert review(question_id, "approve", option_id="doc-1").status_code == 200  # still works afterwards


def test_answer_naming_another_client_is_400_and_graph_stays_paused(db_session, graph) -> None:
    question_id = make_paused_question(db_session)
    question = db_session.get(Question, question_id)
    question.retrieved_matches = [
        make_match(0.7, ref_id="icici", answer_text="We have supported ICICI Bank programs since 2019."),
    ]
    db_session.commit()
    message = "This answer mentions ICICI Bank, another client. Edit the text to remove the name, then approve."

    for bad_decision in [
        {"action": "approve", "option_id": "icici"},
        {"action": "edit", "option_id": "custom", "text": "Just like ICICI Bank, we do it."},
    ]:
        response = client.post(f"/questions/{question_id}/review", json=bad_decision)
        assert response.status_code == 400
        assert response.json()["detail"] == message
        assert is_paused(graph, question_id)

    assert review(question_id, "edit", option_id="icici", text="We have supported banks since 2019.").status_code == 200


def test_needs_review_without_paused_graph_is_applied_directly(db_session, graph) -> None:
    question_id = make_question(db_session, [make_match(0.7, ref_id="doc-1")])
    db_session.get(Question, question_id).status = "needs_review"
    db_session.commit()

    response = review(question_id, "approve", option_id="doc-1")
    assert response.status_code == 200
    assert response.json()["status"] == "approved"


def test_review_unknown_question_is_404_and_pending_is_409(db_session, graph) -> None:
    assert review(999, "reject").status_code == 404
    question_id = make_question(db_session, [])  # status pending
    assert review(question_id, "reject").status_code == 409


def test_invalid_action_is_422(db_session, graph) -> None:
    question_id = make_paused_question(db_session)
    assert review(question_id, "delete").status_code == 422


# ---------- GET endpoints ----------


def test_get_question_detail(db_session, graph) -> None:
    question_id = make_paused_question(db_session)
    body = client.get(f"/questions/{question_id}").json()
    assert body["status"] == "needs_review"
    assert body["review_options"]["default_option_id"] == "custom"
    assert [item["option_id"] for item in body["review_options"]["options"]] == ["doc-1"]
    assert [item["ref_id"] for item in body["review_options"]["reference_only"]] == ["other-price"]
    assert body["answer_history"] == [] and body["review_history"] == []
    assert client.get("/questions/999").status_code == 404


def test_rfp_detail_has_options_only_for_needs_review(db_session, graph) -> None:
    paused_id = make_paused_question(db_session)
    rfp_id = db_session.get(Question, paused_id).rfp_id
    resolved = Question(rfp_id=rfp_id, order_no=2, text="Done?", status="approved", retrieved_matches=[])
    db_session.add(resolved)
    db_session.commit()

    questions = client.get(f"/rfps/{rfp_id}").json()["questions"]
    assert questions[0]["review_options"]["options"][0]["option_id"] == "doc-1"
    assert questions[1]["review_options"] is None


# ---------- GET /sources ----------


def test_source_with_context(loaded_store, monkeypatch) -> None:
    monkeypatch.setattr(knowledge_base_router, "get_vector_store", lambda: loaded_store)
    ref_id = "past_bid:icici_bank_2025:5.3"
    response = client.get(f"/sources/{ref_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["ref_id"] == ref_id
    assert body["title"] == "Past bid: ICICI Bank 2025"
    assert len(body["text"]) > 20
    assert 1 <= len(body["context"]) <= 5
    assert "5.3" not in [item["section"] for item in body["context"]]  # not itself
    sections = [item["section"] for item in body["context"]]
    assert sections == sorted(sections)


def test_source_not_found_and_not_configured(loaded_store, monkeypatch) -> None:
    monkeypatch.setattr(knowledge_base_router, "get_vector_store", lambda: loaded_store)
    assert client.get("/sources/nope:1").status_code == 404

    def fail_with_missing_key():
        raise RuntimeError("AI_KEY is not set in .env")

    monkeypatch.setattr(knowledge_base_router, "get_vector_store", fail_with_missing_key)
    assert client.get("/sources/past_bid:icici_bank_2025:5.3").status_code == 503
