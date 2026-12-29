from pydantic import BaseModel


class SourceContextItem(BaseModel):
    section: str
    text: str


class SourceDetail(BaseModel):
    ref_id: str
    title: str
    section: str
    client: str
    category: str
    text: str
    # Other entries of the same document, so the reader sees the surroundings.
    context: list[SourceContextItem]
