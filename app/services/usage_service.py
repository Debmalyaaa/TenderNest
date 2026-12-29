"""Adds up the ai_usage table and turns tokens into an estimated cost."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import MODEL_PRICES_PER_MILLION_TOKENS
from app.models.ai_usage import AiUsage


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Cost in dollars, or None when we do not know this model's price."""
    if model not in MODEL_PRICES_PER_MILLION_TOKENS:
        return None
    input_price, output_price = MODEL_PRICES_PER_MILLION_TOKENS[model]
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def get_usage_summary(db: Session) -> dict:
    rows = db.execute(
        select(
            AiUsage.model,
            func.count(AiUsage.id),
            func.coalesce(func.sum(AiUsage.input_tokens), 0),
            func.coalesce(func.sum(AiUsage.output_tokens), 0),
        ).group_by(AiUsage.model)
    ).all()

    models = []
    total_cost: float | None = 0.0
    for model, calls, input_tokens, output_tokens in rows:
        cost = estimate_cost_usd(model, input_tokens, output_tokens)
        models.append(
            {"model": model, "calls": calls, "input_tokens": input_tokens,
             "output_tokens": output_tokens, "estimated_cost_usd": cost}
        )
        if cost is None or total_cost is None:
            total_cost = None
        else:
            total_cost += cost

    if total_cost is not None:
        total_cost = round(total_cost, 4)
    return {
        "calls": sum(item["calls"] for item in models),
        "input_tokens": sum(item["input_tokens"] for item in models),
        "output_tokens": sum(item["output_tokens"] for item in models),
        "estimated_cost_usd": total_cost,
        "models": models,
    }
