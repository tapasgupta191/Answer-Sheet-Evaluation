from deepagents import create_deep_agent
from pathlib import Path
from typing import List, Callable, Any, Dict, Optional
import json
from langchain_openai import ChatOpenAI

from src import Settings
from src.utils.session import get_or_create_session, save_execution

from src.tools.gemini_ocr import process_questions_pdf

OPENAI_MODEL = "gpt-4o-mini"
SYSTEM_PROMPT_FILE = Path(__file__).parent / "system_prompt.txt"
SESSION_COLLECTION = "agentQuestionProcessor"


# =============================================================================
# Agent Configuration
# =============================================================================


def get_tools() -> List[Callable]:
    tools: List[Callable] = [process_questions_pdf]
    return tools


def load_system_prompt() -> str:
    if not SYSTEM_PROMPT_FILE.exists():
        raise FileNotFoundError(f"System prompt file not found: {SYSTEM_PROMPT_FILE}")
    prompt = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("System prompt cannot be empty")
    return prompt


# =============================================================================
# Main Agent Function
# =============================================================================
async def create_agent(
    user_prompt: str,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Creates and invokes a deep agent with session state management.
    """
    # Get or create session from MongoDB
    session = await get_or_create_session(
        collection_name=SESSION_COLLECTION, session_id=session_id or ""
    )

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

    # Create deep agent
    agent = create_deep_agent(system_prompt=system_prompt, tools=tools, model=llm)

    # Add user message
    session.messages.append({"role": "user", "content": user_prompt})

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

    # Extract tool calls
    tools_called: List[Dict[str, Any]] = []
    for msg in result_messages:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tool_call in msg.tool_calls:
                tools_called.append(
                    {"name": tool_call.get("name", "unknown"), "args": tool_call.get("args", {})}
                )

    # Parse JSON content
    content_dict: Dict[str, Any]
    try:
        parsed = json.loads(content_str)
        content_dict = parsed if isinstance(parsed, dict) else {"response": parsed}
    except (json.JSONDecodeError, TypeError):
        content_dict = {"response": content_str}

    # Build structured response
    return {
        "result": content_dict,
        "metadata": {
            "session_id": session.session_id,
            "execution_id": session.execution_id,
            "tools_called": tools_called,
            "message_count": len(result_messages),
            "conversation_turns": len(session.messages) // 2,
        },
    }
