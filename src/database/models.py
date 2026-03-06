"""Database models for project/session workspace management."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class Database:
    """SQLite database manager for projects, sessions, messages, and artifacts."""

    def __init__(self, db_path: str = "data/app.db"):
        """Initialize database connection."""
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def get_connection(self):
        """Get database connection with row factory and foreign keys enabled."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _ensure_column(self, cursor: sqlite3.Cursor, table: str, column: str, definition: str):
        """Ensure a column exists on an already-created table."""
        cursor.execute(f"PRAGMA table_info({table})")
        existing_columns = {row[1] for row in cursor.fetchall()}
        if column not in existing_columns:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def _now(self) -> str:
        return datetime.utcnow().isoformat()

    def _safe_json_loads(self, value: Any, default: Any):
        if value is None:
            return default
        if isinstance(value, (dict, list)):
            return value
        if not isinstance(value, str) or not value.strip():
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default

    def _deserialize_row(self, row: sqlite3.Row, json_fields: Optional[List[str]] = None) -> Dict[str, Any]:
        data = dict(row)
        for field in json_fields or []:
            if field in data:
                default = {} if field.endswith("metadata") or field.endswith("_json") else {}
                data[field] = self._safe_json_loads(data[field], default)
        return data

    def init_db(self):
        """Initialize and migrate database schema."""
        conn = self.get_connection()
        cursor = conn.cursor()

        # Projects table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                research_type TEXT NOT NULL,
                topic TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'en',
                domain TEXT,
                tools_allowed_json TEXT NOT NULL DEFAULT '{}',
                owner_user_id TEXT NOT NULL DEFAULT 'web-user',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                archived_at TEXT,
                metadata TEXT
            )
            """
        )

        # Sessions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                project_id TEXT,
                sequence_no INTEGER DEFAULT 1,
                title TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                topic TEXT,
                language TEXT DEFAULT 'mn',
                status TEXT DEFAULT 'active',
                context_limit_kind TEXT DEFAULT 'message_count',
                context_limit_value INTEGER DEFAULT 80,
                context_used INTEGER DEFAULT 0,
                carryover_prompt TEXT,
                handoff_from_session_id TEXT,
                owner_user_id TEXT DEFAULT 'web-user',
                closed_at TEXT,
                metadata TEXT,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
                FOREIGN KEY (handoff_from_session_id) REFERENCES sessions(id) ON DELETE SET NULL
            )
            """
        )

        # Backward-compatible ALTERs for existing deployments
        self._ensure_column(cursor, "sessions", "project_id", "TEXT")
        self._ensure_column(cursor, "sessions", "sequence_no", "INTEGER DEFAULT 1")
        self._ensure_column(cursor, "sessions", "title", "TEXT")
        self._ensure_column(cursor, "sessions", "context_limit_kind", "TEXT DEFAULT 'message_count'")
        self._ensure_column(cursor, "sessions", "context_limit_value", "INTEGER DEFAULT 80")
        self._ensure_column(cursor, "sessions", "context_used", "INTEGER DEFAULT 0")
        self._ensure_column(cursor, "sessions", "carryover_prompt", "TEXT")
        self._ensure_column(cursor, "sessions", "handoff_from_session_id", "TEXT")
        self._ensure_column(cursor, "sessions", "owner_user_id", "TEXT DEFAULT 'web-user'")
        self._ensure_column(cursor, "sessions", "closed_at", "TEXT")

        # System prompts table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS system_prompts (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL UNIQUE,
                generated_prompt TEXT NOT NULL,
                edited_prompt TEXT,
                active_mode TEXT NOT NULL DEFAULT 'generated',
                updated_by_user_id TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
            """
        )

        # Notepad docs
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS note_docs (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                session_id TEXT NOT NULL UNIQUE,
                title TEXT,
                content_md TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            )
            """
        )

        # References table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS session_references (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                message_id INTEGER,
                title TEXT NOT NULL,
                source_url TEXT,
                source_type TEXT,
                snippet TEXT,
                pinned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE SET NULL
            )
            """
        )

        # Handoff records table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS session_handoffs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_session_id TEXT NOT NULL,
                to_session_id TEXT NOT NULL,
                summary_work_done TEXT NOT NULL,
                summary_state TEXT NOT NULL,
                open_questions TEXT NOT NULL,
                important_refs_json TEXT NOT NULL DEFAULT '[]',
                carryover_prompt TEXT NOT NULL,
                trigger_reason TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (from_session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (to_session_id) REFERENCES sessions(id) ON DELETE CASCADE
            )
            """
        )

        # Artifacts table (research reports)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS artifacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                artifact_type TEXT DEFAULT 'report',
                title TEXT,
                content TEXT,
                format TEXT DEFAULT 'markdown',
                research_brief TEXT,
                reference_list TEXT,
                file_url TEXT,
                metadata TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
            )
            """
        )

        # Uploaded files table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS uploaded_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER,
                storage_path TEXT NOT NULL,
                processed BOOLEAN DEFAULT 0,
                extracted_content TEXT,
                metadata TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
            )
            """
        )

        # Messages table (conversation history)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                content_units INTEGER,
                metadata TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
            )
            """
        )
        self._ensure_column(cursor, "messages", "content_units", "INTEGER")

        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_project ON sessions(project_id, updated_at DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_session ON artifacts(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_session ON uploaded_files(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_references_session ON session_references(session_id, created_at DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_handoffs_from_session ON session_handoffs(from_session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_projects_owner ON projects(owner_user_id, updated_at DESC)")

        # Backfill legacy sessions into a default project if project_id is missing.
        default_project_id = "legacy-import-project"
        cursor.execute("SELECT COUNT(*) FROM sessions WHERE project_id IS NULL OR project_id = ''")
        missing_count = cursor.fetchone()[0]

        if missing_count > 0:
            now = self._now()
            cursor.execute(
                """
                INSERT OR IGNORE INTO projects
                (id, name, research_type, topic, language, domain, tools_allowed_json, owner_user_id, created_at, updated_at, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    default_project_id,
                    "Imported Sessions",
                    "literature_review",
                    "Imported legacy sessions",
                    "en",
                    "general",
                    json.dumps({"web_browsing": True, "pdf_reader": True, "code_execution": False, "internal_docs": False}),
                    "web-user",
                    now,
                    now,
                    json.dumps({"source": "auto-migration"}),
                ),
            )

            cursor.execute(
                """
                SELECT id FROM sessions
                WHERE project_id IS NULL OR project_id = ''
                ORDER BY created_at ASC, id ASC
                """
            )
            rows = cursor.fetchall()
            for idx, row in enumerate(rows, start=1):
                cursor.execute(
                    "UPDATE sessions SET project_id = ?, sequence_no = COALESCE(sequence_no, ?), owner_user_id = COALESCE(owner_user_id, 'web-user') WHERE id = ?",
                    (default_project_id, idx, row["id"]),
                )

        conn.commit()
        conn.close()

    # Project methods
    def create_project(
        self,
        project_id: str,
        name: str,
        research_type: str,
        topic: str,
        language: str,
        domain: Optional[str],
        tools_allowed: Optional[Dict[str, bool]],
        owner_user_id: str = "web-user",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        conn = self.get_connection()
        cursor = conn.cursor()
        now = self._now()

        cursor.execute(
            """
            INSERT INTO projects (
                id, name, research_type, topic, language, domain,
                tools_allowed_json, owner_user_id, created_at, updated_at, metadata
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                name,
                research_type,
                topic,
                language,
                domain,
                json.dumps(tools_allowed or {}),
                owner_user_id,
                now,
                now,
                json.dumps(metadata or {}),
            ),
        )

        conn.commit()
        conn.close()
        result = self.get_project(project_id)
        assert result is not None
        return result

    def list_projects(
        self,
        owner_user_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()

        conditions = []
        values: List[Any] = []

        if owner_user_id:
            conditions.append("p.owner_user_id = ?")
            values.append(owner_user_id)

        if not include_archived:
            conditions.append("p.archived_at IS NULL")

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = f"""
            SELECT
                p.*,
                COUNT(DISTINCT s.id) as session_count,
                MAX(s.updated_at) as latest_session_updated_at,
                (
                    SELECT s2.id
                    FROM sessions s2
                    WHERE s2.project_id = p.id AND s2.status != 'deleted'
                    ORDER BY s2.updated_at DESC
                    LIMIT 1
                ) as latest_session_id
            FROM projects p
            LEFT JOIN sessions s ON p.id = s.project_id
            {where_sql}
            GROUP BY p.id
            ORDER BY p.updated_at DESC
            LIMIT ? OFFSET ?
        """
        values.extend([limit, offset])
        cursor.execute(query, values)

        rows = cursor.fetchall()
        conn.close()

        projects: List[Dict[str, Any]] = []
        for row in rows:
            project = dict(row)
            project["tools_allowed"] = self._safe_json_loads(project.get("tools_allowed_json"), {})
            project["metadata"] = self._safe_json_loads(project.get("metadata"), {})
            projects.append(project)
        return projects

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None

        project = dict(row)
        project["tools_allowed"] = self._safe_json_loads(project.get("tools_allowed_json"), {})
        project["metadata"] = self._safe_json_loads(project.get("metadata"), {})
        return project

    def update_project(self, project_id: str, **kwargs) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()

        allowed_fields = [
            "name",
            "research_type",
            "topic",
            "language",
            "domain",
            "tools_allowed_json",
            "metadata",
            "archived_at",
        ]

        updates: List[str] = []
        values: List[Any] = []

        for key, value in kwargs.items():
            if key in allowed_fields:
                if key in {"tools_allowed_json", "metadata"} and isinstance(value, (dict, list)):
                    value = json.dumps(value)
                updates.append(f"{key} = ?")
                values.append(value)

        if updates:
            updates.append("updated_at = ?")
            values.append(self._now())
            values.append(project_id)
            query = f"UPDATE projects SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

        conn.close()
        return self.get_project(project_id)

    # System prompt methods
    def upsert_system_prompt(
        self,
        prompt_id: str,
        project_id: str,
        generated_prompt: str,
        edited_prompt: Optional[str] = None,
        active_mode: str = "generated",
        updated_by_user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        conn = self.get_connection()
        cursor = conn.cursor()
        now = self._now()

        cursor.execute(
            """
            INSERT INTO system_prompts (
                id, project_id, generated_prompt, edited_prompt, active_mode, updated_by_user_id, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                generated_prompt = excluded.generated_prompt,
                edited_prompt = CASE
                    WHEN system_prompts.edited_prompt IS NULL THEN excluded.edited_prompt
                    ELSE system_prompts.edited_prompt
                END,
                active_mode = CASE
                    WHEN excluded.active_mode IN ('generated', 'edited') THEN excluded.active_mode
                    ELSE system_prompts.active_mode
                END,
                updated_by_user_id = excluded.updated_by_user_id,
                updated_at = excluded.updated_at
            """,
            (prompt_id, project_id, generated_prompt, edited_prompt, active_mode, updated_by_user_id, now),
        )

        conn.commit()
        conn.close()
        result = self.get_system_prompt(project_id)
        assert result is not None
        return result

    def get_system_prompt(self, project_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM system_prompts WHERE project_id = ?", (project_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return dict(row)
        return None

    def save_edited_system_prompt(self, project_id: str, edited_prompt: str, updated_by_user_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        now = self._now()

        cursor.execute(
            """
            UPDATE system_prompts
            SET edited_prompt = ?,
                active_mode = 'edited',
                updated_by_user_id = ?,
                updated_at = ?
            WHERE project_id = ?
            """,
            (edited_prompt, updated_by_user_id, now, project_id),
        )

        conn.commit()
        conn.close()
        return self.get_system_prompt(project_id)

    def reset_system_prompt_to_generated(self, project_id: str, updated_by_user_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        now = self._now()

        cursor.execute(
            """
            UPDATE system_prompts
            SET edited_prompt = NULL,
                active_mode = 'generated',
                updated_by_user_id = ?,
                updated_at = ?
            WHERE project_id = ?
            """,
            (updated_by_user_id, now, project_id),
        )

        conn.commit()
        conn.close()
        return self.get_system_prompt(project_id)

    # Session methods
    def get_next_sequence_no(self, project_id: str) -> int:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(MAX(sequence_no), 0) + 1 FROM sessions WHERE project_id = ?", (project_id,))
        value = cursor.fetchone()[0]
        conn.close()
        return int(value or 1)

    def create_session(
        self,
        session_id: str,
        topic: Optional[str] = None,
        language: str = "mn",
        metadata: Optional[Dict[str, Any]] = None,
        project_id: Optional[str] = None,
        sequence_no: Optional[int] = None,
        title: Optional[str] = None,
        context_limit_kind: str = "message_count",
        context_limit_value: int = 80,
        owner_user_id: str = "web-user",
        carryover_prompt: Optional[str] = None,
        handoff_from_session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        conn = self.get_connection()
        cursor = conn.cursor()
        now = self._now()

        if project_id and sequence_no is None:
            sequence_no = self.get_next_sequence_no(project_id)

        cursor.execute(
            """
            INSERT INTO sessions (
                id, project_id, sequence_no, title, created_at, updated_at,
                topic, language, status, context_limit_kind, context_limit_value,
                context_used, carryover_prompt, handoff_from_session_id, owner_user_id, metadata
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, 0, ?, ?, ?, ?)
            """,
            (
                session_id,
                project_id,
                sequence_no or 1,
                title,
                now,
                now,
                topic,
                language,
                context_limit_kind,
                context_limit_value,
                carryover_prompt,
                handoff_from_session_id,
                owner_user_id,
                json.dumps(metadata or {}),
            ),
        )

        conn.commit()
        conn.close()

        result = self.get_session(session_id)
        assert result is not None, f"Session {session_id} should exist after creation"
        return result

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT s.*, p.name as project_name
            FROM sessions s
            LEFT JOIN projects p ON s.project_id = p.id
            WHERE s.id = ?
            """,
            (session_id,),
        )
        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        session = dict(row)
        session["metadata"] = self._safe_json_loads(session.get("metadata"), {})
        return session

    def update_session(self, session_id: str, **kwargs):
        """Update session fields."""
        conn = self.get_connection()
        cursor = conn.cursor()

        allowed_fields = [
            "topic",
            "language",
            "status",
            "metadata",
            "title",
            "context_limit_kind",
            "context_limit_value",
            "context_used",
            "carryover_prompt",
            "closed_at",
            "project_id",
            "handoff_from_session_id",
        ]
        updates = []
        values = []

        for key, value in kwargs.items():
            if key in allowed_fields:
                if key == "metadata" and isinstance(value, (dict, list)):
                    value = json.dumps(value)
                updates.append(f"{key} = ?")
                values.append(value)

        if updates:
            values.append(self._now())
            values.append(session_id)
            query = f"UPDATE sessions SET {', '.join(updates)}, updated_at = ? WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

        conn.close()

    def list_sessions(
        self,
        limit: int = 50,
        offset: int = 0,
        project_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List sessions with pagination and optional project filter."""
        conn = self.get_connection()
        cursor = conn.cursor()

        where = "WHERE s.status != 'deleted'"
        values: List[Any] = []
        if project_id:
            where += " AND s.project_id = ?"
            values.append(project_id)

        cursor.execute(
            f"""
            SELECT s.*,
                   COUNT(DISTINCT a.id) as artifact_count,
                   COUNT(DISTINCT f.id) as file_count,
                   COUNT(DISTINCT m.id) as message_count,
                   p.name as project_name
            FROM sessions s
            LEFT JOIN artifacts a ON s.id = a.session_id
            LEFT JOIN uploaded_files f ON s.id = f.session_id
            LEFT JOIN messages m ON s.id = m.session_id
            LEFT JOIN projects p ON s.project_id = p.id
            {where}
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (*values, limit, offset),
        )

        rows = cursor.fetchall()
        conn.close()

        sessions = []
        for row in rows:
            session = dict(row)
            session["metadata"] = self._safe_json_loads(session.get("metadata"), {})
            sessions.append(session)
        return sessions

    def list_project_sessions(self, project_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT s.*,
                   COUNT(m.id) as message_count
            FROM sessions s
            LEFT JOIN messages m ON s.id = m.session_id
            WHERE s.project_id = ? AND s.status != 'deleted'
            GROUP BY s.id
            ORDER BY s.sequence_no DESC, s.updated_at DESC
            LIMIT ?
            """,
            (project_id, limit),
        )

        rows = cursor.fetchall()
        conn.close()

        sessions = []
        for row in rows:
            session = dict(row)
            session["metadata"] = self._safe_json_loads(session.get("metadata"), {})
            sessions.append(session)
        return sessions

    def get_session_message_count(self, session_id: str) -> int:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM messages WHERE session_id = ?", (session_id,))
        count = cursor.fetchone()[0]
        conn.close()
        return int(count or 0)

    # Note methods
    def get_note_doc(self, session_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM note_docs WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return dict(row)
        return None

    def get_or_create_note_doc(self, project_id: str, session_id: str, title: Optional[str] = None) -> Dict[str, Any]:
        existing = self.get_note_doc(session_id)
        if existing:
            return existing

        conn = self.get_connection()
        cursor = conn.cursor()
        note_id = f"note_{session_id}"
        now = self._now()

        cursor.execute(
            """
            INSERT INTO note_docs (id, project_id, session_id, title, content_md, version, created_at, updated_at)
            VALUES (?, ?, ?, ?, '', 1, ?, ?)
            """,
            (note_id, project_id, session_id, title, now, now),
        )
        conn.commit()
        conn.close()

        result = self.get_note_doc(session_id)
        assert result is not None
        return result

    def upsert_note_doc(self, project_id: str, session_id: str, content_md: str, title: Optional[str] = None) -> Dict[str, Any]:
        existing = self.get_note_doc(session_id)
        conn = self.get_connection()
        cursor = conn.cursor()
        now = self._now()

        if existing:
            next_version = int(existing.get("version") or 1) + 1
            cursor.execute(
                """
                UPDATE note_docs
                SET content_md = ?,
                    title = COALESCE(?, title),
                    version = ?,
                    updated_at = ?
                WHERE session_id = ?
                """,
                (content_md, title, next_version, now, session_id),
            )
        else:
            note_id = f"note_{session_id}"
            cursor.execute(
                """
                INSERT INTO note_docs (id, project_id, session_id, title, content_md, version, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (note_id, project_id, session_id, title, content_md, now, now),
            )

        conn.commit()
        conn.close()

        result = self.get_note_doc(session_id)
        assert result is not None
        return result

    # Reference methods
    def add_reference(
        self,
        session_id: str,
        title: str,
        source_url: Optional[str] = None,
        source_type: Optional[str] = None,
        snippet: Optional[str] = None,
        message_id: Optional[int] = None,
        pinned: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO session_references (
                session_id, message_id, title, source_url, source_type, snippet, pinned, metadata
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                message_id,
                title,
                source_url,
                source_type,
                snippet,
                1 if pinned else 0,
                json.dumps(metadata or {}),
            ),
        )

        ref_id = cursor.lastrowid
        conn.commit()
        conn.close()

        assert ref_id is not None
        result = self.get_reference(int(ref_id))
        assert result is not None
        return result

    def get_reference(self, reference_id: int) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM session_references WHERE id = ?", (reference_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None
        ref = dict(row)
        ref["metadata"] = self._safe_json_loads(ref.get("metadata"), {})
        ref["pinned"] = bool(ref.get("pinned"))
        return ref

    def list_references(self, session_id: str, limit: int = 200) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM session_references
            WHERE session_id = ?
            ORDER BY pinned DESC, created_at DESC
            LIMIT ?
            """,
            (session_id, limit),
        )

        rows = cursor.fetchall()
        conn.close()

        refs = []
        for row in rows:
            ref = dict(row)
            ref["metadata"] = self._safe_json_loads(ref.get("metadata"), {})
            ref["pinned"] = bool(ref.get("pinned"))
            refs.append(ref)
        return refs

    def set_reference_pin(self, reference_id: int, pinned: bool) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE session_references SET pinned = ? WHERE id = ?", (1 if pinned else 0, reference_id))
        conn.commit()
        conn.close()
        return self.get_reference(reference_id)

    # Handoff methods
    def create_session_handoff(
        self,
        from_session_id: str,
        to_session_id: str,
        summary_work_done: str,
        summary_state: str,
        open_questions: str,
        important_refs: Optional[List[Dict[str, Any]]],
        carryover_prompt: str,
        trigger_reason: str = "limit_reached",
    ) -> Dict[str, Any]:
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO session_handoffs (
                from_session_id, to_session_id, summary_work_done, summary_state,
                open_questions, important_refs_json, carryover_prompt, trigger_reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                from_session_id,
                to_session_id,
                summary_work_done,
                summary_state,
                open_questions,
                json.dumps(important_refs or []),
                carryover_prompt,
                trigger_reason,
            ),
        )

        handoff_id = cursor.lastrowid
        conn.commit()
        conn.close()

        assert handoff_id is not None
        return self.get_handoff(int(handoff_id)) or {}

    def get_handoff(self, handoff_id: int) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM session_handoffs WHERE id = ?", (handoff_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None
        handoff = dict(row)
        handoff["important_refs"] = self._safe_json_loads(handoff.get("important_refs_json"), [])
        return handoff

    def get_latest_handoff_for_session(self, from_session_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM session_handoffs
            WHERE from_session_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (from_session_id,),
        )
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None
        handoff = dict(row)
        handoff["important_refs"] = self._safe_json_loads(handoff.get("important_refs_json"), [])
        return handoff

    # Artifact methods
    def create_artifact(
        self,
        session_id: str,
        title: str,
        content: str,
        research_brief: Optional[str] = None,
        reference_list: Optional[str] = None,
        file_url: Optional[str] = None,
        metadata: Optional[Dict] = None,
        artifact_type: str = "report",
        content_format: str = "markdown",
    ) -> Dict[str, Any]:
        """Create a new artifact (research report)."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO artifacts (session_id, artifact_type, title, content, format,
                                  research_brief, reference_list, file_url, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                artifact_type,
                title,
                content,
                content_format,
                research_brief,
                reference_list,
                file_url,
                json.dumps(metadata or {}),
            ),
        )

        artifact_id = cursor.lastrowid
        conn.commit()
        conn.close()

        assert artifact_id is not None, "Artifact ID should exist after insertion"
        result = self.get_artifact(artifact_id)
        assert result is not None, f"Artifact {artifact_id} should exist after creation"
        return result

    def get_artifact(self, artifact_id: int) -> Optional[Dict]:
        """Get artifact by ID."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM artifacts WHERE id = ?", (artifact_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return dict(row)
        return None

    def list_artifacts(self, session_id: str) -> List[Dict]:
        """List all artifacts for a session."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM artifacts
            WHERE session_id = ?
            ORDER BY created_at DESC
            """,
            (session_id,),
        )

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # Uploaded file methods
    def create_uploaded_file(
        self,
        session_id: str,
        filename: str,
        file_type: str,
        storage_path: str,
        file_size: int = 0,
        metadata: Optional[Dict] = None,
    ) -> Dict:
        """Record an uploaded file."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO uploaded_files (session_id, filename, file_type,
                                       storage_path, file_size, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, filename, file_type, storage_path, file_size, json.dumps(metadata or {})),
        )

        file_id = cursor.lastrowid
        conn.commit()
        conn.close()

        assert file_id is not None, "File ID should exist after insertion"
        result = self.get_uploaded_file(file_id)
        assert result is not None, f"Uploaded file {file_id} should exist after creation"
        return result

    def get_uploaded_file(self, file_id: int) -> Optional[Dict]:
        """Get uploaded file by ID."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM uploaded_files WHERE id = ?", (file_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return dict(row)
        return None

    def update_uploaded_file(self, file_id: int, **kwargs):
        """Update uploaded file record."""
        conn = self.get_connection()
        cursor = conn.cursor()

        allowed_fields = ["processed", "extracted_content", "metadata"]
        updates = []
        values = []

        for key, value in kwargs.items():
            if key in allowed_fields:
                if key == "metadata":
                    value = json.dumps(value)
                updates.append(f"{key} = ?")
                values.append(value)

        if updates:
            values.append(file_id)
            query = f"UPDATE uploaded_files SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

        conn.close()

    def list_uploaded_files(self, session_id: str) -> List[Dict]:
        """List all uploaded files for a session."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM uploaded_files
            WHERE session_id = ?
            ORDER BY uploaded_at DESC
            """,
            (session_id,),
        )

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # Message methods
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict] = None,
        content_units: Optional[int] = None,
    ) -> int:
        """Add a message to conversation history and return message id."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO messages (session_id, role, content, content_units, metadata)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, role, content, content_units, json.dumps(metadata or {})),
        )
        message_id = cursor.lastrowid

        # Keep session context meter in sync for message-count based sessions.
        cursor.execute(
            """
            UPDATE sessions
            SET context_used = COALESCE(context_used, 0) + 1,
                updated_at = ?
            WHERE id = ?
            """,
            (self._now(), session_id),
        )

        conn.commit()
        conn.close()

        return int(message_id or 0)

    def get_messages(self, session_id: str, limit: int = 100) -> List[Dict]:
        """Get conversation history for a session."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM messages
            WHERE session_id = ?
            ORDER BY id ASC
            LIMIT ?
            """,
            (session_id, limit),
        )

        rows = cursor.fetchall()
        conn.close()

        messages = []
        for row in rows:
            message = dict(row)
            message["metadata"] = self._safe_json_loads(message.get("metadata"), {})
            messages.append(message)
        return messages
