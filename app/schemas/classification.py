"""Shapes used when the AI model classifies questions."""
from pydantic import BaseModel


class ClassificationResult(BaseModel):
    # Position of the question inside the batch that was sent (0, 1, 2...).
    question_index: int
    category: str
    confidence: float


class ClassificationList(BaseModel):
    # A list must be wrapped in an object for function calling.
    results: list[ClassificationResult]
