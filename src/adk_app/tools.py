import os
import logging
from typing import List, Optional

from pydantic import ValidationError

logger = logging.getLogger(__name__)

from src.adk_app.models import DraftOutput, ExportedDocument, ResearchOutput, LiteratureReviewOutput
from src.adk_app.prompts import (
    get_domain_guard,
    get_writer_structure,
    get_writer_tone,
)
from src.config import cfg
from src.llm.writer_agent import draft_finance_report, init_openai_client
from src.research.orchestrator import run_research as orchestrate_research
from src.research.literature_review import (
    run_literature_review,
    format_literature_review_for_display,
)
from src.tools.output_formatter import OutputFormatterTool
from src.tools.data_cleaner import clean_and_visualize_dataset
from src.database import Database
from src.utils.spaces import get_spaces_client
from pathlib import Path
from typing import Optional


def _get_latest_uploaded_file(db: Database):
    """Return the most recently uploaded file across sessions."""
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT * FROM uploaded_files
        ORDER BY uploaded_at DESC
        LIMIT 1
        """
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def list_session_files(session_id: Optional[str] = None, limit: int = 10) -> dict:
    """List recently uploaded files for a session (or globally if session_id is omitted)."""
    db = Database()

    try:
        if session_id:
            files = db.list_uploaded_files(session_id)
        else:
            # Global latest files if no session provided
            conn = db.get_connection()
            conn.row_factory = db.get_connection().row_factory
            cur = conn.cursor()
            cur.execute(
                """
                SELECT * FROM uploaded_files
                ORDER BY uploaded_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            files = [dict(r) for r in cur.fetchall()]
            conn.close()
    except Exception as exc:
        return {"success": False, "error": f"Failed to list files: {exc}"}

    return {"success": True, "files": files}


def _resolve_storage_path(file_record: dict, spaces_client):
    storage_path = file_record.get("storage_path") or ""
    filename = file_record.get("filename") or "file"

    if storage_path.startswith("spaces://"):
        if spaces_client is None:
            raise RuntimeError("Spaces credentials are required to download this file. Re-upload the file or set SPACES_* env vars.")

        temp_dir = Path("data/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_path = temp_dir / f"{file_record.get('id')}_{Path(filename).name}"
        object_key = storage_path.replace("spaces://", "")
        spaces_client.download_to_path(object_key, str(temp_path))
        return str(temp_path), temp_path

    if not storage_path or not Path(storage_path).exists():
        raise RuntimeError("Stored file path not found for processing.")

    return storage_path, None


def _get_openai_client():
    config = cfg()
    key = config.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    return init_openai_client(key)


def run_academic_review(topic: str, language: str = "mn") -> dict:
    """
    Search academic databases and synthesize a literature review.

    This tool searches Semantic Scholar and OpenAlex for academic papers
    on the given topic, then synthesizes findings into a structured
    literature review with key themes and research gaps.

    The user must approve the review before main research can proceed.

    Args:
        topic: The research topic to search for in academic databases.
        language: Output language code - "mn" for Mongolian (default), "en" for English.

    Returns:
        A dictionary containing:
        - success: bool indicating if the search succeeded
        - data: Full literature review data (papers, summary, themes, gaps, search_query)
        - formatted_display: IMPORTANT - A complete markdown-formatted literature review
          that you MUST show to the user. It includes all papers with titles, authors,
          year, citations, DOI links, abstracts, synthesis, themes, and gaps.
        - paper_count: Number of papers found
        - requires_approval: Always True - wait for user approval before proceeding
    """
    if not topic or not topic.strip():
        return {"success": False, "error": "Topic must be a non-empty string."}

    client = _get_openai_client()
    domain_guard = get_domain_guard()
    config = cfg()

    try:
        review = run_literature_review(
            topic=topic,
            domain_guard=domain_guard,
            client=client,
            semantic_scholar_key=config.get("SEMANTIC_SCHOLAR_API_KEY"),
            openalex_email=config.get("OPENALEX_EMAIL"),
            ufe_email=config.get("UFE_REPOSITORY_EMAIL"),
            ufe_password=config.get("UFE_REPOSITORY_PASSWORD"),
            max_papers_per_source=5,
            language=language,
        )
    except Exception as exc:
        logger.error(f"run_academic_review failed: {exc}", exc_info=True)
        return {"success": False, "error": f"Literature review failed: {exc}"}

    output = LiteratureReviewOutput(
        papers=review.papers,
        summary=review.summary,
        themes=review.themes,
        gaps=review.gaps,
        approved=False,
        search_query=review.search_query,
    )

    return {
        "success": True,
        "data": output.model_dump(),
        "formatted_display": format_literature_review_for_display(review, language=language),
        "requires_approval": True,
        "paper_count": len(review.papers),
    }


def run_research(topic: str) -> dict:
    """Plan and execute deep research for the provided finance topic."""
    if not topic or not topic.strip():
        return {"success": False, "error": "Topic must be a non-empty string."}

    client = _get_openai_client()
    domain_guard = get_domain_guard()
    tavily_key = os.getenv("TAVILY_API_KEY")

    try:
        research = orchestrate_research(
            topic=topic,
            domain_guard=domain_guard,
            client=client,
            tavily_key=tavily_key,
        )
    except Exception as exc:
        logger.error(f"run_research failed: {exc}", exc_info=True)
        return {"success": False, "error": f"run_research failed: {exc}"}

    output = ResearchOutput(
        plan=research.get("plan", {}),
        brief=research.get("brief", ""),
        references=list(research.get("references", [])),
    )
    return {"success": True, "data": output.model_dump()}


def draft_report(
    topic: str,
    brief: str,
    references: Optional[List[str]],
    language: str = "mn",
) -> dict:
    """Draft the final finance report given research brief and references."""
    if not brief or not brief.strip():
        return {"success": False, "error": "Brief must be supplied to draft the report."}

    client = _get_openai_client()
    domain_guard = get_domain_guard()
    tone = get_writer_tone()
    structure = get_writer_structure()
    config = cfg()

    refs = references or []

    try:
        report = draft_finance_report(
            client=client,
            domain_guard=domain_guard,
            tone=tone,
            structure=structure,
            research_question=topic,
            brief=brief,
            references=refs,
            model=config["OPENAI_PRO_MODEL"],
            language=language,
        )
    except Exception as exc:
        logger.error(f"draft_report failed: {exc}", exc_info=True)
        return {"success": False, "error": f"draft_report failed: {exc}"}

    return {
        "success": True,
        "data": DraftOutput(report_markdown=report).model_dump(),
    }


def export_report(
    report_markdown: str,
    filename_prefix: Optional[str],
) -> dict:
    """Persist the generated report to a .docx file."""
    if not report_markdown or not report_markdown.strip():
        return {"success": False, "error": "Report markdown must be supplied to export."}

    formatter = OutputFormatterTool()
    prefix = filename_prefix or "ufe_finance_report"
    try:
        doc = formatter(
            report_markdown,
            out_dir="outputs",
            filename_prefix=prefix,
        )
    except Exception as exc:
        logger.error(f"export_report failed: {exc}", exc_info=True)
        return {"success": False, "error": f"export_report failed: {exc}"}

    try:
        exported = ExportedDocument.model_validate(doc).model_dump()
    except ValidationError:
        # fall back to manual construction if python-docx output changes
        fallback = ExportedDocument(
            path=doc.get("path", ""),
            text=doc.get("text"),
        )
        exported = fallback.model_dump()

    return {"success": True, "data": exported}


def clean_dataset(
    session_id: Optional[str] = None,
    file_id: Optional[int] = None,
    instructions: str = "",
    model: str = "gpt-4o-mini",
    visualizations: Optional[List[str]] = None,
) -> dict:
    """Clean a CSV/Excel upload per instructions and return artifacts + download links."""
    if not instructions or not instructions.strip():
        return {"success": False, "error": "instructions is required"}

    db = Database()

    file_record = None
    derived_session_id = session_id

    if not file_id and not session_id:
        file_record = _get_latest_uploaded_file(db)
        if not file_record:
            return {"success": False, "error": "No uploaded files found. Please upload a CSV/Excel first."}
        derived_session_id = file_record.get("session_id")
    elif file_id:
        file_record = db.get_uploaded_file(file_id)
        if not file_record:
            return {"success": False, "error": "File not found"}
        derived_session_id = derived_session_id or file_record.get("session_id")
    else:
        # Fallback to most recent file in the session
        if not derived_session_id:
            return {"success": False, "error": "File not found and no session_id provided"}
        files = db.list_uploaded_files(derived_session_id)
        if not files:
            return {"success": False, "error": "No uploaded files found for this session"}
        file_record = files[0]

    if session_id and file_record.get("session_id") != session_id:
        return {"success": False, "error": "File does not belong to this session"}

    session = db.get_session(derived_session_id)
    if not session:
        return {"success": False, "error": "Session not found"}

    file_type = (file_record.get("file_type") or "").lower()
    if file_type not in (
        "text/csv",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ):
        return {"success": False, "error": "Cleaning is supported for CSV/Excel files only."}

    spaces_client = get_spaces_client()
    temp_path = None

    try:
        process_path, temp_path = _resolve_storage_path(file_record, spaces_client)
        filename_prefix = Path(file_record.get("filename") or f"file_{file_id}").stem

        cleaning_result = clean_and_visualize_dataset(
            file_path=process_path,
            instructions=instructions,
            model_override=model,
            filename_prefix=filename_prefix,
            out_dir="data/outputs",
            visualizations=visualizations,
        )

        metadata = {
            "source_file_id": file_id,
            "provider": "openai",
            "model": model,
            "applied_steps": cleaning_result.applied_steps,
            "plan": cleaning_result.plan,
            "warnings": cleaning_result.warnings,
            "cleaned_file": cleaning_result.cleaned_file,
            "matrix_file": cleaning_result.matrix_file,
            "visualizations": cleaning_result.visualizations,
        }

        artifact = db.create_artifact(
            session_id=derived_session_id,
            artifact_type="data_cleaning",
            title=f"Cleaned: {file_record.get('filename') or 'Dataset'}",
            content=cleaning_result.summary_md,
            research_brief=None,
            reference_list=None,
            file_url=(cleaning_result.cleaned_file or {}).get("download_url"),
            metadata=metadata,
            content_format="markdown",
        )

        return {
            "success": True,
            "data": {
                "artifact": artifact,
                "cleaned_file": cleaning_result.cleaned_file,
                "matrix_file": cleaning_result.matrix_file,
                "warnings": cleaning_result.warnings,
                "applied_steps": cleaning_result.applied_steps,
            },
        }

    except Exception as exc:
        return {"success": False, "error": f"clean_dataset failed: {exc}"}
    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)


def recommend_statistical_method(
    topic: str,
    research_question: str = "",
    data_type: str = "unknown",
    sample_size: str = "unknown",
    variables: str = "",
    goal: str = "",
    language: str = "mn",
) -> dict:
    """
    Recommend appropriate statistical methodology for research.

    Suggests methods like DEA, SFA, CBA, regression, ANOVA, etc. based on
    the research context, data type, and goals.

    Args:
        topic: Research topic
        research_question: Specific research question
        data_type: Type of data (panel, time series, cross-sectional, etc.)
        sample_size: Approximate sample size or "unknown"
        variables: Description of variables (dependent, independent)
        goal: Research goal (causal inference, prediction, description, efficiency analysis, etc.)
        language: Output language - "mn" for Mongolian (default), "en" for English

    Returns:
        Dict with recommended methods, requirements, advantages, limitations, and guidance
    """
    from src.research.methodology_advisor import (
        recommend_methodology,
        format_methodology_recommendation,
    )

    if not topic or not topic.strip():
        return {"success": False, "error": "Topic is required for methodology recommendation."}

    client = _get_openai_client()
    config = cfg()

    try:
        recommendation = recommend_methodology(
            client=client,
            topic=topic,
            research_question=research_question,
            data_type=data_type,
            sample_size=sample_size,
            variables=variables,
            goal=goal,
            model=config["OPENAI_PRO_MODEL"],
            language=language,
        )

        formatted = format_methodology_recommendation(recommendation, language=language)

        return {
            "success": True,
            "data": {
                "recommendation": recommendation,
                "formatted_display": formatted,
            },
        }

    except Exception as exc:
        logger.error(f"recommend_statistical_method failed: {exc}", exc_info=True)
        return {"success": False, "error": f"Methodology recommendation failed: {exc}"}


def build_function_tools_openai() -> List[dict]:
    """Convert Python functions to OpenAI function schemas."""
    return [
        {
            "type": "function",
            "function": {
                "name": "run_academic_review",
                "description": "Search academic databases (Semantic Scholar, OpenAlex, UFE Repository) and synthesize a literature review with papers, themes, and gaps. Returns formatted markdown that MUST be shown to the user. Requires user approval before proceeding.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "Research topic to search for in academic databases",
                        },
                        "language": {
                            "type": "string",
                            "enum": ["mn", "en"],
                            "description": "Output language code - 'mn' for Mongolian (default), 'en' for English",
                        },
                    },
                    "required": ["topic"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "run_research",
                "description": "Plan and execute deep web research for a finance topic. Returns research brief and references.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "Finance research topic to investigate",
                        },
                    },
                    "required": ["topic"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "draft_report",
                "description": "Draft the final finance report given research brief and references. Must be called AFTER run_research.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "Research topic/question",
                        },
                        "brief": {
                            "type": "string",
                            "description": "Research brief from run_research",
                        },
                        "references": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of reference URLs",
                        },
                        "language": {
                            "type": "string",
                            "enum": ["mn", "en"],
                            "description": "Output language - 'mn' for Mongolian (default), 'en' for English",
                        },
                    },
                    "required": ["topic", "brief"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "export_report",
                "description": "Export the report markdown to a .docx file for download.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "report_markdown": {
                            "type": "string",
                            "description": "Report content in markdown format",
                        },
                        "filename_prefix": {
                            "type": "string",
                            "description": "Optional filename prefix (default: 'ufe_finance_report')",
                        },
                    },
                    "required": ["report_markdown"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_session_files",
                "description": "List recently uploaded files for the session or globally.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "session_id": {
                            "type": "string",
                            "description": "Optional session ID to filter files",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of files to return (default: 10)",
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "clean_dataset",
                "description": "Clean and visualize uploaded CSV/Excel dataset per instructions using OpenAI.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "session_id": {
                            "type": "string",
                            "description": "Session ID",
                        },
                        "file_id": {
                            "type": "integer",
                            "description": "File ID to process",
                        },
                        "instructions": {
                            "type": "string",
                            "description": "Cleaning instructions",
                        },
                        "model": {
                            "type": "string",
                            "description": "OpenAI model (default: gpt-4o-mini)",
                        },
                        "visualizations": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional list of visualization types",
                        },
                    },
                    "required": ["instructions"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "recommend_statistical_method",
                "description": "Recommend appropriate statistical methodology (DEA, SFA, CBA, regression, ANOVA, etc.) based on research context and goals.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "Research topic",
                        },
                        "research_question": {
                            "type": "string",
                            "description": "Specific research question",
                        },
                        "data_type": {
                            "type": "string",
                            "description": "Type of data (panel, time series, cross-sectional, etc.)",
                        },
                        "sample_size": {
                            "type": "string",
                            "description": "Approximate sample size or 'unknown'",
                        },
                        "variables": {
                            "type": "string",
                            "description": "Description of dependent and independent variables",
                        },
                        "goal": {
                            "type": "string",
                            "description": "Research goal (causal inference, prediction, description, efficiency analysis, etc.)",
                        },
                        "language": {
                            "type": "string",
                            "enum": ["mn", "en"],
                            "description": "Output language - 'mn' for Mongolian (default), 'en' for English",
                        },
                    },
                    "required": ["topic"],
                },
            },
        },
    ]


def get_tool_functions() -> dict:
    """Return dict mapping function names to callable functions for OpenAI agent."""
    return {
        "run_academic_review": run_academic_review,
        "run_research": run_research,
        "draft_report": draft_report,
        "export_report": export_report,
        "list_session_files": list_session_files,
        "clean_dataset": clean_dataset,
        "recommend_statistical_method": recommend_statistical_method,
    }
