from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.constants import QUESTION_STATUS_PENDING


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    rfp_id: Mapped[int] = mapped_column(ForeignKey("rfps.id"))
    # Position in the file: 1, 2, 3...
    order_no: Mapped[int] = mapped_column()
    # The client's own numbering, e.g. "2.1" ("" when the file has none).
    question_number: Mapped[str] = mapped_column(default="")
    section: Mapped[str] = mapped_column(default="")
    text: Mapped[str] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column()
    classifier_confidence: Mapped[Optional[float]] = mapped_column()
    needs_human: Mapped[bool] = mapped_column(default=False)
    # Example: "Sensitive topic: a person decides"
    review_reason: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(default=QUESTION_STATUS_PENDING)
    # List of retrieved-match dictionaries (see spec 3.7).
    retrieved_matches: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    rfp: Mapped["Rfp"] = relationship(back_populates="questions")
    answers: Mapped[list["Answer"]] = relationship(
        back_populates="question", order_by="Answer.version"
    )
    reviews: Mapped[list["Review"]] = relationship(back_populates="question")
