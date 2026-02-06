import os
from typing import Any, Dict, Optional
import uuid

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.adk_app.agent import build_agent
from src.adk_app.session_service import SessionService


class ChatRequest(BaseModel):
    user_id: str = Field(default="web-user")
    session_id: str = Field(default="session-1")
    message: str = Field(min_length=1, description="User message content")
    language: str = Field(default="mn", description="Session language (mn or en)")


class ChatResponse(BaseModel):
    role: str
    content: str
    session_id: str


class SessionRequest(BaseModel):
    user_id: str = Field(default="web-user")
    session_id: Optional[str] = None
    language: str = Field(default="mn")


class SessionResponse(BaseModel):
    session_id: str
    user_id: str
    language: str


app = FastAPI(title="UFE Research Writer Web API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenAI agent and session service
session_service = SessionService(db_path="data/agent_sessions.db")
agent = build_agent()


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Send a message to the agent and get response."""
    user_id = request.user_id
    session_id = request.session_id

    # Ensure session exists
    if not session_service.has_session(user_id, session_id):
        session_service.create_session(user_id, session_id, language=request.language)

    # Get conversation history
    history = session_service.get_messages(user_id, session_id)
    history.append({"role": "user", "content": request.message})

    # Run agent
    try:
        response = agent.run(messages=history)
        assistant_response = response.get("content", "")

        # Save response to session
        session_service.add_message(user_id, session_id, response)

        return ChatResponse(
            role="assistant",
            content=assistant_response,
            session_id=session_id
        )

    except Exception as e:
        import logging
        logging.error(f"Agent chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")


@app.post("/sessions", response_model=SessionResponse)
async def create_session(request: SessionRequest) -> SessionResponse:
    """Create a new session."""
    session_id = request.session_id or str(uuid.uuid4())
    user_id = request.user_id

    # Create session if it doesn't exist
    if not session_service.has_session(user_id, session_id):
        session_service.create_session(user_id, session_id, language=request.language)

    return SessionResponse(
        session_id=session_id,
        user_id=user_id,
        language=request.language
    )


@app.get("/sessions/{session_id}")
async def get_session(session_id: str, user_id: str = "web-user"):
    """Get session information."""
    if not session_service.has_session(user_id, session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    messages = session_service.get_messages(user_id, session_id)
    state = session_service.get_state(user_id, session_id)
    language = session_service.get_session_language(user_id, session_id)

    return {
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        "message_count": len(messages),
        "state": state,
    }


@app.get("/healthz")
async def healthcheck():
    """Health check endpoint."""
    return {"status": "ok", "service": "ufe-research-writer"}


def main():
    """Run the web server."""
    load_dotenv()
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        "run_adk_web:app",
        host="0.0.0.0",
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    main()

