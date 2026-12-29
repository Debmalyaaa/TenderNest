# Importing every model here makes sure SQLAlchemy knows all tables.
from app.models.answer import Answer
from app.models.chat_message import ChatMessage
from app.models.question import Question
from app.models.review import Review
from app.models.rfp import Rfp
from app.models.ai_usage import AiUsage
from app.models.kb_document import KbDocument
