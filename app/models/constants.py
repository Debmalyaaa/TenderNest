"""Allowed values for status/origin/decision columns, so no code hardcodes strings."""

# RFP status
RFP_STATUS_UPLOADED = "uploaded"
RFP_STATUS_PARSING = "parsing"
RFP_STATUS_CLASSIFYING = "classifying"
RFP_STATUS_RETRIEVING = "retrieving"
RFP_STATUS_DRAFTING = "drafting"
RFP_STATUS_IN_REVIEW = "in_review"
RFP_STATUS_COMPLETED = "completed"
RFP_STATUS_FAILED = "failed"

# Question status
QUESTION_STATUS_PENDING = "pending"
QUESTION_STATUS_DONE_BY_AI = "done_by_ai"
QUESTION_STATUS_NEEDS_REVIEW = "needs_review"
QUESTION_STATUS_APPROVED = "approved"
QUESTION_STATUS_EDITED_AND_APPROVED = "edited_and_approved"
QUESTION_STATUS_REJECTED = "rejected"

# Answer origin
ANSWER_ORIGIN_LIBRARY = "library"
ANSWER_ORIGIN_AI = "ai"
ANSWER_ORIGIN_OPTION = "option"
ANSWER_ORIGIN_CUSTOM = "custom"
ANSWER_ORIGIN_CHAT = "chat"
ANSWER_ORIGIN_CARRIED_OVER = "carried_over"

# Review decision
REVIEW_DECISION_APPROVE = "approve"
REVIEW_DECISION_EDIT = "edit"
REVIEW_DECISION_REJECT = "reject"

# Chat message role
CHAT_ROLE_USER = "user"
CHAT_ROLE_ASSISTANT = "assistant"

# Chat message type
CHAT_TYPE_TEXT = "text"
CHAT_TYPE_WELCOME = "welcome"
CHAT_TYPE_COMPLETION = "completion"

# Knowledge-base document type (the same words are used as source_type in Chroma)
KB_DOC_TYPE_PAST_BID = "past_bid"
KB_DOC_TYPE_COMPANY_DOC = "company_doc"

# Knowledge-base document status
KB_STATUS_PROCESSING = "processing"
KB_STATUS_READY = "ready"
KB_STATUS_FAILED = "failed"

# Question categories that must never get an AI-written answer
SENSITIVE_CATEGORIES = ["pricing", "legal", "security", "new_commitment"]
