"""Phase 6: welcome and completion messages, chat tools, and the chat endpoints. No keys, no network."""
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.graphs import question_graph
from app.graphs.question_graph import run_question_graph
from app.main_app import app
from app.models.answer import Answer
from app.models.chat_message import ChatMessage
from app.models.question import Question
from app.models.rfp import Rfp
from app.services import chat_service, review_service
from tests.test_question_graph import make_match, make_question

client = TestClient(app)


def add_question(db_session, rfp_id: int, order_no: int, category: str, status: str, reason: str = "") -> Question:
    question = Question(
        rfp_id=rfp_id, order_no=order_no, question_number=f"{order_no}.1", text=f"Question {order_no}?",
        category=category, status=status, review_reason=reason, retrieved_matches=[make_match(0.8)],
    )
    db_session.add(question)
    db_session.commit()
    return question


def make_rfp_with_questions(db_session) -> int:
    rfp = Rfp(client_name="HSBC", client_industry="Banking", file_name="a.pdf", file_path="a.pdf", status="in_review")
    db_session.add(rfp)
    db_session.commit()
    add_question(db_session, rfp.id, 1, "general", "done_by_ai")
    add_question(db_session, rfp.id, 2, "general", "done_by_ai")
    add_question(db_session, rfp.id, 3, "pricing", "needs_review", "Sensitive topic: a person decides")
    add_question(db_session, rfp.id, 4, "general", "needs_review", "No approved answer above the match threshold")
    return rfp.id


def messages_of(db_session, rfp_id: int) -> list[ChatMessage]:
    db_session.expire_all()
    return list(db_session.scalars(select(ChatMessage).where(ChatMessage.rfp_id == rfp_id).order_by(ChatMessage.id)))


@pytest.fixture
def graph(question_graph_for_tests, monkeypatch):
    monkeypatch.setattr(question_graph, "get_question_graph", lambda: question_graph_for_tests)
    return question_graph_for_tests


# ---------- welcome and completion ----------


def test_welcome_message_content_and_only_once(db_session) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    chat_service.create_welcome_message(rfp_id)
    chat_service.create_welcome_message(rfp_id)

    messages = messages_of(db_session, rfp_id)
    assert len(messages) == 1
    assert messages[0].message_type == "welcome" and messages[0].role == "assistant"
    text = messages[0].content
    assert "4 questions" in text
    assert "HSBC is in Banking" in text
    assert "ICICI Bank" in text and "Axis Bank" in text
    assert "2 are answered" in text and "2 need your review" in text
    assert "1 pricing/legal/security" in text and "1 with no good match" in text


def test_completion_message_only_on_transition_and_once(db_session) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    questions = list(db_session.scalars(select(Question).where(Question.status == "needs_review")))
    for question in questions:
        question.status = "approved"
    db_session.commit()

    review_service.refresh_rfp_status(db_session, rfp_id)
    db_session.commit()
    review_service.refresh_rfp_status(db_session, rfp_id)  # already completed: no second message
    db_session.commit()

    messages = messages_of(db_session, rfp_id)
    assert [message.message_type for message in messages] == ["completion"]
    assert messages[0].content == "Everything is checked. Do you want anything more?"


# ---------- tools ----------


def get_tool(rfp_id: int, name: str):
    for tool in chat_service.build_chat_tools(rfp_id):
        if tool.name == name:
            return tool
    raise AssertionError(name)


def test_get_question_and_explain_flag(db_session) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    answer = get_tool(rfp_id, "get_question").invoke({"question_number": "3"})  # by position
    assert "Question 3" in answer and "pricing" in answer and "Sensitive topic: a person decides" in answer

    explanation = get_tool(rfp_id, "explain_flag").invoke({"question_number": "4.1"})  # by client number
    assert "No approved answer" in explanation and "score 0.8" in explanation

    assert "no question '99'" in get_tool(rfp_id, "get_question").invoke({"question_number": "99"})


def test_search_knowledge_base_marks_reference_only(db_session, monkeypatch) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    matches = [make_match(0.9), {**make_match(0.7, ref_id="x"), "reference_only": True, "usable": False}]
    monkeypatch.setattr(chat_service.retrieval_service, "search_approved_answers", lambda *args, **kwargs: matches)

    result = get_tool(rfp_id, "search_knowledge_base").invoke({"query": "backups"})
    assert "Past bid: Axis 2024, section C1 (score 0.9)" in result
    assert "reference only" in result


def test_apply_rewrite_refuses_sensitive_and_pending(db_session) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    add_question(db_session, rfp_id, 5, "general", "pending")
    rewrite = get_tool(rfp_id, "apply_rewrite")

    assert "cannot change" in rewrite.invoke({"question_number": "3", "new_text": "Our price is 5."})
    assert "still being processed" in rewrite.invoke({"question_number": "5", "new_text": "Hello."})
    assert "another client" in rewrite.invoke({"question_number": "1", "new_text": "Like we did for ICICI."})
    assert db_session.scalars(select(Answer)).first() is None


def test_apply_rewrite_on_done_question_adds_chat_version(db_session) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    question = db_session.scalars(select(Question).where(Question.order_no == 1)).one()
    review_service.save_answer(db_session, question, "Old answer.", "ai", [], None, None)
    db_session.commit()

    result = get_tool(rfp_id, "apply_rewrite").invoke({"question_number": "1", "new_text": "Shorter answer."})
    assert result.startswith("Done")

    db_session.expire_all()
    answers = list(db_session.scalars(select(Answer).order_by(Answer.version)))
    assert [answer.version for answer in answers] == [1, 2]
    assert answers[1].text == "Shorter answer." and answers[1].origin == "chat"
    assert answers[1].approved_by == "Bid Manager (via chat)"
    assert db_session.get(Question, question.id).status == "edited_and_approved"
    assert chat_service.count_chat_answers(rfp_id) == 1


def test_apply_rewrite_resumes_paused_graph(db_session, graph) -> None:
    question_id = make_question(db_session, [make_match(0.5)], category="general", confidence=0.2)
    run_question_graph(question_id, "HSBC")  # low confidence: pauses at human_review
    rfp_id = db_session.get(Question, question_id).rfp_id
    db_session.expire_all()
    assert db_session.get(Question, question_id).status == "needs_review"

    result = get_tool(rfp_id, "apply_rewrite").invoke({"question_number": "1", "new_text": "Written in chat."})
    assert result.startswith("Done")

    db_session.expire_all()
    assert db_session.get(Question, question_id).status == "edited_and_approved"
    assert graph.get_state(question_graph.question_thread_config(question_id)).next == ()
    answer = db_session.scalars(select(Answer).where(Answer.question_id == question_id)).one()
    assert answer.origin == "chat"


# ---------- endpoints ----------


def parse_events(body: str) -> list[dict]:
    events = []
    for block in body.split("\n\n"):
        if block.startswith("data: "):
            events.append(json.loads(block[len("data: "):]))
    return events


def test_chat_stream_saves_both_messages(db_session, monkeypatch) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    monkeypatch.setattr(chat_service, "build_chat_agent", lambda rfp_id: FakeAgent())
    monkeypatch.setattr(chat_service, "get_settings", lambda: type("S", (), {"ai_configured": True})())

    response = client.post(f"/rfps/{rfp_id}/chat", json={"message": "Why was question 3 flagged?"})
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_events(response.text)
    assert events == [
        {"type": "status", "text": "Checking why it was flagged…"},
        {"type": "token", "text": "It is "},
        {"type": "token", "text": "pricing."},
        {"type": "done", "answer_changed": False},
    ]

    saved = [(message.role, message.content) for message in messages_of(db_session, rfp_id)]
    assert saved == [("user", "Why was question 3 flagged?"), ("assistant", "It is pricing.")]

    history = client.get(f"/rfps/{rfp_id}/chat").json()
    assert [item["role"] for item in history] == ["user", "assistant"]
    assert set(history[0]) == {"id", "role", "content", "message_type", "created_at"}


def test_chat_stream_error_saves_no_assistant_message(db_session, monkeypatch) -> None:
    rfp_id = make_rfp_with_questions(db_session)

    def broken_agent(rfp_id):
        raise RuntimeError("boom")

    monkeypatch.setattr(chat_service, "build_chat_agent", broken_agent)
    monkeypatch.setattr(chat_service, "get_settings", lambda: type("S", (), {"ai_configured": True})())
    events = parse_events(client.post(f"/rfps/{rfp_id}/chat", json={"message": "Hi"}).text)

    assert events[0]["text"] == chat_service.ERROR_TEXT
    assert [message.role for message in messages_of(db_session, rfp_id)] == ["user"]


def test_chat_not_configured_and_unknown_rfp(db_session, monkeypatch) -> None:
    rfp_id = make_rfp_with_questions(db_session)
    monkeypatch.setattr(chat_service, "get_settings", lambda: type("S", (), {"ai_configured": False})())
    events = parse_events(client.post(f"/rfps/{rfp_id}/chat", json={"message": "Hi"}).text)
    assert events[0]["text"] == chat_service.NOT_CONFIGURED_TEXT

    assert client.post("/rfps/999/chat", json={"message": "Hi"}).status_code == 404
    assert client.get("/rfps/999/chat").status_code == 404
    assert client.post(f"/rfps/{rfp_id}/chat", json={"message": ""}).status_code == 422


class FakeAgent:
    """Streams like a real agent: a tool call (its name becomes a status event, its argument piece and
    the tool result are skipped), then text pieces."""

    def stream(self, inputs, config, stream_mode):
        from langchain_core.messages import AIMessageChunk, ToolMessage

        assert config["recursion_limit"] == 10 and stream_mode == "messages"
        assert inputs["messages"][-1].content == "Why was question 3 flagged?" or len(inputs["messages"]) >= 1
        tool_call_start = {"name": "explain_flag", "args": "", "id": "1", "index": 0}
        tool_call_arguments = {"name": None, "args": '{"question_number": "3"}', "id": None, "index": 0}
        yield AIMessageChunk(content="", tool_call_chunks=[tool_call_start]), {"langgraph_node": "model"}
        yield AIMessageChunk(content="", tool_call_chunks=[tool_call_arguments]), {"langgraph_node": "model"}
        yield ToolMessage(content="tool result", tool_call_id="1"), {"langgraph_node": "tools"}
        yield AIMessageChunk(content="It is "), {"langgraph_node": "model"}
        yield AIMessageChunk(content=[{"type": "text", "text": "pricing."}]), {"langgraph_node": "model"}
