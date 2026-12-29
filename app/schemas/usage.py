from pydantic import BaseModel


class ModelUsage(BaseModel):
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float | None  # null when the model has no price in config.py


class UsageSummary(BaseModel):
    calls: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float | None  # null when any model has no known price
    models: list[ModelUsage]
