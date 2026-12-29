"""Checks that the AI keys in .env really work. Prints OK or FAIL for each call.

Run from the project root:  python scripts/smoke_test_ai.py
"""
import sys
from pathlib import Path

# Lets "from app..." work when this file is run directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel  # noqa: E402

from app.services.ai_client import get_chat_model, get_embeddings  # noqa: E402


class QuestionLabel(BaseModel):
    number: int
    category: str


class QuestionLabelList(BaseModel):
    # A list must be wrapped in an object for function calling.
    labels: list[QuestionLabel]


def check_smart_model() -> str:
    reply = get_chat_model().invoke("Reply with the single word: pong")
    return reply.text.strip()


def check_fast_model() -> str:
    reply = get_chat_model(fast=True).invoke("Reply with the single word: pong")
    return reply.text.strip()


def check_structured_output() -> str:
    model = get_chat_model().with_structured_output(QuestionLabelList, method="function_calling")
    prompt = (
        "Give each question a category (pricing, security or general):\n"
        "1. What is your total price?\n"
        "2. How is data encrypted?\n"
        "3. Where is your head office?"
    )
    result = model.invoke(prompt)
    return ", ".join(f"{label.number}={label.category}" for label in result.labels)


def check_embeddings() -> str:
    vector = get_embeddings().embed_query("How often do you back up data?")
    return f"vector size {len(vector)}"


def run_check(name: str, check_function) -> None:
    try:
        detail = check_function()
        print(f"OK   {name}: {detail}")
    except Exception as error:  # we want to print every kind of failure
        print(f"FAIL {name}: {error}")


def main() -> None:
    run_check("smart chat model", check_smart_model)
    run_check("fast chat model", check_fast_model)
    run_check("structured output (list)", check_structured_output)
    run_check("embeddings", check_embeddings)


if __name__ == "__main__":
    main()
