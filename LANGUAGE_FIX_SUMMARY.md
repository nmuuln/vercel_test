# Language Preference Fix

## Problem
When users selected a language (Mongolian or English) in the frontend, the agent would still ask "What language would you like to use?" during the conversation.

## Root Cause
1. The agent instructions in `src/adk_app/agent.py` explicitly told it to "clarify their research focus, constraints, and **preferred language** before triggering tools"
2. The session language from the database was not being passed to the agent

## Solution

### 1. Updated Agent Instructions (`src/adk_app/agent.py`)

**Before:**
```
1. Greet the user (with the identity line above) and clarify their research focus, constraints, and preferred language before triggering tools.
```

**After:**
```
Identity & language:
- The user has already selected their preferred output language from the UI. Use the language code provided in the session context.
- IMPORTANT: Do NOT ask about language preference - it's already set. Just use it for all tool calls.
- If the user explicitly requests a different language mid-conversation, acknowledge the switch and update accordingly.

Workflow guidance:
1. Greet the user (with the identity line above) and clarify their research focus and constraints before triggering tools.
```

### 2. Updated API Endpoint (`src/api/app.py`)

Added language context injection on first message:

```python
@app.post("/api/sessions/{session_id}/agent-chat")
async def agent_chat(session_id: str, message: dict):
    session = db.get_session(session_id)
    session_language = session.get("language", "mn")

    # On first message, prepend language context
    is_first_message = adk_session is None
    if is_first_message:
        language_name = "Mongolian" if session_language == "mn" else "English"
        language_context = f"[Session language: {language_name} ({session_language})] "
        user_message = language_context + user_message
```

## How It Works Now

1. User selects language in frontend (Mongolian or English)
2. Frontend sends language when creating session: `POST /api/sessions` with `{"language": "mn"}`
3. Database stores language preference in sessions table
4. When user starts chat, API prepends language context to first message: `"[Session language: Mongolian (mn)] Hello"`
5. Agent sees the language context and uses it for all tool calls
6. Agent no longer asks about language preference

## Testing

Create a new session in the frontend:
1. Select "English" as the output language
2. Start a conversation
3. The agent should NOT ask about language preference
4. All outputs should be in English

## Language Codes

- `mn` = Mongolian (Cyrillic)
- `en` = English

## Files Modified

1. `src/adk_app/agent.py` - Updated agent instructions
2. `src/api/app.py` - Added language context injection
3. `src/prompts/domain_guard.txt` - Removed the "(Research agent note...)" footer
