from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Review(Base):
    """The bid manager's decision on one question."""

    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    # approve / edit / reject
    decision: Mapped[str] = mapped_column()
    chosen_option: Mapped[Optional[str]] = mapped_column()
    reviewer: Mapped[Optional[str]] = mapped_column()
    mark_client_specific: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    question: Mapped["Question"] = relationship(back_populates="reviews")
