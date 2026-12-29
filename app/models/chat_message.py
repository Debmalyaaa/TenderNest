from datetime import datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.constants import CHAT_TYPE_TEXT


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    rfp_id: Mapped[int] = mapped_column(ForeignKey("rfps.id"))
    # user / assistant
    role: Mapped[str] = mapped_column()
    content: Mapped[str] = mapped_column(Text)
    # text / welcome / completion
    # (Approval cards are not stored here: the frontend builds them from the
    # live question list, so they never go stale.)
    message_type: Mapped[str] = mapped_column(default=CHAT_TYPE_TEXT)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
