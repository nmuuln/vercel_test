"""Workspace, project, session, and chat routes for the Notebook-style UI."""

import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    topic: Optional[str] = None
    language: str = "mn"
    project_id: Optional[str] = None
    context_limit_value: int = 80
    title: Optional[str] = None


class SessionResponse(BaseModel):
    id: str
    created_at: str
    updated_at: str
    topic: Optional[str]
    language: str
    status: str


class ChatMessage(BaseModel):
    message: str
    language: Optional[str] = None


class ProjectCreateRequest(BaseModel):
    name: Optional[str] = None
    research_type: str
    topic: str
    language: str = "en"
    domain: Optional[str] = None
    tools_allowed: Dict[str, bool] = Field(default_factory=dict)
    create_initial_session: bool = True
    context_limit_value: int = 80


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    research_type: Optional[str] = None
    topic: Optional[str] = None
    language: Optional[str] = None
    domain: Optional[str] = None
    tools_allowed: Optional[Dict[str, bool]] = None


class ProjectSessionCreateRequest(BaseModel):
    title: Optional[str] = None
    context_limit_value: int = 80
    carryover_prompt: Optional[str] = None


class SystemPromptUpdateRequest(BaseModel):
    prompt: str
    autosave: bool = False


class NoteSaveRequest(BaseModel):
    content_md: str
    title: Optional[str] = None


class ReferencePinRequest(BaseModel):
    pinned: bool


URL_PATTERN = re.compile(r"https?://[^\s\]\)>\"']+")


def build_workspace_router(db, agent, session_service) -> APIRouter:
    """Create a router for project/session/workspace/chat endpoints."""
    router = APIRouter()

    def _get_request_user_id(request: Request) -> str:
        return (request.headers.get("x-user-id") or "web-user").strip() or "web-user"

    def _require_project_access(project: Optional[Dict[str, Any]], user_id: str):
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        owner = (project.get("owner_user_id") or "").strip()
        if owner and owner != user_id:
            raise HTTPException(status_code=403, detail="You do not have permission to modify this project")

    def _normalize_tools_allowed(tools: Optional[Dict[str, bool]]) -> Dict[str, bool]:
        defaults = {
            "web_browsing": True,
            "pdf_reader": True,
            "code_execution": False,
            "internal_docs": False,
        }
        if not tools:
            return defaults
        normalized = defaults.copy()
        for key, value in tools.items():
            normalized[str(key)] = bool(value)
        return normalized

    def _generate_system_prompt_template(
        research_type: str,
        topic: str,
        language: str,
        domain: Optional[str],
        tools_allowed: Dict[str, bool],
    ) -> str:
        tool_lines = []
        for tool, enabled in tools_allowed.items():
            tool_label = tool.replace("_", " ").title()
            tool_lines.append(f"- {tool_label}: {'allowed' if enabled else 'not allowed'}")

        return (
            "You are a senior research copilot operating inside a structured workspace.\n\n"
            f"Research Type: {research_type}\n"
            f"Topic: {topic}\n"
            f"Output Language: {language}\n"
            f"Field/Domain: {domain or 'general'}\n\n"
            "Operating Rules:\n"
            "- Keep answers evidence-based and explicit about assumptions.\n"
            "- Track decisions, open questions, and next steps clearly.\n"
            "- Use references whenever claims rely on external sources.\n"
            "- If data is missing, state what is unknown before inferring.\n\n"
            "Allowed Tools:\n"
            f"{chr(10).join(tool_lines)}\n\n"
            "Session Behavior:\n"
            "- Respect session context limits and prepare concise handoff summaries.\n"
            "- Keep notepad-oriented outputs useful for project continuity.\n"
            "- Prefer concise structure: summary, evidence, risks, next actions.\n"
        )

    def _ensure_legacy_project(user_id: str = "web-user") -> str:
        project_id = "legacy-import-project"
        project = db.get_project(project_id)
        if project:
            return project_id

        tools_allowed = _normalize_tools_allowed(None)
        db.create_project(
            project_id=project_id,
            name="Imported Sessions",
            research_type="literature_review",
            topic="General research",
            language="en",
            domain="general",
            tools_allowed=tools_allowed,
            owner_user_id=user_id,
            metadata={"created_via": "legacy_fallback"},
        )
        db.upsert_system_prompt(
            prompt_id=f"sp_{project_id}",
            project_id=project_id,
            generated_prompt=_generate_system_prompt_template(
                research_type="literature_review",
                topic="General research",
                language="en",
                domain="general",
                tools_allowed=tools_allowed,
            ),
            updated_by_user_id=user_id,
        )
        return project_id

    def _validate_system_prompt(prompt_text: str):
        if not isinstance(prompt_text, str):
            raise HTTPException(status_code=400, detail="Prompt must be a string")
        if "\x00" in prompt_text:
            raise HTTPException(status_code=400, detail="Prompt contains invalid control characters")
        stripped = prompt_text.strip()
        if len(stripped) < 20:
            raise HTTPException(status_code=400, detail="Prompt is too short (minimum 20 characters)")
        if len(stripped) > 20000:
            raise HTTPException(status_code=400, detail="Prompt is too long (maximum 20000 characters)")

    def _extract_references_from_text(text: str, max_refs: int = 8) -> List[Dict[str, str]]:
        if not text:
            return []

        matches = list(URL_PATTERN.finditer(text))
        if not matches:
            return []

        seen = set()
        refs = []
        for match in matches:
            url = match.group(0).rstrip(".,;")
            if url in seen:
                continue
            seen.add(url)

            start = max(0, match.start() - 80)
            end = min(len(text), match.end() + 120)
            snippet = text[start:end].replace("\n", " ").strip()
            parsed = urlparse(url)
            title = parsed.netloc or "Reference"
            refs.append(
                {
                    "title": title,
                    "source_url": url,
                    "source_type": "url",
                    "snippet": snippet[:240],
                }
            )
            if len(refs) >= max_refs:
                break
        return refs

    def _build_handoff_summary(session_id: str) -> Dict[str, Any]:
        messages = db.get_messages(session_id, limit=200)
        refs = db.list_references(session_id, limit=20)
        topic = (db.get_session(session_id) or {}).get("topic") or "Untitled topic"

        assistant_messages = [m for m in messages if m.get("role") == "assistant"]
        user_messages = [m for m in messages if m.get("role") == "user"]

        recent_assistant_points = []
        for msg in assistant_messages[-5:]:
            line = (msg.get("content") or "").strip().split("\n")[0][:180]
            if line:
                recent_assistant_points.append(f"- {line}")

        open_questions = []
        for msg in user_messages[-8:]:
            content = (msg.get("content") or "").strip()
            if "?" in content:
                open_questions.append(f"- {content[:180]}")
            if len(open_questions) >= 4:
                break

        important_refs = []
        for ref in refs:
            important_refs.append(
                {
                    "title": ref.get("title"),
                    "url": ref.get("source_url"),
                    "snippet": (ref.get("snippet") or "")[:200],
                    "timestamp": ref.get("created_at"),
                    "pinned": bool(ref.get("pinned")),
                }
            )
        important_refs = important_refs[:8]

        summary_work_done = "Completed work in this session:\n" + (
            "\n".join(recent_assistant_points) if recent_assistant_points else "- Initial scoping and exploration completed."
        )
        summary_state = (
            f"Current state for topic '{topic}':\n"
            "- Decisions and assumptions are captured in session messages and notepad.\n"
            "- Continue from the latest assistant guidance and pinned references."
        )
        open_questions_text = "Open questions and next steps:\n" + (
            "\n".join(open_questions) if open_questions else "- Confirm the next sub-problem and preferred depth."
        )

        ref_lines = []
        for ref in important_refs[:5]:
            title = ref.get("title") or "Reference"
            url = ref.get("url") or "N/A"
            ref_lines.append(f"- {title}: {url}")

        carryover_prompt = (
            f"You are continuing project work for topic: {topic}.\n"
            "Use this handoff summary before responding.\n\n"
            f"{summary_work_done}\n\n"
            f"{summary_state}\n\n"
            f"{open_questions_text}\n\n"
            "Important references:\n"
            f"{chr(10).join(ref_lines) if ref_lines else '- No references captured yet.'}\n"
            "Start by restating current status and proposing the immediate next action."
        )

        return {
            "summary_work_done": summary_work_done,
            "summary_state": summary_state,
            "open_questions": open_questions_text,
            "important_refs": important_refs,
            "carryover_prompt": carryover_prompt,
        }

    def _create_handoff_and_next_session(session_id: str, trigger_reason: str = "limit_reached") -> Dict[str, Any]:
        source_session = db.get_session(session_id)
        if not source_session:
            raise HTTPException(status_code=404, detail="Session not found")
        if source_session.get("status") == "handoff":
            existing_handoff = db.get_latest_handoff_for_session(session_id)
            if existing_handoff:
                to_session_id = existing_handoff.get("to_session_id")
                return {
                    "handoff": existing_handoff,
                    "new_session": db.get_session(to_session_id) if to_session_id else None,
                    "summary": {
                        "summary_work_done": existing_handoff.get("summary_work_done"),
                        "summary_state": existing_handoff.get("summary_state"),
                        "open_questions": existing_handoff.get("open_questions"),
                        "important_refs": existing_handoff.get("important_refs", []),
                        "carryover_prompt": existing_handoff.get("carryover_prompt"),
                    },
                }

        project_id = source_session.get("project_id") or _ensure_legacy_project(source_session.get("owner_user_id") or "web-user")
        if not source_session.get("project_id"):
            db.update_session(session_id, project_id=project_id)
            source_session = db.get_session(session_id) or source_session

        summary = _build_handoff_summary(session_id)
        new_session_id = str(uuid.uuid4())

        new_session = db.create_session(
            session_id=new_session_id,
            topic=source_session.get("topic"),
            language=source_session.get("language") or "en",
            metadata={"handoff_from": session_id, "trigger_reason": trigger_reason},
            project_id=project_id,
            title=f"Session {int(source_session.get('sequence_no') or 1) + 1}",
            context_limit_kind=source_session.get("context_limit_kind") or "message_count",
            context_limit_value=int(source_session.get("context_limit_value") or 80),
            owner_user_id=source_session.get("owner_user_id") or "web-user",
            carryover_prompt=summary["carryover_prompt"],
            handoff_from_session_id=session_id,
        )

        db.get_or_create_note_doc(project_id=project_id, session_id=new_session_id, title="Handoff Notes")
        db.upsert_note_doc(
            project_id=project_id,
            session_id=new_session_id,
            content_md=(
                "## Session Handoff Summary\n\n"
                f"{summary['summary_work_done']}\n\n"
                f"{summary['summary_state']}\n\n"
                f"{summary['open_questions']}\n"
            ),
            title="Handoff Notes",
        )

        handoff = db.create_session_handoff(
            from_session_id=session_id,
            to_session_id=new_session_id,
            summary_work_done=summary["summary_work_done"],
            summary_state=summary["summary_state"],
            open_questions=summary["open_questions"],
            important_refs=summary["important_refs"],
            carryover_prompt=summary["carryover_prompt"],
            trigger_reason=trigger_reason,
        )

        db.update_session(session_id, status="handoff", closed_at=datetime.utcnow().isoformat())

        return {
            "handoff": handoff,
            "new_session": new_session,
            "summary": summary,
        }

    def _get_active_system_prompt(project_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not project_id:
            return None
        prompt_record = db.get_system_prompt(project_id)
        if not prompt_record:
            return None
        active_prompt = prompt_record.get("generated_prompt") or ""
        if prompt_record.get("active_mode") == "edited" and prompt_record.get("edited_prompt"):
            active_prompt = prompt_record.get("edited_prompt") or active_prompt
        prompt_record["active_prompt"] = active_prompt
        return prompt_record

    def _build_workspace_payload(session_id: str) -> Dict[str, Any]:
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        project_id = session.get("project_id")
        if not project_id:
            project_id = _ensure_legacy_project(session.get("owner_user_id") or "web-user")
            db.update_session(session_id, project_id=project_id)
            session = db.get_session(session_id) or session
        project = db.get_project(project_id) if project_id else None
        sessions = db.list_project_sessions(project_id) if project_id else []
        messages = db.get_messages(session_id, limit=300)
        references = db.list_references(session_id, limit=200)
        note = db.get_note_doc(session_id) or db.get_or_create_note_doc(
            project_id=project_id,
            session_id=session_id,
            title=f"Notes - {session.get('title') or session.get('topic') or 'Session'}",
        )
        prompt_record = _get_active_system_prompt(project_id)
        latest_handoff = db.get_latest_handoff_for_session(session_id)

        message_count = db.get_session_message_count(session_id)
        if session.get("context_limit_kind") == "message_count":
            if int(session.get("context_used") or 0) != message_count:
                db.update_session(session_id, context_used=message_count)
                session = db.get_session(session_id) or session

        return {
            "session": session,
            "project": project,
            "project_sessions": sessions,
            "messages": messages,
            "references": references,
            "note": note,
            "system_prompt": prompt_record,
            "latest_handoff": latest_handoff,
            "context": {
                "kind": session.get("context_limit_kind") or "message_count",
                "used": int(session.get("context_used") or 0),
                "limit": int(session.get("context_limit_value") or 80),
                "percentage": min(
                    100,
                    int((int(session.get("context_used") or 0) / max(1, int(session.get("context_limit_value") or 80))) * 100),
                ),
            },
        }

    @router.post("/api/projects")
    async def create_project(project_data: ProjectCreateRequest, request: Request):
        user_id = _get_request_user_id(request)
        project_id = str(uuid.uuid4())
        tools_allowed = _normalize_tools_allowed(project_data.tools_allowed)
        project_name = (project_data.name or project_data.topic[:80]).strip() or "Untitled Project"
        now = datetime.utcnow().isoformat()

        project = db.create_project(
            project_id=project_id,
            name=project_name,
            research_type=project_data.research_type,
            topic=project_data.topic,
            language=project_data.language,
            domain=project_data.domain,
            tools_allowed=tools_allowed,
            owner_user_id=user_id,
            metadata={"created_via": "wizard", "created_at": now},
        )

        generated_prompt = _generate_system_prompt_template(
            research_type=project_data.research_type,
            topic=project_data.topic,
            language=project_data.language,
            domain=project_data.domain,
            tools_allowed=tools_allowed,
        )
        db.upsert_system_prompt(
            prompt_id=f"sp_{project_id}",
            project_id=project_id,
            generated_prompt=generated_prompt,
            edited_prompt=None,
            active_mode="generated",
            updated_by_user_id=user_id,
        )

        initial_session = None
        if project_data.create_initial_session:
            session_id = str(uuid.uuid4())
            initial_session = db.create_session(
                session_id=session_id,
                topic=project_data.topic,
                language=project_data.language,
                project_id=project_id,
                title="Session 1",
                context_limit_kind="message_count",
                context_limit_value=max(20, project_data.context_limit_value),
                owner_user_id=user_id,
                metadata={"created_via": "project_create"},
            )
            db.get_or_create_note_doc(project_id=project_id, session_id=session_id, title="Research Notes")

        return {"project": project, "initial_session": initial_session}

    @router.get("/api/projects")
    async def list_projects(request: Request, limit: int = 50, offset: int = 0):
        user_id = _get_request_user_id(request)
        projects = db.list_projects(owner_user_id=user_id, limit=limit, offset=offset)
        return {"projects": projects, "limit": limit, "offset": offset}

    @router.get("/api/projects/{project_id}")
    async def get_project(project_id: str, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)
        sessions = db.list_project_sessions(project_id=project_id, limit=100)
        prompt = _get_active_system_prompt(project_id)
        return {"project": project, "sessions": sessions, "system_prompt": prompt}

    @router.patch("/api/projects/{project_id}")
    async def update_project(project_id: str, updates: ProjectUpdateRequest, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)

        payload = updates.model_dump(exclude_none=True)
        if "tools_allowed" in payload:
            payload["tools_allowed_json"] = _normalize_tools_allowed(payload.pop("tools_allowed"))
        updated = db.update_project(project_id, **payload)
        return {"project": updated}

    @router.get("/api/projects/{project_id}/sessions")
    async def list_project_sessions(project_id: str, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)
        sessions = db.list_project_sessions(project_id=project_id)
        return {"sessions": sessions}

    @router.post("/api/projects/{project_id}/sessions")
    async def create_project_session(project_id: str, data: ProjectSessionCreateRequest, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)

        session_id = str(uuid.uuid4())
        session = db.create_session(
            session_id=session_id,
            topic=project.get("topic"),
            language=project.get("language") or "en",
            metadata={"created_via": "project_session_create"},
            project_id=project_id,
            title=data.title or f"Session {db.get_next_sequence_no(project_id)}",
            context_limit_kind="message_count",
            context_limit_value=max(20, data.context_limit_value),
            owner_user_id=user_id,
            carryover_prompt=data.carryover_prompt,
        )
        db.get_or_create_note_doc(project_id=project_id, session_id=session_id, title="Research Notes")
        return {"session": session}

    @router.get("/api/projects/{project_id}/system-prompt")
    async def get_project_system_prompt(project_id: str, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)
        prompt = _get_active_system_prompt(project_id)
        if not prompt:
            raise HTTPException(status_code=404, detail="System prompt not found")
        return prompt

    @router.put("/api/projects/{project_id}/system-prompt")
    async def save_project_system_prompt(project_id: str, payload: SystemPromptUpdateRequest, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)

        prompt = db.get_system_prompt(project_id)
        if not prompt:
            raise HTTPException(status_code=404, detail="System prompt not found")

        _validate_system_prompt(payload.prompt)
        updated = db.save_edited_system_prompt(
            project_id=project_id,
            edited_prompt=payload.prompt.strip(),
            updated_by_user_id=user_id,
        )
        if not updated:
            raise HTTPException(status_code=500, detail="Failed to save system prompt")
        updated["active_prompt"] = updated.get("edited_prompt") or updated.get("generated_prompt")
        return updated

    @router.post("/api/projects/{project_id}/system-prompt/reset")
    async def reset_project_system_prompt(project_id: str, request: Request):
        user_id = _get_request_user_id(request)
        project = db.get_project(project_id)
        _require_project_access(project, user_id)
        updated = db.reset_system_prompt_to_generated(project_id=project_id, updated_by_user_id=user_id)
        if not updated:
            raise HTTPException(status_code=500, detail="Failed to reset system prompt")
        updated["active_prompt"] = updated.get("generated_prompt")
        return updated

    @router.get("/api/sessions/{session_id}/workspace")
    async def get_workspace(session_id: str):
        return _build_workspace_payload(session_id)

    @router.put("/api/sessions/{session_id}/note")
    async def save_session_note(session_id: str, payload: NoteSaveRequest):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        project_id = session.get("project_id")
        if not project_id:
            raise HTTPException(status_code=400, detail="Session is not linked to a project")
        note = db.upsert_note_doc(
            project_id=project_id,
            session_id=session_id,
            content_md=payload.content_md,
            title=payload.title,
        )
        return {"note": note}

    @router.get("/api/sessions/{session_id}/references")
    async def get_session_references(session_id: str):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        references = db.list_references(session_id=session_id)
        return {"references": references}

    @router.patch("/api/references/{reference_id}")
    async def pin_session_reference(reference_id: int, payload: ReferencePinRequest):
        ref = db.set_reference_pin(reference_id=reference_id, pinned=payload.pinned)
        if not ref:
            raise HTTPException(status_code=404, detail="Reference not found")
        return ref

    @router.post("/api/sessions/{session_id}/handoff")
    async def manual_session_handoff(session_id: str):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        result = _create_handoff_and_next_session(session_id=session_id, trigger_reason="manual")
        return {"handoff_created": True, **result}

    @router.post("/api/sessions", response_model=SessionResponse)
    async def create_session(session_data: SessionCreate, request: Request):
        user_id = _get_request_user_id(request)

        project_id = session_data.project_id or _ensure_legacy_project(user_id)
        if project_id:
            project = db.get_project(project_id)
            _require_project_access(project, user_id)

        session_id = str(uuid.uuid4())
        session = db.create_session(
            session_id=session_id,
            topic=session_data.topic,
            language=session_data.language,
            project_id=project_id,
            title=session_data.title,
            context_limit_kind="message_count",
            context_limit_value=max(20, session_data.context_limit_value),
            owner_user_id=user_id,
            metadata={"created_via": "legacy_create_session"},
        )
        if project_id:
            db.get_or_create_note_doc(project_id=project_id, session_id=session_id, title="Research Notes")
        return session

    @router.get("/api/sessions")
    async def list_sessions(limit: int = 50, offset: int = 0, project_id: Optional[str] = None):
        sessions = db.list_sessions(limit=limit, offset=offset, project_id=project_id)
        return {"sessions": sessions, "limit": limit, "offset": offset}

    @router.get("/api/sessions/{session_id}")
    async def get_session(session_id: str):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        artifacts = db.list_artifacts(session_id)
        files = db.list_uploaded_files(session_id)
        messages = db.get_messages(session_id)

        return {
            "session": session,
            "artifacts": artifacts,
            "files": files,
            "messages": messages,
        }

    @router.delete("/api/sessions/{session_id}")
    async def delete_session(session_id: str):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        db.update_session(session_id, status="deleted")
        return {"message": "Session deleted successfully"}

    @router.post("/api/sessions/{session_id}/messages")
    async def save_message(session_id: str, message: dict):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        role = message.get("role", "user")
        content = message.get("content", "")
        metadata = message.get("metadata")

        db.add_message(session_id, role=role, content=content, metadata=metadata)

        return {"success": True}

    @router.get("/api/sessions/{session_id}/messages")
    async def get_messages(session_id: str, limit: int = 100):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        messages = db.get_messages(session_id, limit=limit)
        return {"messages": messages}

    @router.post("/api/sessions/{session_id}/agent-chat")
    async def agent_chat(session_id: str, message: dict, request: Request):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        user_message = (message.get("content", "") or "").strip()
        if not user_message:
            raise HTTPException(status_code=400, detail="Message content is required")

        session_language = session.get("language", "mn")
        user_id = _get_request_user_id(request)
        context_limit_value = int(session.get("context_limit_value") or 80)

        current_count = db.get_session_message_count(session_id)
        db.update_session(session_id, context_used=current_count)
        if current_count >= context_limit_value:
            handoff_result = _create_handoff_and_next_session(session_id, trigger_reason="limit_reached")
            return {
                "role": "system",
                "content": "Session limit reached. A new session was created with handoff context.",
                "session_id": session_id,
                "handoff_created": True,
                "new_session_id": handoff_result["new_session"]["id"],
                "handoff_summary": handoff_result["summary"],
            }

        is_first_message = not session_service.has_session(user_id, session_id)
        history: List[Dict[str, Any]] = []
        if is_first_message:
            session_service.create_session(user_id, session_id, language=session_language)

            active_prompt_record = _get_active_system_prompt(session.get("project_id"))
            if active_prompt_record and active_prompt_record.get("active_prompt"):
                history.append({"role": "system", "content": active_prompt_record.get("active_prompt")})

            if session.get("carryover_prompt"):
                history.append({"role": "system", "content": f"Carryover context:\n{session.get('carryover_prompt')}"})

            language_name = "Mongolian" if session_language == "mn" else "English"
            language_context = f"[Session language: {language_name} ({session_language})] "
            user_message = language_context + user_message

        history.extend(session_service.get_messages(user_id, session_id))
        history.append({"role": "user", "content": user_message})

        try:
            response = agent.run(messages=history)
            assistant_response = response.get("content", "")

            session_service.add_message(user_id, session_id, {"role": "user", "content": user_message})
            assistant_session_message: Dict[str, Any] = {"role": "assistant", "content": assistant_response}
            if isinstance(response, dict) and response.get("tool_calls"):
                assistant_session_message["tool_calls"] = response.get("tool_calls")
            session_service.add_message(user_id, session_id, assistant_session_message)

            db.add_message(session_id, role="user", content=user_message)
            assistant_message_id = db.add_message(
                session_id,
                role="assistant",
                content=assistant_response,
                metadata=response.get("metadata") if isinstance(response, dict) else None,
            )

            extracted_refs = _extract_references_from_text(assistant_response)
            saved_refs = []
            for ref in extracted_refs:
                saved_refs.append(
                    db.add_reference(
                        session_id=session_id,
                        message_id=assistant_message_id,
                        title=ref.get("title") or "Reference",
                        source_url=ref.get("source_url"),
                        source_type=ref.get("source_type"),
                        snippet=ref.get("snippet"),
                    )
                )

            updated_count = db.get_session_message_count(session_id)
            db.update_session(session_id, context_used=updated_count)

            handoff_payload = None
            if updated_count >= context_limit_value:
                handoff_result = _create_handoff_and_next_session(session_id, trigger_reason="limit_reached")
                handoff_payload = {
                    "handoff_created": True,
                    "new_session_id": handoff_result["new_session"]["id"],
                    "handoff_summary": handoff_result["summary"],
                }

            response_payload = {
                "role": "assistant",
                "content": assistant_response,
                "session_id": session_id,
                "references": saved_refs,
                "context": {
                    "used": updated_count,
                    "limit": context_limit_value,
                    "percentage": min(100, int((updated_count / max(1, context_limit_value)) * 100)),
                },
            }
            if handoff_payload:
                response_payload.update(handoff_payload)
            return response_payload

        except Exception as e:
            import logging

            logging.error(f"Agent chat error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")

    @router.post("/api/sessions/{session_id}/chat")
    async def chat(session_id: str, message: ChatMessage):
        session = db.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        db.add_message(session_id, role="user", content=message.message)

        response = {
            "message": "Message received. Use /research and /report endpoints for now.",
            "session_id": session_id,
        }

        db.add_message(session_id, role="assistant", content=response["message"])

        return response

    return router
