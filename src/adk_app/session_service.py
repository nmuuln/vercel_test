"""
Session management with database persistence.
Replacement for Google ADK's InMemorySessionService.
"""

import json
import sqlite3
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SessionService:
    """
    Manages agent conversation sessions with SQLite persistence.
    Replacement for Google ADK's InMemorySessionService.

    Features:
    - SQLite database storage
    - Session CRUD operations
    - Message persistence
    - State management
    - Multi-user support
    """

    def __init__(self, db_path: str = "data/agent_sessions.db"):
        """
        Initialize session service with database.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        logger.info(f"SessionService initialized with database: {self.db_path}")

    def _init_db(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        try:
            # Sessions table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    state TEXT,
                    language TEXT DEFAULT 'mn'
                )
            """)

            # Messages table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_calls TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                )
            """)

            # Create indexes for performance
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sessions_user_id
                ON sessions(user_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session_id
                ON messages(session_id)
            """)

            conn.commit()
            logger.info("Database schema initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}", exc_info=True)
            raise
        finally:
            conn.close()

    def create_session(
        self,
        user_id: str,
        session_id: str,
        language: str = "mn"
    ) -> None:
        """
        Create a new session.

        Args:
            user_id: User identifier
            session_id: Session identifier
            language: Session language (default: mn)
        """
        conn = sqlite3.connect(self.db_path)
        try:
            now = datetime.now().isoformat()
            conn.execute(
                """INSERT OR IGNORE INTO sessions
                   (session_id, user_id, created_at, updated_at, state, language)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (session_id, user_id, now, now, json.dumps({}), language)
            )
            conn.commit()
            logger.info(f"Session created: {session_id} (user: {user_id}, language: {language})")
        except Exception as e:
            logger.error(f"Failed to create session: {e}", exc_info=True)
            raise
        finally:
            conn.close()

    def has_session(self, user_id: str, session_id: str) -> bool:
        """
        Check if session exists.

        Args:
            user_id: User identifier
            session_id: Session identifier

        Returns:
            True if session exists, False otherwise
        """
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT 1 FROM sessions WHERE session_id = ? AND user_id = ?",
                (session_id, user_id)
            )
            exists = cursor.fetchone() is not None
            return exists
        finally:
            conn.close()

    def get_messages(self, user_id: str, session_id: str) -> List[Dict[str, Any]]:
        """
        Get conversation history for a session.

        Args:
            user_id: User identifier
            session_id: Session identifier

        Returns:
            List of message dicts with role, content, and optional tool_calls
        """
        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """SELECT role, content, tool_calls
                   FROM messages
                   WHERE session_id = ?
                   ORDER BY id ASC""",
                (session_id,)
            )

            messages = []
            for row in cursor.fetchall():
                msg = {
                    "role": row["role"],
                    "content": row["content"] or "",
                }
                if row["tool_calls"]:
                    msg["tool_calls"] = json.loads(row["tool_calls"])
                messages.append(msg)

            return messages
        except Exception as e:
            logger.error(f"Failed to get messages: {e}", exc_info=True)
            return []
        finally:
            conn.close()

    def add_message(
        self,
        user_id: str,
        session_id: str,
        message: Dict[str, Any]
    ) -> None:
        """
        Add message to conversation history.

        Args:
            user_id: User identifier
            session_id: Session identifier
            message: Message dict with role, content, and optional tool_calls
        """
        conn = sqlite3.connect(self.db_path)
        try:
            now = datetime.now().isoformat()

            # Extract tool_calls if present
            tool_calls_json = None
            if "tool_calls" in message:
                tool_calls_json = json.dumps(message["tool_calls"])

            # Insert message
            conn.execute(
                """INSERT INTO messages
                   (session_id, role, content, tool_calls, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    session_id,
                    message["role"],
                    message.get("content", ""),
                    tool_calls_json,
                    now
                )
            )

            # Update session timestamp
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                (now, session_id)
            )

            conn.commit()
            logger.debug(f"Message added to session {session_id}: {message['role']}")
        except Exception as e:
            logger.error(f"Failed to add message: {e}", exc_info=True)
            raise
        finally:
            conn.close()

    def get_state(self, user_id: str, session_id: str) -> Dict[str, Any]:
        """
        Get session state (for storing research_brief, uploaded files, etc.).

        Args:
            user_id: User identifier
            session_id: Session identifier

        Returns:
            Session state dict
        """
        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT state FROM sessions WHERE session_id = ? AND user_id = ?",
                (session_id, user_id)
            )
            row = cursor.fetchone()

            if row and row["state"]:
                return json.loads(row["state"])
            return {}
        except Exception as e:
            logger.error(f"Failed to get state: {e}", exc_info=True)
            return {}
        finally:
            conn.close()

    def update_state(
        self,
        user_id: str,
        session_id: str,
        state_updates: Dict[str, Any]
    ) -> None:
        """
        Update session state.

        Args:
            user_id: User identifier
            session_id: Session identifier
            state_updates: Dict of state updates to merge
        """
        conn = sqlite3.connect(self.db_path)
        try:
            # Get current state
            current_state = self.get_state(user_id, session_id)

            # Merge updates
            current_state.update(state_updates)

            # Save updated state
            now = datetime.now().isoformat()
            conn.execute(
                """UPDATE sessions
                   SET state = ?, updated_at = ?
                   WHERE session_id = ? AND user_id = ?""",
                (json.dumps(current_state), now, session_id, user_id)
            )

            conn.commit()
            logger.debug(f"State updated for session {session_id}")
        except Exception as e:
            logger.error(f"Failed to update state: {e}", exc_info=True)
            raise
        finally:
            conn.close()

    def get_session_language(self, user_id: str, session_id: str) -> str:
        """
        Get session language.

        Args:
            user_id: User identifier
            session_id: Session identifier

        Returns:
            Language code (default: "mn")
        """
        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT language FROM sessions WHERE session_id = ? AND user_id = ?",
                (session_id, user_id)
            )
            row = cursor.fetchone()

            if row and row["language"]:
                return row["language"]
            return "mn"
        except Exception as e:
            logger.error(f"Failed to get language: {e}", exc_info=True)
            return "mn"
        finally:
            conn.close()

    def delete_session(self, user_id: str, session_id: str) -> None:
        """
        Delete a session and its messages.

        Args:
            user_id: User identifier
            session_id: Session identifier
        """
        conn = sqlite3.connect(self.db_path)
        try:
            # Messages will be deleted automatically due to CASCADE
            conn.execute(
                "DELETE FROM sessions WHERE session_id = ? AND user_id = ?",
                (session_id, user_id)
            )
            conn.commit()
            logger.info(f"Session deleted: {session_id}")
        except Exception as e:
            logger.error(f"Failed to delete session: {e}", exc_info=True)
            raise
        finally:
            conn.close()

    def list_sessions(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        List recent sessions for a user.

        Args:
            user_id: User identifier
            limit: Maximum number of sessions to return

        Returns:
            List of session dicts
        """
        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """SELECT session_id, created_at, updated_at, language
                   FROM sessions
                   WHERE user_id = ?
                   ORDER BY updated_at DESC
                   LIMIT ?""",
                (user_id, limit)
            )

            sessions = []
            for row in cursor.fetchall():
                sessions.append({
                    "session_id": row["session_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "language": row["language"],
                })

            return sessions
        except Exception as e:
            logger.error(f"Failed to list sessions: {e}", exc_info=True)
            return []
        finally:
            conn.close()
