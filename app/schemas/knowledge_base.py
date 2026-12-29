from datetime import datetime

from pydantic import BaseModel, ConfigDict


class KnowledgeBaseStats(BaseModel):
    documents: int
    past_bid: int
    company_doc: int
    approved_in_app: int


# What the AI returns for each entry it finds in a document.
# No Optional fields on purpose: some AI providers reject them. "" means "not given".
class ExtractedEntry(BaseModel):
    section: str = ""
    question: str
    answer: str
    category: str
    client_specific: bool


class ExtractedEntryList(BaseModel):
    # A list must be wrapped in an object for function calling.
    entries: list[ExtractedEntry]


class KbDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    doc_type: str
    title: str
    client_name: str
    client_aliases: str
    client_industry: str
    doc_date: str
    status: str
    error_message: str | None
    entry_count: int
    created_at: datetime


class KbEntryOut(BaseModel):
    ref_id: str
    section: str
    question: str
    answer: str
    category: str
    client_specific: bool
