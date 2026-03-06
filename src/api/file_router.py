"""File upload, processing, formatting, and cleaning routes."""

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from src.api.format_utils import (
    export_content,
    format_with_chatgpt,
    resolve_storage_path,
    safe_filename_prefix,
)
from src.tools.data_cleaner import clean_and_visualize_dataset
from src.tools.file_processor import FileProcessor
from src.utils.spaces import get_spaces_client


class FormatArtifactRequest(BaseModel):
    instructions: Optional[str] = None
    model: Optional[str] = None


class DataCleaningRequest(BaseModel):
    instructions: str
    model: Optional[str] = None
    visualizations: Optional[List[str]] = None


def build_file_router(db, upload_dir: Path) -> APIRouter:
    """Create router for file-related endpoints."""
    router = APIRouter()

    upload_dir.mkdir(parents=True, exist_ok=True)

    @router.post("/api/sessions/{session_id}/upload")
    async def upload_file(session_id: str, file: UploadFile = File(...)):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        if not FileProcessor.is_supported(file.filename):
            raise HTTPException(status_code=400, detail="Unsupported file type. Supported: PDF, CSV, Excel")

        file_id = str(uuid.uuid4())
        file_ext = Path(file.filename).suffix
        storage_filename = f"{file_id}{file_ext}"
        content = await file.read()

        spaces_client = get_spaces_client()
        storage_path: str = ""
        file_url: Optional[str] = None

        if spaces_client:
            try:
                object_key = f"uploads/{session_id}/{storage_filename}"
                file_url = spaces_client.upload_file(
                    file_content=content,
                    object_key=object_key,
                    content_type=file.content_type,
                    make_public=False,
                )
                storage_path = f"spaces://{object_key}"
                print(f"✅ File uploaded to Spaces: {file_url}")
            except Exception as e:
                print(f"⚠️ Spaces upload failed, falling back to local storage: {e}")
                spaces_client = None

        if not spaces_client:
            local_path = upload_dir / session_id
            local_path.mkdir(parents=True, exist_ok=True)
            file_path = local_path / storage_filename
            with open(file_path, "wb") as f:
                f.write(content)
            storage_path = str(file_path)
            print(f"📁 File saved locally: {storage_path}")

        file_type = FileProcessor.get_file_type(file.filename) or "application/octet-stream"
        file_record = db.create_uploaded_file(
            session_id=session_id,
            filename=file.filename,
            file_type=file_type,
            storage_path=storage_path,
            file_size=len(content),
        )

        if file_url:
            file_record["file_url"] = file_url

        try:
            if storage_path.startswith("spaces://") and spaces_client is not None:
                temp_dir = Path("data/temp")
                temp_dir.mkdir(parents=True, exist_ok=True)
                temp_path = temp_dir / storage_filename
                object_key = storage_path.replace("spaces://", "")
                spaces_client.download_to_path(object_key, str(temp_path))
                process_path = str(temp_path)
            else:
                process_path = storage_path

            result = FileProcessor.process_file(process_path)

            if storage_path.startswith("spaces://"):
                Path(process_path).unlink(missing_ok=True)

            if result["success"]:
                db.update_uploaded_file(
                    file_record["id"],
                    processed=True,
                    extracted_content=result["content"],
                    metadata=result.get("metadata", {}),
                )
                file_record["processed"] = True
                file_record["extraction_success"] = True
            else:
                db.update_uploaded_file(
                    file_record["id"],
                    processed=True,
                    metadata={"error": result.get("error")},
                )
                file_record["processed"] = True
                file_record["extraction_success"] = False
                file_record["error"] = result.get("error")
        except Exception as e:
            file_record["extraction_error"] = str(e)

        return file_record

    @router.get("/api/sessions/{session_id}/files")
    async def list_files(session_id: str):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        files = db.list_uploaded_files(session_id)
        return {"files": files}

    @router.post("/api/sessions/{session_id}/files/{file_id}/format")
    async def format_uploaded_file(session_id: str, file_id: int, request: FormatArtifactRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        file_record = db.get_uploaded_file(file_id)
        if not file_record or file_record.get("session_id") != session_id:
            raise HTTPException(status_code=404, detail="File not found for this session")

        content = file_record.get("extracted_content") or ""
        spaces_client = get_spaces_client()
        temp_path: Optional[Path] = None
        storage_path = file_record.get("storage_path") or ""

        if not content.strip():
            try:
                if storage_path.startswith("spaces://"):
                    if spaces_client is None:
                        raise HTTPException(
                            status_code=400,
                            detail="File is stored in Spaces; cannot download to format without Spaces credentials.",
                        )
                    temp_dir = Path("data/temp")
                    temp_dir.mkdir(parents=True, exist_ok=True)
                    temp_path = temp_dir / f"{file_id}_{Path(file_record.get('filename') or 'file')}"
                    object_key = storage_path.replace("spaces://", "")
                    spaces_client.download_to_path(object_key, str(temp_path))
                    process_path = str(temp_path)
                else:
                    process_path = storage_path
                    if not process_path or not Path(process_path).exists():
                        raise HTTPException(status_code=400, detail="Stored file path not found for formatting.")

                result = FileProcessor.process_file(process_path)
                if not result.get("success"):
                    raise HTTPException(status_code=400, detail=result.get("error", "File processing failed"))

                content = result.get("content") or ""
                db.update_uploaded_file(
                    file_id,
                    processed=True,
                    extracted_content=content,
                    metadata=result.get("metadata", {}),
                )
            finally:
                if temp_path:
                    temp_path.unlink(missing_ok=True)

        if not content.strip():
            raise HTTPException(status_code=400, detail="No extracted content available to format.")

        try:
            formatted = format_with_chatgpt(
                content=content,
                language=session.get("language") or "mn",
                topic=session.get("topic") or (file_record.get("filename") or "Uploaded file"),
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
                filename_prefix=file_record.get("filename") or f"formatted_{file_id}",
                export_format="docx",
            )
        except Exception as e:
            export_result = {"export_error": str(e)}

        formatted_artifact = db.create_artifact(
            session_id=session_id,
            artifact_type="formatted_file",
            title=f"Formatted: {file_record.get('filename') or 'Uploaded file'}",
            content=formatted,
            research_brief=None,
            reference_list=None,
            file_url=(export_result or {}).get("download_url"),
            metadata={
                "source_file_id": file_id,
                "filename": file_record.get("filename"),
                "provider": "openai",
                "model": request.model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                "instructions": request.instructions,
                "formatted_at": datetime.utcnow().isoformat(),
                "export": export_result if export_result and "export_error" not in export_result else None,
                "export_error": export_result.get("export_error") if export_result else None,
            },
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

    @router.post("/api/sessions/{session_id}/files/{file_id}/clean")
    async def clean_uploaded_file(session_id: str, file_id: int, request: DataCleaningRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        file_record = db.get_uploaded_file(file_id)
        if not file_record or file_record.get("session_id") != session_id:
            raise HTTPException(status_code=404, detail="File not found for this session")

        if not request.instructions.strip():
            raise HTTPException(status_code=400, detail="instructions is required for cleaning.")

        file_type = (file_record.get("file_type") or "").lower()
        if file_type not in (
            "text/csv",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ):
            raise HTTPException(status_code=400, detail="Cleaning is supported for CSV/Excel files only.")

        spaces_client = get_spaces_client()
        temp_path: Optional[Path] = None

        try:
            process_path, temp_path = resolve_storage_path(file_record, spaces_client)
            filename_prefix = safe_filename_prefix(Path(file_record.get("filename") or f"file_{file_id}").stem)

            cleaning_result = clean_and_visualize_dataset(
                file_path=process_path,
                instructions=request.instructions,
                model_override=request.model,
                filename_prefix=filename_prefix,
                out_dir="data/outputs",
                visualizations=request.visualizations,
            )
        except HTTPException:
            raise
        except RuntimeError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Cleaning failed: {str(e)}")
        finally:
            if temp_path:
                temp_path.unlink(missing_ok=True)

        artifact_metadata = {
            "source_file_id": file_id,
            "provider": "openai",
            "model": request.model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "applied_steps": cleaning_result.applied_steps,
            "plan": cleaning_result.plan,
            "warnings": cleaning_result.warnings,
            "cleaned_file": cleaning_result.cleaned_file,
            "matrix_file": cleaning_result.matrix_file,
            "visualizations": cleaning_result.visualizations,
        }

        artifact = db.create_artifact(
            session_id=session_id,
            artifact_type="data_cleaning",
            title=f"Cleaned: {file_record.get('filename') or 'Dataset'}",
            content=cleaning_result.summary_md,
            research_brief=None,
            reference_list=None,
            file_url=(cleaning_result.cleaned_file or {}).get("download_url"),
            metadata=artifact_metadata,
            content_format="markdown",
        )

        preview_rows = cleaning_result.cleaned_df.head(50).to_dict(orient="records")

        return {
            "success": True,
            "artifact": artifact,
            "cleaned_file": cleaning_result.cleaned_file,
            "matrix_file": cleaning_result.matrix_file,
            "visualizations": cleaning_result.visualizations,
            "plan": cleaning_result.plan,
            "applied_steps": cleaning_result.applied_steps,
            "warnings": cleaning_result.warnings,
            "preview_rows": preview_rows,
            "row_count": len(cleaning_result.cleaned_df),
            "columns": list(cleaning_result.cleaned_df.columns.astype(str).tolist()),
        }

    return router
