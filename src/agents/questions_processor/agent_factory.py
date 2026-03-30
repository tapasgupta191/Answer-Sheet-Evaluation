from deepagents import create_deep_agent
from pathlib import Path
from typing import List, Callable, Any, Dict, Optional
import json
import re
from langchain_openai import ChatOpenAI

from src import Settings
from src.utils.session import get_or_create_session, save_execution, get_last_sessions

from src.tools.extract_question_metadata import extract_question_metadata
from src.tools.validate_and_ingest_questions import validate_and_ingest_questions
from src.tools.get_question_paper_record import get_question_paper_record

OPENAI_MODEL = "gpt-4o-mini"
SYSTEM_PROMPT_FILE = Path(__file__).parent / "system_prompt.txt"
SESSION_COLLECTION = "agentQuestionProcessor"
LAST_SESSIONS_LIMIT = 1  # Only pass the latest (1) session as context, not 3


# =============================================================================
# Agent Configuration
# =============================================================================


def get_tools() -> List[Callable]:
    return [extract_question_metadata, validate_and_ingest_questions, get_question_paper_record]


def load_system_prompt() -> str:
    if not SYSTEM_PROMPT_FILE.exists():
        raise FileNotFoundError(f"System prompt file not found: {SYSTEM_PROMPT_FILE}")
    prompt = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("System prompt cannot be empty")
    return prompt


def _parse_agent_json(content_str: str) -> Dict[str, Any]:
    """Extract strict JSON from agent output; may be wrapped in markdown or have extra text."""
    if not (content_str or "").strip():
        return {"response": "", "record_id": "", "suggestions": []}
    text = content_str.strip()
    # Try raw parse first
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {"response": parsed, "record_id": "", "suggestions": []}
    except (json.JSONDecodeError, TypeError):
        pass
    # Try to extract JSON from markdown code block
    if "```" in text:
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            try:
                parsed = json.loads(match.group(1))
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                pass
    # Try first {...} in text
    start = text.find("{")
    if start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = json.loads(text[start : i + 1])
                        if isinstance(parsed, dict):
                            return parsed
                    except (json.JSONDecodeError, TypeError):
                        pass
                    break
    return {"response": text, "record_id": "", "suggestions": []}


def _tool_call_name(tool_call: Any) -> str:
    if isinstance(tool_call, dict):
        return str(tool_call.get("name") or "")
    return str(getattr(tool_call, "name", "") or "")


def _tool_call_args(tool_call: Any) -> Dict[str, Any]:
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        return args if isinstance(args, dict) else {}
    args = getattr(tool_call, "args", None)
    return args if isinstance(args, dict) else {}


def _tool_result_payload(raw: Any) -> Any:
    if raw is None:
        return None
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None
    if isinstance(raw, dict):
        return raw
    return None


def _format_last_sessions(sessions: List[Dict]) -> str:
    """Format last N sessions for agent context (includes user_id when present)."""
    if not sessions:
        return ""
    lines = ["Recent sessions (for context only):"]
    for i, doc in enumerate(sessions, 1):
        sid = doc.get("_id", "")
        uid = doc.get("user_id") or ""
        execs = doc.get("executions") or []
        last_msg = ""
        if execs:
            msgs = execs[0].get("messages") or []
            if msgs:
                last_msg = msgs[-1].get("content", "")[:200]
        uid_part = f" user_id={uid} |" if uid else " "
        lines.append(f"  {i}. session_id={sid} |{uid_part} last: {last_msg}...")
    return "\n".join(lines)


# =============================================================================
# Main Agent Function
# =============================================================================
async def create_agent(
    user_prompt: str,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Creates and invokes a deep agent with session state management.
    user_id is stored on the session and included in context for the agent.
    """
    # Get or create session from MongoDB (store user_id on session)
    session = await get_or_create_session(
        collection_name=SESSION_COLLECTION,
        session_id=session_id or "",
        user_id=user_id,
    )

    # Fetch the latest session (1 only) for agent context; exclude current to avoid duplicate
    last_sessions = await get_last_sessions(
        collection_name=SESSION_COLLECTION,
        limit=LAST_SESSIONS_LIMIT,
        exclude_session_id=session.session_id or None,
    )
    session_context = _format_last_sessions(last_sessions)

    # Load configuration
    system_prompt = load_system_prompt()
    tools = get_tools()

    # Initialize OpenAI model
    settings = Settings()
    llm = ChatOpenAI(
        model=OPENAI_MODEL,
        api_key=settings.OPENAI_API_KEY,
        temperature=0.1,
    )

    #  checking for the docstring

    # for t in tools:
    #     print("TOOL:", t.__name__, "has_docstring:", bool((t.__doc__ or "").strip()))
    # Create deep agent
    agent = create_deep_agent(system_prompt=system_prompt, tools=tools, model=llm)

    # Add user message (with optional user_id and recent sessions context)
    user_content = user_prompt
    prefix_parts = []
    if session.user_id:
        prefix_parts.append(f"user_id: {session.user_id}")
    if session_context:
        prefix_parts.append(session_context)
    if prefix_parts:
        user_content = "\n\n".join(prefix_parts) + "\n\n---\n\nCurrent request:\n" + user_prompt
    session.messages.append({"role": "user", "content": user_content})

    # Invoke agent
    agent_result = agent.invoke({"messages": session.messages})
    result_messages = agent_result.get("messages", [])
    last_message = result_messages[-1] if result_messages else None

    # Extract content
    content_str = ""
    if last_message:
        content_str = getattr(last_message, "content", str(last_message))

    # Add assistant response to session
    if content_str:
        session.messages.append({"role": "assistant", "content": content_str})

    # Persist execution
    await save_execution(state=session, collection_name=SESSION_COLLECTION)

    # Extract tool calls and last questionPaperRecordId from validate_and_ingest_questions
    tools_called: List[Dict[str, Any]] = []
    question_paper_record_id: Optional[str] = None
    for msg in result_messages:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tool_call in msg.tool_calls:
                tools_called.append(
                    {
                        "name": _tool_call_name(tool_call) or "unknown",
                        "args": _tool_call_args(tool_call),
                    }
                )
        name = getattr(msg, "name", None)
        if name == "validate_and_ingest_questions":
            raw = getattr(msg, "content", None)
            tool_result = _tool_result_payload(raw)
            if (
                isinstance(tool_result, dict)
                and tool_result.get("success")
                and tool_result.get("questionPaperRecordId")
            ):
                question_paper_record_id = str(tool_result["questionPaperRecordId"])

    # Parse JSON content (agent's final output); allow JSON wrapped in markdown or extra text
    content_dict: Dict[str, Any] = _parse_agent_json(content_str)

    # Strict response shape: response (markup), record_id (string), suggestions (array)
    response_text = content_dict.get("response", content_str)
    if isinstance(response_text, dict):
        response_text = json.dumps(response_text)
    suggestions = content_dict.get("suggestions")
    if not isinstance(suggestions, list):
        suggestions = []
    record_id = question_paper_record_id if question_paper_record_id else ""
    result_payload: Dict[str, Any] = {
        "response": response_text,
        "record_id": record_id,
        "suggestions": suggestions,
    }

    # Build structured response
    metadata: Dict[str, Any] = {
        "session_id": session.session_id,
        "execution_id": session.execution_id,
        "tools_called": tools_called,
        "message_count": len(result_messages),
        "conversation_turns": len(session.messages) // 2,
    }
    if session.user_id:
        metadata["user_id"] = session.user_id

    return {"result": result_payload, "metadata": metadata}
