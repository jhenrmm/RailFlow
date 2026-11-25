import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
)
from app.services import chat, rate_limit, security
from app.services.llm import ChatUnavailableError, InvalidChatResponseError

logger = logging.getLogger("transito.chat_api")

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def send_message(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user),
):
    """Send a message to the travel chatbot.

    Chat is the only AI feature. It is authenticated, per-user rate limited,
    bounded by tool-call/history/response limits, and returns 503 when Ollama is
    unavailable so route analysis is unaffected.
    """
    rate_limit.guard_chat_request(current_user.id)
    try:
        return chat.chat(db, current_user, req.message, req.conversation_id)
    except chat.ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found")
    except ChatUnavailableError:
        logger.warning("Chat provider unavailable")
        raise HTTPException(status_code=503, detail="Chat service is unavailable")
    except InvalidChatResponseError:
        logger.exception("Chat provider returned an invalid response")
        raise HTTPException(status_code=502, detail="Chat service returned an invalid response")
    except chat.ChatPersistenceError:
        raise HTTPException(status_code=500, detail="Could not save conversation")


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user),
    limit: int = Query(20, ge=1, le=100),
):
    return chat.list_conversations(db, current_user.id, limit=limit)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user),
):
    try:
        return chat.conversation_detail(db, current_user.id, conversation_id)
    except chat.ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found")


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user),
):
    try:
        chat.delete_conversation(db, current_user.id, conversation_id)
    except chat.ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found")
    except chat.ChatPersistenceError:
        raise HTTPException(status_code=500, detail="Could not delete conversation")
