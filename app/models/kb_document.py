from datetime import datetime
from typing import Optional

from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.constants import KB_STATUS_PROCESSING


class KbDocument(Base):
    """A document the bid manager uploaded to build the answer library."""

    __tablename__ = "kb_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str] = mapped_column()
    file_path: Mapped[str] = mapped_column()
    # "past_bid" or "company_doc"
    doc_type: Mapped[str] = mapped_column()
    # Company docs only ("" for a past bid).
    title: Mapped[str] = mapped_column(default="")
    # Past bids only: the client, other names it is called by (comma-separated), and its industry.
    client_name: Mapped[str] = mapped_column(default="")
    client_aliases: Mapped[str] = mapped_column(default="")
    client_industry: Mapped[str] = mapped_column(default="")
    # YYYY-MM-DD
    doc_date: Mapped[str] = mapped_column()
    status: Mapped[str] = mapped_column(default=KB_STATUS_PROCESSING)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    entry_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
