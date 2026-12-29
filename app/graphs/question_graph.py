"""One LangGraph per question (spec section 3.1). It can pause for a human and resume later."""
import threading
from typing import Any, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.config import get_settings
from app.database import SessionLocal
from app.graphs.checkpointer import get_checkpointer
from app.models.constants import (
    ANSWER_ORIGIN_AI,
    ANSWER_ORIGIN_LIBRARY,
    QUESTION_STATUS_DONE_BY_AI,
    QUESTION_STATUS_NEEDS_REVIEW,
)
from app.models.question import Question
from app.services import client_names, drafting_service, review_service, routing_service
from app.services.knowledge_base_service import get_known_clients

# How many matches are used for drafting (and stored as the answer's sources).
MAX_DRAFT_SOURCES = 3


class QuestionState(TypedDict):
    question_id: int
    rfp_client: str
    category: str
    confidence: float
    matches: list[dict]
    route: str
    review_reason: str
    draft_text: str
    decision: dict


def best_usable_match(state: QuestionState) -> dict | None:
    return routing_service.find_best_match(routing_service.get_usable_matches(state["matches"]))


# ---------- nodes ----------


def decide_route_node(state: QuestionState) -> dict:
    settings = get_settings()
    best_match = best_usable_match(state)

    mentions_other_client = False
    if best_match is not None:
        other_names = client_names.find_other_client_names(
            best_match["answer_text"], state["rfp_client"], get_known_clients()
        )
        mentions_other_client = len(other_names) > 0

    route, reason = routing_service.decide_route(
        state["category"],
        state["confidence"],
        state["matches"],
        settings.classifier_confidence_threshold,
        settings.min_match_score,
        settings.reuse_match_score,
        mentions_other_client,
    )
    return {"route": route, "review_reason": reason}


def reuse_answer_node(state: QuestionState) -> dict:
    # No AI call: the approved answer is copied as it is.
    best_match = best_usable_match(state)
    return {"draft_text": best_match["answer_text"]}


def draft_answer_node(state: QuestionState) -> dict:
    question_text = load_question_text(state["question_id"])
    usable_matches = routing_service.get_usable_matches(state["matches"])
    draft_text = drafting_service.draft_answer(
        question_text, usable_matches[:MAX_DRAFT_SOURCES], state["rfp_client"]
    )
    if draft_text == drafting_service.INSUFFICIENT_MARKER:
        return {
            "route": routing_service.ROUTE_REVIEW,
            "review_reason": "Approved content does not fully answer this question",
            "draft_text": "",
        }
    return {"draft_text": draft_text}


def check_names_node(state: QuestionState) -> dict:
    other_names = client_names.find_other_client_names(
        state["draft_text"], state["rfp_client"], get_known_clients()
    )
    if len(other_names) > 0:
        # The draft is dropped so it can never be offered to the bid manager.
        return {"route": routing_service.ROUTE_REVIEW, "review_reason": "Draft mentions another client", "draft_text": ""}
    return {}


def save_ai_answer_node(state: QuestionState) -> dict:
    if state["route"] == routing_service.ROUTE_REUSE:
        origin = ANSWER_ORIGIN_LIBRARY
        source_matches = [best_usable_match(state)]
    else:
        origin = ANSWER_ORIGIN_AI
        source_matches = routing_service.get_usable_matches(state["matches"])[:MAX_DRAFT_SOURCES]

    session = SessionLocal()
    try:
        question = session.get(Question, state["question_id"])
        review_service.save_answer(
            session, question, state["draft_text"], origin, source_matches, best_usable_match(state)["score"], None
        )
        question.status = QUESTION_STATUS_DONE_BY_AI
        question.needs_human = False
        session.commit()
    finally:
        session.close()
    return {}


def mark_for_review_node(state: QuestionState) -> dict:
    # All database writes happen here, before human_review, because LangGraph
    # re-runs the interrupted node from the top when it resumes.
    session = SessionLocal()
    try:
        question = session.get(Question, state["question_id"])
        question.status = QUESTION_STATUS_NEEDS_REVIEW
        question.needs_human = True
        question.review_reason = state["review_reason"]
        session.commit()
    finally:
        session.close()
    return {}


def human_review_node(state: QuestionState) -> dict:
    # Nothing else may happen here: the graph freezes at interrupt() until someone resumes it.
    decision = interrupt({"question_id": state["question_id"], "reason": state["review_reason"]})
    return {"decision": decision}


def save_review_node(state: QuestionState) -> dict:
    # apply_decision also refreshes the RFP status, in the same transaction.
    review_service.apply_decision(state["question_id"], state["decision"])
    return {}


def load_question_text(question_id: int) -> str:
    session = SessionLocal()
    try:
        return session.get(Question, question_id).text
    finally:
        session.close()


# ---------- routers (pick the next node) ----------


def route_after_decide(state: QuestionState) -> str:
    if state["route"] == routing_service.ROUTE_REUSE:
        return "reuse_answer"
    if state["route"] == routing_service.ROUTE_DRAFT:
        return "draft_answer"
    return "mark_for_review"


def route_after_draft(state: QuestionState) -> str:
    if state["route"] == routing_service.ROUTE_REVIEW:
        return "mark_for_review"
    return "check_names"


def route_after_check_names(state: QuestionState) -> str:
    if state["route"] == routing_service.ROUTE_REVIEW:
        return "mark_for_review"
    return "save_ai_answer"


# ---------- building and running ----------


def build_question_graph(checkpointer: SqliteSaver) -> Any:
    graph = StateGraph(QuestionState)
    graph.add_node("decide_route", decide_route_node)
    graph.add_node("reuse_answer", reuse_answer_node)
    graph.add_node("draft_answer", draft_answer_node)
    graph.add_node("check_names", check_names_node)
    graph.add_node("save_ai_answer", save_ai_answer_node)
    graph.add_node("mark_for_review", mark_for_review_node)
    graph.add_node("human_review", human_review_node)
    graph.add_node("save_review", save_review_node)

    graph.add_edge(START, "decide_route")
    graph.add_conditional_edges("decide_route", route_after_decide, ["reuse_answer", "draft_answer", "mark_for_review"])
    graph.add_edge("reuse_answer", "save_ai_answer")
    graph.add_conditional_edges("draft_answer", route_after_draft, ["check_names", "mark_for_review"])
    graph.add_conditional_edges("check_names", route_after_check_names, ["save_ai_answer", "mark_for_review"])
    graph.add_edge("save_ai_answer", END)
    graph.add_edge("mark_for_review", "human_review")
    graph.add_edge("human_review", "save_review")
    graph.add_edge("save_review", END)
    return graph.compile(checkpointer=checkpointer)


# Built on first use so importing this file never touches data/checkpoints.db.
question_graph: Any = None
# Same reason as the checkpointer lock: build the graph only once even with many threads.
question_graph_lock = threading.Lock()


def get_question_graph() -> Any:
    global question_graph
    with question_graph_lock:
        if question_graph is None:
            question_graph = build_question_graph(get_checkpointer())
    return question_graph


def question_thread_config(question_id: int) -> dict:
    return {"configurable": {"thread_id": f"question-{question_id}"}}


def run_question_graph(question_id: int, rfp_client: str) -> dict:
    """Start the graph for one question. It ends, or pauses at human_review."""
    session = SessionLocal()
    try:
        question = session.get(Question, question_id)
        initial_state: QuestionState = {
            "question_id": question_id,
            "rfp_client": rfp_client,
            "category": question.category or "general",
            "confidence": question.classifier_confidence or 0.0,
            "matches": question.retrieved_matches,
            "route": "",
            "review_reason": "",
            "draft_text": "",
            "decision": {},
        }
    finally:
        session.close()
    return get_question_graph().invoke(initial_state, question_thread_config(question_id))
