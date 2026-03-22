from deepagents import create_deep_agent
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import json
import re

from langchain_openai import ChatOpenAI

from src import Settings
from src.utils.session import get_or_create_session, save_execution
from src.tools.answer_pdf_processor import answer_pdf_processor
from src.tools.get_questions_and_evaluation_steps import get_questions_and_evaluation_steps
from src.tools.do_evaluation import do_evaluation

OPENAI_MODEL = "gpt-4o-mini"
SYSTEM_PROMPT_FILE = Path(__file__).parent / "system_prompt.txt"
SESSION_COLLECTION = "agentEvaluator"


def get_tools() -> List[Callable]:
    return [
        answer_pdf_processor,
        get_questions_and_evaluation_steps,
        do_evaluation,
    ]


def load_system_prompt() -> str:
    if not SYSTEM_PROMPT_FILE.exists():
        raise FileNotFoundError(f"System prompt file not found: {SYSTEM_PROMPT_FILE}")
    prompt = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("System prompt cannot be empty")
    return prompt


def _parse_agent_json(content_str: str) -> Dict[str, Any]:
    if not (content_str or "").strip():
        return {"response": "", "record_id": "", "suggestions": []}
    text = content_str.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {"response": parsed, "record_id": "", "suggestions": []}
    except (json.JSONDecodeError, TypeError):
        pass
    if "```" in text:
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            try:
                parsed = json.loads(match.group(1))
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                pass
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


async def create_agent(
    user_prompt: str,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Single-shot evaluation agent. Session messages are not loaded from history (spec: no session context).
    """
    session = await get_or_create_session(
        collection_name=SESSION_COLLECTION,
        session_id=session_id or "",
        user_id=user_id,
    )
    session.messages = []

    system_prompt = load_system_prompt()
    tools = get_tools()
    settings = Settings()
    llm = ChatOpenAI(
        model=OPENAI_MODEL,
        api_key=settings.OPENAI_API_KEY,
        temperature=0.1,
    )
    agent = create_deep_agent(system_prompt=system_prompt, tools=tools, model=llm)

    user_content = user_prompt
    if session.user_id:
        user_content = f"user_id: {session.user_id}\n\n---\n\nCurrent request:\n" + user_prompt
    session.messages.append({"role": "user", "content": user_content})

    agent_result = agent.invoke({"messages": session.messages})
    result_messages = agent_result.get("messages", [])
    last_message = result_messages[-1] if result_messages else None

    content_str = ""
    if last_message:
        content_str = getattr(last_message, "content", str(last_message))

    if content_str:
        session.messages.append({"role": "assistant", "content": content_str})

    await save_execution(state=session, collection_name=SESSION_COLLECTION)

    tools_called: List[Dict[str, Any]] = []
    answer_paper_record_id: Optional[str] = None
    for msg in result_messages:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                tools_called.append(
                    {"name": _tool_call_name(tc), "args": _tool_call_args(tc)}
                )
        name = getattr(msg, "name", None)
        if name == "do_evaluation":
            raw = getattr(msg, "content", None)
            tool_result = _tool_result_payload(raw)
            if (
                isinstance(tool_result, dict)
                and tool_result.get("success")
                and tool_result.get("answerPaperRecordId")
            ):
                answer_paper_record_id = str(tool_result["answerPaperRecordId"])

    content_dict: Dict[str, Any] = _parse_agent_json(content_str)
    response_text = content_dict.get("response", content_str)
    if isinstance(response_text, dict):
        response_text = json.dumps(response_text)
    suggestions = content_dict.get("suggestions")
    if not isinstance(suggestions, list):
        suggestions = []
    record_id = answer_paper_record_id or ""
    if not record_id:
        rid = content_dict.get("record_id")
        if isinstance(rid, str) and rid.strip():
            record_id = rid.strip()

    result_payload: Dict[str, Any] = {
        "response": response_text,
        "record_id": record_id,
        "suggestions": suggestions,
    }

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
