"""The choices on an approval card."""
from pydantic import BaseModel


class ReviewOption(BaseModel):
    option_id: str  # a match ref_id, or "ai_draft"
    text: str
    source_label: str
    score: float | None
    ref_id: str
    client_specific: bool
    other_client_names: list[str]  # other clients named in the text, for the warning


class ReferenceMatch(BaseModel):
    """Shown for information only. It can never be selected."""
    text: str
    source_label: str
    score: float | None
    ref_id: str
    client_specific: bool
    other_client_names: list[str]  # other clients named in the text, for the warning


class ReviewOptions(BaseModel):
    options: list[ReviewOption]
    reference_only: list[ReferenceMatch]
    default_option_id: str
