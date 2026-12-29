from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Answer(Base):
    """One version of an answer. Answers are never overwritten, only added."""

    __tablename__ = "answers"
    # Two threads saving at once can never create the same version twice.
    __table_args__ = (UniqueConstraint("question_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    version: Mapped[int] = mapped_column(default=1)
    text: Mapped[str] = mapped_column(Text)
    # List of retrieved-match dictionaries used for this answer.
    source_refs: Mapped[list] = mapped_column(JSON, default=list)
    match_score: Mapped[Optional[float]] = mapped_column()
    # library / ai / option / custom / chat / carried_over
    origin: Mapped[str] = mapped_column()
    approved_by: Mapped[Optional[str]] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    question: Mapped["Question"] = relationship(back_populates="answers")
