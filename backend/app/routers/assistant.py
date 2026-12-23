from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import AssistantChatRequest
from app.services.assistant_service import AssistantService

router = APIRouter(prefix="/api/assistant", tags=["AI Financial Assistant"])


@router.post("/chat")
def chat_with_assistant(
    payload: AssistantChatRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    history = [h.model_dump() for h in payload.history]
    return AssistantService(db).answer_question(user_id, payload.message, history=history)
