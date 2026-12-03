"""
Persistent MySQL conversation and query history store for QueryMind (Phase 14).

Purpose:
    Replaces the temporary in-memory store with SQLAlchemy persistence against
    `querymind_app` (`Conversation`, `ConversationMessage`, `QueryAuditLog`).
    Accepts an injectable `session_factory` for clean unit testing.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy.orm import sessionmaker

from app.database.db_connection import AppSessionLocal
from app.database.models import Conversation, ConversationMessage, QueryAuditLog


class HistoryStore:
    """Persistent repository for conversations, messages, and query audit logs."""

    def __init__(self, session_factory: sessionmaker = AppSessionLocal) -> None:
        self.session_factory = session_factory

    def create_conversation(self, username: str, title: str = "New Conversation") -> Dict[str, Any]:
        """Create a new conversation belonging to `username`."""
        conv_id = str(uuid.uuid4())[:8]
        now = datetime.now(timezone.utc)
        clean_title = title.strip() or "New Conversation"

        with self.session_factory() as db:
            conv = Conversation(
                conversation_id=conv_id,
                user_id=username,
                title=clean_title,
                created_at=now,
                updated_at=now,
            )
            db.add(conv)
            db.commit()
            db.refresh(conv)

            return {
                "conversation_id": conv.conversation_id,
                "username": conv.user_id,
                "title": conv.title,
                "created_at": conv.created_at.isoformat(),
                "updated_at": conv.updated_at.isoformat(),
                "messages": [],
            }

    def list_conversations(self, username: str, is_admin: bool = False) -> List[Dict[str, Any]]:
        """List conversations (all users if `is_admin`, else owned by `username`)."""
        with self.session_factory() as db:
            query = db.query(Conversation)
            if not is_admin:
                query = query.filter(Conversation.user_id == username)
            convs = query.order_by(Conversation.updated_at.desc()).all()
            return [
                {
                    "conversation_id": c.conversation_id,
                    "username": c.user_id,
                    "title": c.title,
                    "created_at": c.created_at.isoformat(),
                    "updated_at": c.updated_at.isoformat(),
                    "message_count": len(c.messages),
                }
                for c in convs
            ]

    def get_conversation(
        self,
        conversation_id: str,
        username: str,
        is_admin: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve a conversation (any user if `is_admin`, else owned by `username`)."""
        with self.session_factory() as db:
            query = db.query(Conversation).filter(
                Conversation.conversation_id == conversation_id
            )
            if not is_admin:
                query = query.filter(Conversation.user_id == username)
            conv = query.first()
            if conv is None:
                return None

            return {
                "conversation_id": conv.conversation_id,
                "username": conv.user_id,
                "title": conv.title,
                "created_at": conv.created_at.isoformat(),
                "updated_at": conv.updated_at.isoformat(),
                "messages": [
                    {
                        "role": m.role,
                        "content": m.content,
                        "sql": m.generated_sql,
                        "timestamp": m.created_at.isoformat(),
                    }
                    for m in conv.messages
                ],
            }

    def add_message(
        self,
        conversation_id: str,
        username: str,
        role: str,
        content: str,
        sql: Optional[str] = None,
    ) -> None:
        """Append a message turn to an existing conversation owned by `username`."""
        now = datetime.now(timezone.utc)
        with self.session_factory() as db:
            conv = (
                db.query(Conversation)
                .filter(
                    Conversation.conversation_id == conversation_id,
                    Conversation.user_id == username,
                )
                .first()
            )
            if conv is None:
                return

            msg = ConversationMessage(
                conversation_id=conversation_id,
                user_id=username,
                role=role,
                content=content,
                generated_sql=sql,
                created_at=now,
            )
            conv.updated_at = now
            db.add(msg)
            db.commit()

    def get_recent_chat_history(
        self,
        conversation_id: Optional[str],
        username: str,
        limit: int = 6,
    ) -> List[Dict[str, str]]:
        """
        Return the last N messages formatted for Groq `chat_history`, including
        previous SQL so follow-up questions can refine the prior query.
        """
        if not conversation_id:
            return []

        conv = self.get_conversation(conversation_id, username)
        if not conv:
            return []

        recent = conv["messages"][-limit:]
        formatted: List[Dict[str, str]] = []
        for m in recent:
            text = m["content"]
            if m["role"] == "assistant" and m.get("sql"):
                text = f"{text}\n[Previous SQL: {m['sql']}]"
            formatted.append({"role": m["role"], "content": text})
        return formatted

    def log_query(
        self,
        username: str,
        role: str,
        question: str,
        sql: Optional[str],
        success: bool,
        row_count: int,
        retry_count: int,
        execution_time_ms: float,
        error_message: Optional[str] = None,
        conversation_id: Optional[str] = None,
        referenced_tables: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Persist a query execution entry for audit, history, and analytics."""
        log_id = str(uuid.uuid4())[:8]
        now = datetime.now(timezone.utc)
        tables_str = ",".join(referenced_tables) if referenced_tables else None

        with self.session_factory() as db:
            entry = QueryAuditLog(
                log_id=log_id,
                user_id=username,
                role_name=role,
                conversation_id=conversation_id,
                question=question,
                generated_sql=sql,
                referenced_tables=tables_str,
                success=success,
                row_count=row_count,
                retry_count=retry_count,
                execution_time_ms=execution_time_ms,
                error_message=error_message,
                created_at=now,
            )
            db.add(entry)
            db.commit()

        return {
            "log_id": log_id,
            "username": username,
            "role": role,
            "conversation_id": conversation_id,
            "question": question,
            "sql": sql,
            "success": success,
            "row_count": row_count,
            "retry_count": retry_count,
            "execution_time_ms": execution_time_ms,
            "error_message": error_message,
            "timestamp": now.isoformat(),
        }

    def get_user_history(
        self,
        username: str,
        limit: int = 50,
        is_admin: bool = False,
    ) -> List[Dict[str, Any]]:
        """Return recent query audit logs (all users if `is_admin`, else `username`)."""
        with self.session_factory() as db:
            query = db.query(QueryAuditLog)
            if not is_admin:
                query = query.filter(QueryAuditLog.user_id == username)
            rows = (
                query.order_by(QueryAuditLog.created_at.desc())
                .limit(limit)
                .all()
            )
            return [
                {
                    "log_id": r.log_id,
                    "username": r.user_id,
                    "role": r.role_name,
                    "conversation_id": r.conversation_id,
                    "question": r.question,
                    "sql": r.generated_sql,
                    "success": r.success,
                    "row_count": r.row_count,
                    "retry_count": r.retry_count,
                    "execution_time_ms": r.execution_time_ms,
                    "error_message": r.error_message,
                    "timestamp": r.created_at.isoformat(),
                }
                for r in rows
            ]


# Shared persistent history store instance
history_store = HistoryStore()
