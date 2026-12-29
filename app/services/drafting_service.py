"""Writes an answer from approved content only (never for sensitive questions)."""
from langchain_core.messages import HumanMessage, SystemMessage

from app.prompts import DRAFTING_PROMPT
from app.services.ai_client import get_chat_model

INSUFFICIENT_MARKER = "INSUFFICIENT"
MAX_SOURCES = 3


def read_reply_text(content) -> str:
    """The reply content can be None, a string, or a list of blocks like {"type": "text", "text": ...}."""
    if content is None:
        return ""
    if isinstance(content, list):
        text_parts = []
        for block in content:
            if isinstance(block, dict):
                text_parts.append(str(block.get("text", "")))
            elif isinstance(block, str):
                text_parts.append(block)
        return "".join(text_parts).strip()
    return str(content).strip()


def draft_answer(question_text: str, usable_matches: list[dict], client_name: str) -> str:
    """Return the drafted answer, or INSUFFICIENT_MARKER when the content does not answer it."""
    if len(usable_matches) == 0:
        return INSUFFICIENT_MARKER

    source_blocks = []
    for number, match in enumerate(usable_matches[:MAX_SOURCES], start=1):
        source_blocks.append(f"Source {number}:\n{match['answer_text']}")
    user_text = (
        f"Client: {client_name}\n\n"
        f"Question: {question_text}\n\n"
        "Approved content:\n" + "\n\n".join(source_blocks)
    )

    model = get_chat_model()
    reply = model.invoke([SystemMessage(content=DRAFTING_PROMPT), HumanMessage(content=user_text)])
    draft_text = read_reply_text(reply.content)

    # Empty text is no answer. Models also write "INSUFFICIENT: the content..." or lower case.
    if draft_text == "" or draft_text.upper().startswith(INSUFFICIENT_MARKER):
        return INSUFFICIENT_MARKER
    return draft_text
