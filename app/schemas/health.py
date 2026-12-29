from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    ai_configured: bool
    embeddings_configured: bool
