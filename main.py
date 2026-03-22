from contextlib import asynccontextmanager
from enum import Enum

from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.agents.questions_processor.agent_factory import create_agent as create_questions_processor_agent
from src.agents.evaluator.agent_factory import create_agent as create_evaluator_agent
from src import Settings, logger
from src.db.mongo_client import Database
from src.utils.cache import clear_all_cache


# Agent type enum (use in POST /invoke)
class AgentType(str, Enum):
    """Which agent to invoke."""

    QUESTIONS_PROCESSOR = "questions_processor"
    EVALUATOR = "evaluator"


# Request/Response Models
class AgentRequest(BaseModel):
    agent_type: AgentType = Field(..., description="Which agent to invoke: questions_processor or evaluator")
    user_prompt: str
    user_id: str = Field(..., min_length=1, description="Required; stored on session and used by the agent")
    session_id: str = Field(..., min_length=1, description="Required; conversation continuity")


class AgentResponse(BaseModel):
    result: dict
    metadata: dict


class ClearCacheResponse(BaseModel):
    """Response for cache clear operation."""

    success: bool
    message: str


# Lifecycle
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifecycle manager for FastAPI application.

    Initializes MongoDB connection if MONGO_CONNECTION_STRING is provided.
    """
    settings = Settings()

    # Initialize MongoDB if connection string is provided
    if settings.MONGO_CONNECTION_STRING:
        try:
            Database.init_client(settings.MONGO_CONNECTION_STRING)
            ping_response = Database.client().admin.command("ping")
            if int(ping_response["ok"]) != 1:
                raise Exception("Problem connecting to database cluster.")
            logger.info("Connected to MongoDB cluster.")
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            logger.warning("Continuing without MongoDB connection.")
    else:
        logger.info("No MONGO_CONNECTION_STRING provided, skipping MongoDB initialization.")

    yield

    # Shutdown
    if settings.MONGO_CONNECTION_STRING:
        await Database.close_client()
        logger.info("MongoDB connection closed.")


# App
app = FastAPI(title="Agent API", lifespan=lifespan)


# Endpoints


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/invoke", response_model=AgentResponse)
async def invoke_agent(req: AgentRequest):
    """
    Invoke an agent by type. agent_type selects which agent runs; inputs are the same for all.
    """
    if not (req.user_prompt or "").strip():
        return AgentResponse(
            result={"error": "user_prompt is required"},
            metadata={"agent_type": req.agent_type.value},
        )
    if req.agent_type == AgentType.EVALUATOR:
        response = await create_evaluator_agent(
            req.user_prompt.strip(),
            session_id=req.session_id,
            user_id=req.user_id,
        )
    else:
        response = await create_questions_processor_agent(
            req.user_prompt.strip(),
            session_id=req.session_id,
            user_id=req.user_id,
        )
    if response.get("metadata"):
        response["metadata"]["agent_type"] = req.agent_type.value
    return response


@app.delete("/cache", response_model=ClearCacheResponse)
async def clear_cache():
    """
    Clear all Redis cache.

    Examples:
    - DELETE /cache -> clears all cache
    """
    try:
        await clear_all_cache()
        return ClearCacheResponse(success=True, message="All cache cleared successfully")
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        return ClearCacheResponse(success=False, message=f"Failed to clear cache: {str(e)}")
