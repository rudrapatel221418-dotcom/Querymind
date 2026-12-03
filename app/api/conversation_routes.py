"""Conversation history routes for QueryMind (Phase 12)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_current_user
from app.api.schemas import (
    ConversationCreateRequest,
    ConversationDetail,
    ConversationSummary,
)
from app.security.auth_handler import UserAccount
from app.services.history_store import history_store


router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("", response_model=List[ConversationSummary])
def list_conversations(
    current_user: UserAccount = Depends(get_current_user),
) -> List[ConversationSummary]:
    """Retrieve conversations (all users for admin, own conversations otherwise)."""
    items = history_store.list_conversations(
        current_user.username,
        is_admin=(current_user.role == "admin"),
    )
    return [ConversationSummary(**item) for item in items]


@router.post("", response_model=ConversationDetail, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest,
    current_user: UserAccount = Depends(get_current_user),
) -> ConversationDetail:
    """Create a new conversation session for the current user."""
    conv = history_store.create_conversation(
        username=current_user.username,
        title=payload.title,
    )
    return ConversationDetail(**conv)


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    current_user: UserAccount = Depends(get_current_user),
) -> ConversationDetail:
    """Retrieve a single conversation and its message history."""
    conv = history_store.get_conversation(
        conversation_id=conversation_id,
        username=current_user.username,
        is_admin=(current_user.role == "admin"),
    )
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' not found.",
        )
    return ConversationDetail(**conv)
