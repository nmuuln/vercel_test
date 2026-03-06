"""Artifact retrieval, formatting, and export routes."""

import os
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.api.format_utils import export_content, format_with_chatgpt


class FormatArtifactRequest(BaseModel):
    instructions: Optional[str] = None
    model: Optional[str] = None


class ExportArtifactRequest(BaseModel):
    format: str = "docx"
    filename_prefix: Optional[str] = None


def build_artifact_router(db) -> APIRouter:
    """Create router for artifact endpoints."""
    router = APIRouter()

    @router.get("/api/sessions/{session_id}/artifacts")
    async def list_artifacts(session_id: str):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        artifacts = db.list_artifacts(session_id)
        return {"artifacts": artifacts}

    @router.get("/api/artifacts/{artifact_id}")
    async def get_artifact(artifact_id: int):
        artifact = db.get_artifact(artifact_id)
        if not artifact:
            raise HTTPException(status_code=404, detail="Artifact not found")

        return artifact

    @router.post("/api/artifacts/{artifact_id}/format")
    async def format_artifact(artifact_id: int, request: FormatArtifactRequest):
        artifact = db.get_artifact(artifact_id)
        if not artifact:
            raise HTTPException(status_code=404, detail="Artifact not found")

        session = db.get_session(artifact["session_id"])
        if not session:
            raise HTTPException(status_code=404, detail="Session not found for artifact")

        try:
            formatted = format_with_chatgpt(
                content=artifact.get("content") or "",
                language=session.get("language") or "mn",
                topic=session.get("topic") or artifact.get("title") or "Finance research",
                instructions=request.instructions,
                model_override=request.model,
            )
        except RuntimeError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Formatting failed: {str(e)}")

        export_result = None
        try:
            export_result = export_content(
                content=formatted,
                filename_prefix=artifact.get("title") or f"formatted_{artifact_id}",
                export_format="docx",
            )
        except Exception as e:
            export_result = {"export_error": str(e)}

        formatted_title = f"Formatted: {artifact.get('title') or 'Report'}"
        formatted_metadata = {
            "source_artifact_id": artifact_id,
            "provider": "openai",
            "model": request.model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "instructions": request.instructions,
            "formatted_at": datetime.utcnow().isoformat(),
            "export": export_result if export_result and "export_error" not in export_result else None,
            "export_error": export_result.get("export_error") if export_result else None,
        }

        formatted_artifact = db.create_artifact(
            session_id=artifact["session_id"],
            artifact_type="formatted_report",
            title=formatted_title,
            content=formatted,
            research_brief=artifact.get("research_brief"),
            reference_list=artifact.get("reference_list"),
            file_url=(export_result or {}).get("download_url"),
            metadata=formatted_metadata,
            content_format="markdown",
        )

        return {
            "success": True,
            "artifact": formatted_artifact,
            "formatted_content": formatted,
            "download_url": (export_result or {}).get("download_url"),
            "export": export_result if export_result and "export_error" not in export_result else None,
            "export_error": export_result.get("export_error") if export_result else None,
        }

    @router.post("/api/artifacts/{artifact_id}/export")
    async def export_artifact_file(artifact_id: int, request: ExportArtifactRequest):
        artifact = db.get_artifact(artifact_id)
        if not artifact:
            raise HTTPException(status_code=404, detail="Artifact not found")

        content = artifact.get("content") or ""
        if not content.strip():
            raise HTTPException(status_code=400, detail="No content available to export for this artifact.")

        filename_prefix = request.filename_prefix or artifact.get("title") or f"artifact_{artifact_id}"

        try:
            export_result = export_content(
                content=content,
                filename_prefix=filename_prefix,
                export_format=(request.format or "docx").lower(),
            )
        except HTTPException:
            raise
        except RuntimeError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")

        return {
            "success": True,
            "artifact_id": artifact_id,
            **export_result,
        }

    return router
