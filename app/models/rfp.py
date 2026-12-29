from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.constants import RFP_STATUS_UPLOADED


class Rfp(Base):
    __tablename__ = "rfps"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_name: Mapped[str] = mapped_column()
    client_industry: Mapped[str] = mapped_column()
    file_name: Mapped[str] = mapped_column()
    file_path: Mapped[str] = mapped_column()
    version: Mapped[int] = mapped_column(default=1)
    # Set only for a revised upload; points at the earlier RFP version.
    parent_rfp_id: Mapped[Optional[int]] = mapped_column(ForeignKey("rfps.id"))
    status: Mapped[str] = mapped_column(default=RFP_STATUS_UPLOADED)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    questions: Mapped[list["Question"]] = relationship(
        back_populates="rfp", order_by="Question.order_no"
    )
