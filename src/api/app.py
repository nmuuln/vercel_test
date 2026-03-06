"""FastAPI application wiring for all API routers."""

import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.adk_app.agent import build_agent
from src.adk_app.session_service import SessionService
from src.api.artifact_router import build_artifact_router
from src.api.file_router import build_file_router
from src.api.research_router import build_research_router
from src.api.workspace_router import build_workspace_router
from src.database import Database

load_dotenv()

app = FastAPI(title="UFE Research Writer API")

session_service = SessionService(db_path="data/agent_sessions.db")
agent = build_agent()
db = Database(db_path=os.getenv("DATABASE_PATH", "data/app.db"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

upload_dir = Path("data/uploads")
upload_dir.mkdir(parents=True, exist_ok=True)

app.include_router(build_workspace_router(db=db, agent=agent, session_service=session_service))
app.include_router(build_file_router(db=db, upload_dir=upload_dir))
app.include_router(build_research_router(db=db))
app.include_router(build_artifact_router(db=db))


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
