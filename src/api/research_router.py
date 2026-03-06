"""Research and report generation routes."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.llm.writer_agent import draft_finance_report, init_openai_client
from src.pipeline import run_literature_review_phase, run_pipeline, run_pipeline_with_literature
from src.tools.file_processor import summarize_file_content
from src.tools.output_formatter import OutputFormatterTool
from src.utils.spaces import get_spaces_client


class ResearchRequest(BaseModel):
    topic: str
    language: str = "mn"
    use_uploaded_files: bool = True


class LiteratureReviewRequest(BaseModel):
    topic: str
    max_papers_per_source: int = 5


class LiteratureReviewApproval(BaseModel):
    approved: bool
    modifications: Optional[str] = None


class ResearchWithLiteratureRequest(BaseModel):
    topic: str
    language: str = "mn"
    use_uploaded_files: bool = True


class ReportRequest(BaseModel):
    topic: str
    research_brief: str
    references: str
    language: str = "mn"


def build_research_router(db) -> APIRouter:
    """Create router for research and report endpoints."""
    router = APIRouter()

    @router.post("/api/sessions/{session_id}/research")
    async def run_research(session_id: str, request: ResearchRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        db.update_session(session_id, topic=request.topic, language=request.language)

        additional_context = ""
        if request.use_uploaded_files:
            files = db.list_uploaded_files(session_id)
            processed_files = [f for f in files if f.get("processed")]

            if processed_files:
                context_parts = ["=== Uploaded Reference Materials ===\\n"]
                for file in processed_files:
                    if file.get("extracted_content"):
                        context_parts.append(f"\\n--- {file['filename']} ---")
                        summary = summarize_file_content(file["extracted_content"], max_chars=3000)
                        context_parts.append(summary)

                additional_context = "\\n".join(context_parts)

        try:
            result = run_pipeline(
                topic=request.topic,
                language=request.language,
                additional_context=additional_context,
            )

            if result.get("success"):
                db.update_session(
                    session_id,
                    metadata={
                        "research_brief": result.get("brief"),
                        "references": result.get("references"),
                        "context_used": bool(additional_context),
                    },
                )

                return {
                    "success": True,
                    "brief": result.get("brief"),
                    "references": result.get("references"),
                    "preview": result.get("preview"),
                }

            raise HTTPException(status_code=500, detail=result.get("error", "Research failed"))

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Research error: {str(e)}")

    @router.post("/api/sessions/{session_id}/literature-review")
    async def start_literature_review(session_id: str, request: LiteratureReviewRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        try:
            result = run_literature_review_phase(topic=request.topic, max_papers_per_source=request.max_papers_per_source)

            current_metadata = {}
            if session.get("metadata"):
                try:
                    current_metadata = json.loads(session["metadata"]) if isinstance(session["metadata"], str) else session["metadata"]
                except (json.JSONDecodeError, TypeError):
                    current_metadata = {}

            current_metadata["literature_review"] = result.get("review")
            current_metadata["literature_review_status"] = "pending_approval"

            db.update_session(session_id, topic=request.topic, metadata=current_metadata)

            return {
                "success": True,
                "review": result.get("review"),
                "formatted": result.get("formatted"),
                "paper_count": result.get("paper_count"),
                "requires_approval": True,
            }

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Literature review error: {str(e)}")

    @router.post("/api/sessions/{session_id}/literature-review/approve")
    async def approve_literature_review(session_id: str, approval: LiteratureReviewApproval):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        metadata = {}
        if session.get("metadata"):
            try:
                metadata = json.loads(session["metadata"]) if isinstance(session["metadata"], str) else session["metadata"]
            except (json.JSONDecodeError, TypeError):
                metadata = {}

        if "literature_review" not in metadata:
            raise HTTPException(status_code=400, detail="No literature review to approve. Run /literature-review first.")

        if approval.approved:
            metadata["literature_review"]["approved"] = True
            metadata["literature_review_status"] = "approved"
        else:
            metadata["literature_review_status"] = "rejected"

        if approval.modifications:
            metadata["literature_review"]["user_modifications"] = approval.modifications

        db.update_session(session_id, metadata=metadata)

        return {
            "success": True,
            "status": metadata["literature_review_status"],
            "can_proceed": approval.approved,
        }

    @router.post("/api/sessions/{session_id}/research-with-literature")
    async def run_research_with_lit(session_id: str, request: ResearchWithLiteratureRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        metadata = {}
        if session.get("metadata"):
            try:
                metadata = json.loads(session["metadata"]) if isinstance(session["metadata"], str) else session["metadata"]
            except (json.JSONDecodeError, TypeError):
                metadata = {}

        lit_review = metadata.get("literature_review")
        if not lit_review:
            raise HTTPException(status_code=400, detail="No literature review found. Run /literature-review first.")

        if not lit_review.get("approved"):
            raise HTTPException(
                status_code=400,
                detail="Literature review must be approved before proceeding. Call /literature-review/approve first.",
            )

        additional_context = ""
        if request.use_uploaded_files:
            files = db.list_uploaded_files(session_id)
            processed_files = [f for f in files if f.get("processed")]

            if processed_files:
                context_parts = ["=== Uploaded Reference Materials ===\\n"]
                for file in processed_files:
                    if file.get("extracted_content"):
                        context_parts.append(f"\\n--- {file['filename']} ---")
                        summary = summarize_file_content(file["extracted_content"], max_chars=3000)
                        context_parts.append(summary)

                additional_context = "\\n".join(context_parts)

        try:
            result = run_pipeline_with_literature(
                topic=request.topic,
                literature_review_data=lit_review,
                language=request.language,
                additional_context=additional_context,
            )

            if result.get("success"):
                metadata["research_brief"] = result.get("brief")
                metadata["references"] = result.get("references")
                metadata["literature_included"] = result.get("literature_included")

                db.update_session(session_id, metadata=metadata)

                return {
                    "success": True,
                    "brief": result.get("brief"),
                    "references": result.get("references"),
                    "preview": result.get("preview"),
                    "literature_included": result.get("literature_included"),
                    "literature_paper_count": result.get("literature_paper_count"),
                }

            raise HTTPException(status_code=500, detail="Research with literature failed")

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Research error: {str(e)}")

    @router.post("/api/sessions/{session_id}/report")
    async def generate_report_endpoint(session_id: str, request: ReportRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        try:
            base = Path(__file__).parent.parent
            domain_guard = (base / "prompts" / "domain_guard.txt").read_text(encoding="utf-8")
            writer_tone = (base / "prompts" / "writer_tone.txt").read_text(encoding="utf-8")
            writer_structure = (base / "prompts" / "writer_structure.txt").read_text(encoding="utf-8")

            from src.config import cfg

            c = cfg()
            client = init_openai_client(c["OPENAI_API_KEY"])

            refs_list = request.references.split("\\n") if isinstance(request.references, str) else request.references

            report = draft_finance_report(
                client=client,
                domain_guard=domain_guard,
                tone=writer_tone,
                structure=writer_structure,
                research_question=request.topic,
                brief=request.research_brief,
                references=refs_list,
                language=request.language,
            )

            if report:
                formatter = OutputFormatterTool()
                export_result = formatter(
                    report,
                    out_dir="data/outputs",
                    filename_prefix=f"{session_id}_{request.topic[:30]}",
                )

                spaces_client = get_spaces_client()
                file_url = export_result.get("url")

                if spaces_client and export_result.get("filepath"):
                    try:
                        local_file_path = export_result["filepath"]
                        filename = Path(local_file_path).name
                        object_key = f"reports/{session_id}/{filename}"

                        file_url = spaces_client.upload_file_from_path(
                            file_path=local_file_path,
                            object_key=object_key,
                            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            make_public=True,
                        )

                        print(f"✅ Report uploaded to Spaces: {file_url}")

                    except Exception as e:
                        print(f"⚠️ Spaces upload failed for report, using local file: {e}")

                artifact = db.create_artifact(
                    session_id=session_id,
                    title=request.topic,
                    content=report,
                    research_brief=request.research_brief,
                    reference_list=request.references,
                    file_url=file_url,
                    metadata={
                        "language": request.language,
                        "word_count": len(report.split()),
                        "generated_at": datetime.utcnow().isoformat(),
                        "storage": "spaces" if file_url and file_url.startswith("http") else "local",
                    },
                )

                return {
                    "success": True,
                    "artifact_id": artifact["id"],
                    "report": report,
                    "file_url": file_url,
                    "download_filename": export_result.get("filename"),
                }

            raise HTTPException(status_code=500, detail="Report generation failed")

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Report error: {str(e)}")

    return router
