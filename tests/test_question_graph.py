"""The question graph: every path, the pause, and resuming after a 'restart'."""
import pytest
from langgraph.types import Command
from sqlalchemy import select

from app.graphs.checkpointer import get_checkpointer
from app.graphs.question_graph import build_question_graph, question_thread_config, run_question_graph
from app.models.answer import Answer
from app.models.question import Question
from app.models.review import Review
from app.models.rfp import Rfp
from app.services import drafting_service
from app.services import review_service


def make_match(score: float, ref_id: str = "doc-1", answer_text: str = "We back up daily.", usable: bool = True) -> dict:
    return {
        "ref_id": ref_id, "title": "Past bid: Axis 2024", "section": "C1", "client": "Axis Bank",
        "category": "general", "client_specific": False, "score": score,
        "answer_text": answer_text, "snippet": answer_text, "usable": usable, "reference_only": not usable,
    }


def make_question(db_session, matches: list[dict], category: str = "general", confidence: float = 0.95) -> int:
    rfp = Rfp(client_name="HSBC", client_industry="banking", file_name="a.docx", file_path="a.docx", status="in_review")
    db_session.add(rfp)
    db_session.flush()
    question = Question(
        rfp_id=rfp.id, order_no=1, text="How often do you back up data?", category=category,
        classifier_confidence=confidence, retrieved_matches=matches,
    )
    db_session.add(question)
    db_session.commit()
    return question.id


def read_state(db_session, question_id: int):
    db_session.expire_all()
    question = db_session.get(Question, question_id)
    answers = list(db_session.scalars(select(Answer).where(Answer.question_id == question_id).order_by(Answer.version)))
    return question, answers


def fail_if_called(*args, **kwargs):
    raise AssertionError("draft_answer must not be called")


def test_reuse_path(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", fail_if_called)
    question_id = make_question(db_session, [make_match(0.97)])
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    question, answers = read_state(db_session, question_id)
    assert question.status == "done_by_ai"
    assert len(answers) == 1 and answers[0].origin == "library"
    assert answers[0].text == "We back up daily."
    assert answers[0].match_score == 0.97
    assert answers[0].source_refs[0]["ref_id"] == "doc-1"


def run_question_graph_with(graph, question_id: int, monkeypatch) -> dict:
    """Run the module function, but with the test graph (temp checkpoints file)."""
    from app.graphs import question_graph
    monkeypatch.setattr(question_graph, "get_question_graph", lambda: graph)
    return run_question_graph(question_id, "HSBC")


def test_draft_path(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", lambda text, matches, client: "Our drafted answer.")
    question_id = make_question(db_session, [make_match(0.75)])
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    question, answers = read_state(db_session, question_id)
    assert question.status == "done_by_ai"
    assert [(a.origin, a.text) for a in answers] == [("ai", "Our drafted answer.")]


def test_reuse_blocked_by_other_client_name_is_drafted(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", lambda text, matches, client: "Clean draft.")
    question_id = make_question(db_session, [make_match(0.99, answer_text="We did this for ICICI Bank.")])
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    _, answers = read_state(db_session, question_id)
    assert answers[0].origin == "ai"


def test_insufficient_goes_to_review(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", lambda text, matches, client: "INSUFFICIENT")
    question_id = make_question(db_session, [make_match(0.75)])
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    question, answers = read_state(db_session, question_id)
    assert question.status == "needs_review" and question.needs_human is True
    assert question.review_reason == "Approved content does not fully answer this question"
    assert answers == []


def test_draft_mentioning_another_client_goes_to_review(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", lambda text, matches, client: "As we told ICICI, daily.")
    question_id = make_question(db_session, [make_match(0.75)])
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    question, answers = read_state(db_session, question_id)
    assert question.status == "needs_review"
    assert question.review_reason == "Draft mentions another client"
    assert answers == []  # the bad draft is not kept


def test_sensitive_question_never_drafted(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", fail_if_called)
    question_id = make_question(db_session, [make_match(0.97)], category="pricing")
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    question, answers = read_state(db_session, question_id)
    assert question.status == "needs_review"
    assert question.review_reason == "Sensitive topic: a person decides"
    assert answers == []


def test_paused_graph_resumes_with_approve(db_session, question_graph_for_tests, monkeypatch) -> None:
    question_id = make_question(db_session, [make_match(0.5, ref_id="doc-9", answer_text="Approved text.")], category="legal")
    run_question_graph_with(question_graph_for_tests, question_id, monkeypatch)

    config = question_thread_config(question_id)
    assert question_graph_for_tests.get_state(config).next == ("human_review",)

    decision = {"action": "approve", "option_id": "doc-9", "text": "", "mark_client_specific": False, "reviewer": "Asha"}
    question_graph_for_tests.invoke(Command(resume=decision), config)

    question, answers = read_state(db_session, question_id)
    assert question.status == "approved" and question.needs_human is False
    assert [(a.origin, a.text, a.approved_by) for a in answers] == [("option", "Approved text.", "Asha")]
    reviews = list(db_session.scalars(select(Review).where(Review.question_id == question_id)))
    assert len(reviews) == 1 and reviews[0].decision == "approve" and reviews[0].chosen_option == "doc-9"
    assert question_graph_for_tests.get_state(config).next == ()
    # The only question is resolved, so the RFP is completed.
    assert db_session.get(Rfp, question.rfp_id).status == "completed"


def test_resume_after_restart_with_new_checkpointer_and_graph(db_session, checkpoints_path, monkeypatch) -> None:
    first_graph = build_question_graph(get_checkpointer(checkpoints_path))
    question_id = make_question(db_session, [make_match(0.5)], category="security")
    run_question_graph_with(first_graph, question_id, monkeypatch)

    # "Restart": brand new connection and compiled graph on the same file.
    second_graph = build_question_graph(get_checkpointer(checkpoints_path))
    config = question_thread_config(question_id)
    assert second_graph.get_state(config).next == ("human_review",)

    decision = {"action": "edit", "option_id": "custom", "text": "My own words.", "mark_client_specific": False, "reviewer": "Ravi"}
    second_graph.invoke(Command(resume=decision), config)

    question, answers = read_state(db_session, question_id)
    assert question.status == "edited_and_approved"
    assert [(a.origin, a.text) for a in answers] == [("custom", "My own words.")]


def test_apply_decision_reject_and_versions(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.5, ref_id="doc-1")])
    review_service.apply_decision(question_id, {"action": "approve", "option_id": "doc-1", "reviewer": "A"})
    review_service.apply_decision(question_id, {"action": "edit", "option_id": "doc-1", "text": "Edited.", "reviewer": "A"})
    review_service.apply_decision(question_id, {"action": "reject", "reviewer": "A"})

    question, answers = read_state(db_session, question_id)
    assert question.status == "rejected"
    assert [a.version for a in answers] == [1, 2]  # reject adds no answer; nothing overwritten
    assert [a.origin for a in answers] == ["option", "option"]
    assert len(list(db_session.scalars(select(Review)))) == 3


def test_approve_ai_draft_uses_latest_ai_answer(db_session, question_graph_for_tests, monkeypatch) -> None:
    monkeypatch.setattr(drafting_service, "draft_answer", lambda text, matches, client: "INSUFFICIENT")
    question_id = make_question(db_session, [make_match(0.75)])
    session = db_session
    question = session.get(Question, question_id)
    review_service.save_answer(session, question, "Draft text", "ai", [], 0.75, None)
    session.commit()

    review_service.apply_decision(question_id, {"action": "approve", "option_id": "ai_draft", "reviewer": "A"})
    _, answers = read_state(db_session, question_id)
    assert [(a.version, a.origin, a.text) for a in answers] == [(1, "ai", "Draft text"), (2, "option", "Draft text")]


def test_unknown_option_raises(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.5)])
    with pytest.raises(ValueError, match="not available"):
        review_service.apply_decision(question_id, {"action": "approve", "option_id": "nope", "reviewer": "A"})


def test_reference_only_option_cannot_be_copied(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.9, ref_id="other-price", usable=False)])
    with pytest.raises(ValueError, match="not available"):
        review_service.apply_decision(question_id, {"action": "approve", "option_id": "other-price", "reviewer": "A"})


def test_ai_draft_refused_for_sensitive_question(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.5)], category="pricing")
    question = db_session.get(Question, question_id)
    review_service.save_answer(db_session, question, "Draft", "ai", [], None, None)
    db_session.commit()
    with pytest.raises(ValueError, match="AI draft can.t be used"):
        review_service.apply_decision(question_id, {"action": "approve", "option_id": "ai_draft", "reviewer": "A"})


def test_edit_needs_text_and_defaults_to_custom(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.5)])
    for blank in ["", "   ", None]:
        with pytest.raises(ValueError, match="type the answer text"):
            review_service.apply_decision(question_id, {"action": "edit", "option_id": "custom", "text": blank})
    for missing_option in [None, "", "custom"]:
        review_service.apply_decision(question_id, {"action": "edit", "option_id": missing_option, "text": " My words "})
    _, answers = read_state(db_session, question_id)
    assert [(a.origin, a.text) for a in answers] == [("custom", "My words")] * 3
    assert [a.version for a in answers] == [1, 2, 3]


def test_direct_apply_decision_completes_the_rfp(db_session) -> None:
    question_id = make_question(db_session, [make_match(0.5)])
    question = db_session.get(Question, question_id)
    rfp_id = question.rfp_id
    other = Question(rfp_id=rfp_id, order_no=2, text="Second?", status="needs_review")
    db_session.add(other)
    db_session.commit()
    question.status = "needs_review"
    db_session.commit()

    review_service.apply_decision(question_id, {"action": "reject", "reviewer": "A"})
    db_session.expire_all()
    assert db_session.get(Rfp, rfp_id).status == "in_review"  # one question still open

    review_service.apply_decision(other.id, {"action": "reject", "reviewer": "A"})
    db_session.expire_all()
    assert db_session.get(Rfp, rfp_id).status == "completed"
