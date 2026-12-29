"""Shapes used when the AI model reads questions out of an RFP file."""
from pydantic import BaseModel


# No Optional fields on purpose: some AI providers reject them. "" means "not given".
class ParsedQuestion(BaseModel):
    question_number: str = ""
    section: str = ""
    text: str


class QuestionList(BaseModel):
    # A list must be wrapped in an object for function calling.
    questions: list[ParsedQuestion]
