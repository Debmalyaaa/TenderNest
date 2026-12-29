"""The chat assistant: the welcome message, the agent's tools and the streamed reply."""
import logging
from typing import Iterator

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage
from langchain_core.tools import tool
from sqlalchemy import func, select

from app.config import get_settings
from app.database import SessionLocal
from app.models.answer import Answer
from app.models.chat_message import ChatMessage
from app.models.constants import (
    ANSWER_ORIGIN_CHAT,
    CHAT_ROLE_ASSISTANT,
    CHAT_ROLE_USER,
    CHAT_TYPE_TEXT,
    CHAT_TYPE_WELCOME,
    QUESTION_STATUS_NEEDS_REVIEW,
    QUESTION_STATUS_PENDING,
    REVIEW_DECISION_EDIT,
    SENSITIVE_CATEGORIES,
)
from app.models.question import Question
from app.models.rfp import Rfp
from app.prompts import CHAT_SYSTEM_PROMPT
from app.services import client_names, retrieval_service, review_flow_service, review_service
from app.services.ai_client import get_chat_model
from app.services.knowledge_base_service import get_known_clients
from app.services.rfp_service import get_latest_answer

logger = logging.getLogger(__name__)

HISTORY_LIMIT = 20
# Each model call + tool call is about 2 steps, so this allows roughly 4 model calls per message.
AGENT_RECURSION_LIMIT = 10
CHAT_REVIEWER = "Bid Manager (via chat)"
NOT_CONFIGURED_TEXT = "The AI assistant is not configured (AI_KEY missing in .env)."
ERROR_TEXT = "Sorry, I could not answer just now. Please try again in a moment."
NO_MATCH_REASON_START = "No approved answer"
# What the chat shows while the agent uses a tool, like "Searching…" steps.
TOOL_STATUS_LABELS = {
    "search_knowledge_base": "Searching the answer library…",
    "get_question": "Reading the question…",
    "explain_flag": "Checking why it was flagged…",
    "apply_rewrite": "Saving the new answer…",
}
DEFAULT_TOOL_STATUS = "Working on it…"


# ---------- welcome message (no AI call) ----------


def find_similar_clients(rfp: Rfp) -> list[str]:
    """Names of past clients in the same industry, not counting this RFP's own client."""
    similar_names = []
    for client in get_known_clients():
        same_industry = client["industry"].lower() == rfp.client_industry.lower()
        is_own_client = rfp.client_name.lower() in [name.lower() for name in [client["name"]] + client["aliases"]]
        if same_industry and not is_own_client:
            similar_names.append(client["name"])
    return similar_names


def join_names(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def build_welcome_text(rfp: Rfp, questions: list[Question]) -> str:
    done_count = 0
    sensitive_count = 0
    no_match_count = 0
    other_review_count = 0
    for question in questions:
        if question.status == QUESTION_STATUS_NEEDS_REVIEW:
            if question.category in SENSITIVE_CATEGORIES:
                sensitive_count += 1
            elif (question.review_reason or "").startswith(NO_MATCH_REASON_START):
                no_match_count += 1
            else:
                other_review_count += 1
        elif question.status != QUESTION_STATUS_PENDING:
            done_count += 1  # answered by the AI, or already decided by a person
    review_count = sensitive_count + no_match_count + other_review_count

    text = f"I've read {rfp.client_name}'s RFP: {len(questions)} questions."
    if rfp.client_industry != "":
        text += f" {rfp.client_name} is in {rfp.client_industry}."
        similar_clients = find_similar_clients(rfp)
        if len(similar_clients) > 0:
            text += f" We've answered similar bids for {join_names(similar_clients)} before."
    text += f" {done_count} are answered from approved content, {review_count} need your review"

    reasons = []
    if sensitive_count > 0:
        reasons.append(f"{sensitive_count} pricing/legal/security")
    if no_match_count > 0:
        reasons.append(f"{no_match_count} with no good match")
    if other_review_count > 0:
        reasons.append(f"{other_review_count} for other reasons")
    if len(reasons) > 0:
        text += " (" + ", ".join(reasons) + ")"
    text += "."
    if review_count > 0:
        text += " Let's go through them one by one."
    return text


def create_welcome_message(rfp_id: int) -> None:
    """Add the welcome message once per RFP. Safe to call twice."""
    session = SessionLocal()
    try:
        already_there = session.scalars(
            select(ChatMessage.id)
            .where(ChatMessage.rfp_id == rfp_id, ChatMessage.message_type == CHAT_TYPE_WELCOME)
            .limit(1)
        ).first()
        if already_there is not None:
            return
        rfp = session.get(Rfp, rfp_id)
        questions = list(session.scalars(select(Question).where(Question.rfp_id == rfp_id)))
        content = build_welcome_text(rfp, questions)
        session.add(
            ChatMessage(rfp_id=rfp_id, role=CHAT_ROLE_ASSISTANT, content=content, message_type=CHAT_TYPE_WELCOME)
        )
        session.commit()
    finally:
        session.close()


# ---------- tools ----------


def find_question(session, rfp_id: int, question_number: str) -> Question | None:
    """Match the client's own number ("2.1") first, then the position in the file (6)."""
    wanted = question_number.strip()
    questions = list(session.scalars(select(Question).where(Question.rfp_id == rfp_id).order_by(Question.order_no)))
    for question in questions:
        if question.question_number != "" and question.question_number == wanted:
            return question
    for question in questions:
        if str(question.order_no) == wanted:
            return question
    return None


def describe_match(match: dict) -> str:
    line = f"- {match['title']}, section {match['section']} (score {match['score']})"
    if match["reference_only"]:
        line += " [reference only, cannot be used as an answer]"
    return line


def build_chat_tools(rfp_id: int) -> list:
    """The agent's tools. They are defined inside this function so each one remembers
    rfp_id without the model having to pass it (and without being able to pick another RFP)."""

    @tool
    def search_knowledge_base(query: str) -> str:
        """Search the approved answer library for content about a topic."""
        session = SessionLocal()
        try:
            rfp = session.get(Rfp, rfp_id)
            client_name, client_industry = rfp.client_name, rfp.client_industry
        finally:
            session.close()
        matches = retrieval_service.search_approved_answers(query, client_name, client_industry)[:3]
        if len(matches) == 0:
            return "Nothing found in the library."
        lines = []
        for match in matches:
            lines.append(describe_match(match))
            lines.append(f"  {match['snippet']}")
        return "\n".join(lines)

    @tool
    def get_question(question_number: str) -> str:
        """Get a question of this RFP: its text, category, status, review reason and current answer."""
        session = SessionLocal()
        try:
            question = find_question(session, rfp_id, question_number)
            if question is None:
                return f"There is no question '{question_number}' in this RFP."
            latest = get_latest_answer(question)
            answer_text = "none yet" if latest is None else latest.text
            return (
                f"Question {question.order_no} (number '{question.question_number}'): {question.text}\n"
                f"Category: {question.category}. Status: {question.status}.\n"
                f"Review reason: {question.review_reason or 'none'}\n"
                f"Current answer: {answer_text}"
            )
        finally:
            session.close()

    @tool
    def explain_flag(question_number: str) -> str:
        """Explain why a question needs a person to review it."""
        session = SessionLocal()
        try:
            question = find_question(session, rfp_id, question_number)
            if question is None:
                return f"There is no question '{question_number}' in this RFP."
            lines = [
                f"Question {question.order_no}: status {question.status}, category {question.category}.",
                f"Review reason: {question.review_reason or 'none, it was not flagged'}",
            ]
            if len(question.retrieved_matches) == 0:
                lines.append("No matches were found in the library.")
            for match in question.retrieved_matches[:3]:
                lines.append(describe_match(match))
            return "\n".join(lines)
        finally:
            session.close()

    @tool
    def apply_rewrite(question_number: str, new_text: str) -> str:
        """Save new_text as the answer of a question. Only use when the user asks to apply a change."""
        session = SessionLocal()
        try:
            question = find_question(session, rfp_id, question_number)
            if question is None:
                return f"There is no question '{question_number}' in this RFP."
            question_id = question.id
            category = question.category
            status = question.status
            rfp_client = session.get(Rfp, rfp_id).client_name
        finally:
            session.close()

        if category in SENSITIVE_CATEGORIES:
            return f"I cannot change this answer: {category} questions must be written by a person."
        if status == QUESTION_STATUS_PENDING:
            return "This question is still being processed. Try again in a moment."
        if new_text.strip() == "":
            return "The new answer text is empty."
        other_names = client_names.find_other_client_names(new_text, rfp_client, get_known_clients())
        if len(other_names) > 0:
            return (
                f"I can't save this answer because it mentions {other_names[0]}, another client. "
                "Please remove the name and I'll try again."
            )

        decision = {
            "action": REVIEW_DECISION_EDIT,
            "option_id": review_service.CUSTOM_OPTION_ID,
            "text": new_text.strip(),
            "reviewer": CHAT_REVIEWER,
            "origin": ANSWER_ORIGIN_CHAT,
        }
        try:
            # submit_review also resumes a paused graph when the question was waiting for review.
            review_flow_service.submit_review(question_id, decision)
        except (ValueError, review_flow_service.ReviewConflict) as error:
            return f"I could not save the answer: {error}"
        return f"Done. The answer for question {question_number} was updated (saved as a new version)."

    return [search_knowledge_base, get_question, explain_flag, apply_rewrite]


def build_chat_agent(rfp_id: int):
    return create_agent(model=get_chat_model(), tools=build_chat_tools(rfp_id), system_prompt=CHAT_SYSTEM_PROMPT)


# ---------- streaming a reply ----------


def save_message(rfp_id: int, role: str, content: str, message_type: str = CHAT_TYPE_TEXT) -> None:
    session = SessionLocal()
    try:
        session.add(ChatMessage(rfp_id=rfp_id, role=role, content=content, message_type=message_type))
        session.commit()
    finally:
        session.close()


def load_history(rfp_id: int) -> list[BaseMessage]:
    """The last messages of this RFP as LangChain messages, oldest first."""
    session = SessionLocal()
    try:
        rows = session.scalars(
            select(ChatMessage).where(ChatMessage.rfp_id == rfp_id).order_by(ChatMessage.id.desc()).limit(HISTORY_LIMIT)
        ).all()
    finally:
        session.close()
    history: list[BaseMessage] = []
    for row in reversed(rows):
        if row.role == CHAT_ROLE_USER:
            history.append(HumanMessage(content=row.content))
        else:
            history.append(AIMessage(content=row.content))
    return history


def read_text(content) -> str:
    """Model content is a string, or a list of blocks like {"type": "text", "text": "..."}."""
    if isinstance(content, str):
        return content
    text = ""
    for block in content:
        if isinstance(block, str):
            text += block
        elif isinstance(block, dict) and block.get("type") == "text":
            text += block.get("text", "")
    return text


def count_chat_answers(rfp_id: int) -> int:
    """How many answer versions the chat has written for this RFP (used to detect a change)."""
    session = SessionLocal()
    try:
        return session.scalar(
            select(func.count(Answer.id))
            .join(Question, Question.id == Answer.question_id)
            .where(Question.rfp_id == rfp_id, Answer.origin == ANSWER_ORIGIN_CHAT)
        )
    finally:
        session.close()


def stream_chat_reply(rfp_id: int, user_text: str) -> Iterator[dict]:
    """Save the user's message, run the agent and yield events: {"type": "token", "text": ...}
    for each piece of the reply, and {"type": "status", "text": ...} when the agent starts a tool."""
    save_message(rfp_id, CHAT_ROLE_USER, user_text)
    if not get_settings().ai_configured:
        yield {"type": "token", "text": NOT_CONFIGURED_TEXT}
        return

    reply = ""
    try:
        agent = build_chat_agent(rfp_id)
        stream = agent.stream(
            {"messages": load_history(rfp_id)},
            config={"recursion_limit": AGENT_RECURSION_LIMIT},
            stream_mode="messages",
        )
        for chunk, metadata in stream:
            # Only the model's own output: tool results come from the "tools" node.
            if not isinstance(chunk, AIMessageChunk) or metadata.get("langgraph_node") != "model":
                continue
            # The first piece of a tool call carries the tool's name; later pieces only carry arguments.
            for tool_call_chunk in chunk.tool_call_chunks:
                tool_name = tool_call_chunk.get("name")
                if tool_name:
                    yield {"type": "status", "text": TOOL_STATUS_LABELS.get(tool_name, DEFAULT_TOOL_STATUS)}
            text = read_text(chunk.content)
            if text != "":
                reply += text
                yield {"type": "token", "text": text}
    except Exception:
        logger.exception("Chat reply failed for RFP %s", rfp_id)
        yield {"type": "token", "text": ERROR_TEXT}
        return

    # Saved only when the reply finished, so a half-written answer never ends up in the history.
    if reply.strip() != "":
        save_message(rfp_id, CHAT_ROLE_ASSISTANT, reply)
