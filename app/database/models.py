"""
SQLAlchemy ORM models for QueryMind's Application Metadata DB (`querymind_app`).

Purpose:
    Separates application metadata (conversations, messages, query audit logs)
    from the read-only business database (`querymind_db`).
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Conversation(Base):
    """Represents a multi-turn chat session belonging to a user."""

    __tablename__ = "conversations"

    conversation_id = Column(String(36), primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    title = Column(String(150), nullable=False, default="New Conversation")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    messages = relationship(
        "ConversationMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ConversationMessage.message_id",
    )


class ConversationMessage(Base):
    """Stores individual user and assistant turns inside a conversation."""

    __tablename__ = "conversation_messages"

    message_id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(
        String(36),
        ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(String(64), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)
    generated_sql = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now)

    conversation = relationship("Conversation", back_populates="messages")


class QueryAuditLog(Base):
    """Stores every query execution attempt for history and usage analytics."""

    __tablename__ = "query_audit_logs"

    log_id = Column(String(36), primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    role_name = Column(String(40), nullable=False)
    conversation_id = Column(String(36), nullable=True, index=True)
    question = Column(Text, nullable=False)
    generated_sql = Column(Text, nullable=True)
    referenced_tables = Column(Text, nullable=True)  # Comma-separated table names
    success = Column(Boolean, nullable=False, default=False)
    row_count = Column(Integer, nullable=False, default=0)
    retry_count = Column(Integer, nullable=False, default=0)
    execution_time_ms = Column(Float, nullable=False, default=0.0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, index=True)
