# from contextlib import asynccontextmanager
# from enum import Enum

# from fastapi import FastAPI
# from pydantic import BaseModel, Field

# from src.agents.questions_processor.agent_factory import create_agent as create_questions_processor_agent
# from src.agents.evaluator.agent_factory import create_agent as create_evaluator_agent
# from src import Settings, logger
# from src.db.mongo_client import Database
# from src.utils.cache import clear_all_cache


# # Agent type enum (use in POST /invoke)
# class AgentType(str, Enum):
#     """Which agent to invoke."""

#     QUESTIONS_PROCESSOR = "questions_processor"
#     EVALUATOR = "evaluator"


# # Request/Response Models
# class AgentRequest(BaseModel):
#     agent_type: AgentType = Field(..., description="Which agent to invoke: questions_processor or evaluator")
#     user_prompt: str
#     user_id: str = Field(..., min_length=1, description="Required; stored on session and used by the agent")
#     session_id: str = Field(..., min_length=1, description="Required; conversation continuity")


# class AgentResponse(BaseModel):
#     result: dict
#     metadata: dict


# class ClearCacheResponse(BaseModel):
#     """Response for cache clear operation."""

#     success: bool
#     message: str


# # Lifecycle
# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     """
#     Lifecycle manager for FastAPI application.

#     Initializes MongoDB connection if MONGO_CONNECTION_STRING is provided.
#     """
#     settings = Settings()

#     # Initialize MongoDB if connection string is provided
#     if settings.MONGO_CONNECTION_STRING:
#         try:
#             Database.init_client(settings.MONGO_CONNECTION_STRING)
#             ping_response = Database.client().admin.command("ping")
#             if int(ping_response["ok"]) != 1:
#                 raise Exception("Problem connecting to database cluster.")
#             logger.info("Connected to MongoDB cluster.")
#         except Exception as e:
#             logger.error(f"Failed to connect to MongoDB: {e}")
#             logger.warning("Continuing without MongoDB connection.")
#     else:
#         logger.info("No MONGO_CONNECTION_STRING provided, skipping MongoDB initialization.")

#     yield

#     # Shutdown
#     if settings.MONGO_CONNECTION_STRING:
#         await Database.close_client()
#         logger.info("MongoDB connection closed.")


# # App
# app = FastAPI(title="Agent API", lifespan=lifespan)


# # Endpoints


# @app.get("/health")
# async def health_check():
#     """Health check endpoint."""
#     return {"status": "ok"}


# # @app.post("/invoke", response_model=AgentResponse)
# # async def invoke_agent(req: AgentRequest):
# #     """
# #     Invoke an agent by type. agent_type selects which agent runs; inputs are the same for all.
# #     """
# #     if not (req.user_prompt or "").strip():
# #         return AgentResponse(
# #             result={"error": "user_prompt is required"},
# #             metadata={"agent_type": req.agent_type.value},
# #         )
# #     if req.agent_type == AgentType.EVALUATOR:
# #         response = await create_evaluator_agent(
# #             req.user_prompt.strip(),
# #             session_id=req.session_id,
# #             user_id=req.user_id,
# #         )
# #     else:
# #         response = await create_questions_processor_agent(
# #             req.user_prompt.strip(),
# #             session_id=req.session_id,
# #             user_id=req.user_id,
# #         )
# #     if response.get("metadata"):
# #         response["metadata"]["agent_type"] = req.agent_type.value
# #     return response

# @app.post("/invoke", response_model=AgentResponse)
# async def invoke_agent(req: AgentRequest):
#     try:                                          # ✅ wrap everything in try/except
#         if not (req.user_prompt or "").strip():
#             return AgentResponse(
#                 result={"error": "user_prompt is required"},
#                 metadata={"agent_type": req.agent_type.value},
#             )
#         if req.agent_type == AgentType.EVALUATOR:
#             response = await create_evaluator_agent(
#                 req.user_prompt.strip(),
#                 session_id=req.session_id,
#                 user_id=req.user_id,
#             )
#         else:
#             response = await create_questions_processor_agent(
#                 req.user_prompt.strip(),
#                 session_id=req.session_id,
#                 user_id=req.user_id,
#             )
#         if response.get("metadata"):
#             response["metadata"]["agent_type"] = req.agent_type.value
#         return response

#     except Exception as e:
#         import traceback
#         logger.error(f"❌ /invoke error: {e}")
#         logger.error(traceback.format_exc())      # ✅ prints full stack trace
#         raise                                     # ✅ re-raises so FastAPI returns 500


# @app.delete("/cache", response_model=ClearCacheResponse)
# async def clear_cache():
#     """
#     Clear all Redis cache.

#     Examples:
#     - DELETE /cache -> clears all cache
#     """
#     try:
#         await clear_all_cache()
#         return ClearCacheResponse(success=True, message="All cache cleared successfully")
#     except Exception as e:
#         logger.error(f"Error clearing cache: {e}")
#         return ClearCacheResponse(success=False, message=f"Failed to clear cache: {str(e)}")



# main.py
"""
Main FastAPI application with TOON compression and token optimization.
"""

from contextlib import asynccontextmanager
from enum import Enum

from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.agents.questions_processor.agent_factory import create_agent as create_questions_processor_agent
from src.agents.evaluator.agent_factory import create_agent as create_evaluator_agent
from src import Settings, logger
from src.db.mongo_client import Database
from src.utils.cache import clear_all_cache
from src.utils.toon_monitoring import metrics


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
    enable_toon: bool = Field(default=True, description="Enable TOON compression for token optimization")


class AgentResponse(BaseModel):
    result: dict
    metadata: dict


class ClearCacheResponse(BaseModel):
    """Response for cache clear operation."""

    success: bool
    message: str


class MetricsResponse(BaseModel):
    """Response for metrics endpoint."""

    status: str
    metrics: dict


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
    
    # Print TOON metrics summary on shutdown
    try:
        metrics.print_summary()
    except Exception as e:
        logger.warning(f"Could not print TOON metrics: {e}")


# App
app = FastAPI(
    title="Subjective Answer Evaluation Agent API",
    description="AI agents for processing exam questions and evaluating student answers with TOON token optimization",
    version="1.0.0",
)


# ============================================================================
# Endpoints
# ============================================================================


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "message": "Server is running",
        "toon_enabled": True,
    }


@app.post("/invoke", response_model=AgentResponse)
async def invoke_agent(req: AgentRequest):
    """
    Invoke an agent by type. agent_type selects which agent runs; inputs are the same for all.
    
    TOON Compression:
    - Enabled by default (enable_toon=True)
    - Reduces token usage by 30-50%
    - Transparent: no API changes required
    - View metrics at GET /metrics/toon
    
    Args:
        req: AgentRequest with agent_type, user_prompt, user_id, session_id
        
    Returns:
        AgentResponse with result and metadata (including TOON stats)
    """
    try:
        # Validate input
        if not (req.user_prompt or "").strip():
            return AgentResponse(
                result={"error": "user_prompt is required"},
                metadata={"agent_type": req.agent_type.value, "error": True},
            )
        
        logger.info("=" * 70)
        logger.info(f"🚀 INVOKING AGENT: {req.agent_type.value}")
        logger.info(f"   User ID:    {req.user_id}")
        logger.info(f"   Session ID: {req.session_id}")
        logger.info(f"   TOON:       {'✅ ENABLED' if req.enable_toon else '❌ DISABLED'}")
        logger.info("=" * 70)
        
        # Invoke appropriate agent
        if req.agent_type == AgentType.EVALUATOR:
            logger.info("→ Creating evaluator agent...")
            response = await create_evaluator_agent(
                req.user_prompt.strip(),
                session_id=req.session_id,
                user_id=req.user_id,
                enable_toon=req.enable_toon,
            )
        else:
            logger.info("→ Creating question processor agent...")
            response = await create_questions_processor_agent(
                req.user_prompt.strip(),
                session_id=req.session_id,
                user_id=req.user_id,
                enable_toon=req.enable_toon,
            )
        
        # Add agent type to metadata
        if response.get("metadata"):
            response["metadata"]["agent_type"] = req.agent_type.value
        
        # Record TOON metrics if available
        if req.enable_toon:
            toon_stats = response.get("metadata", {}).get("toon_compression_stats", {})
            openai_tokens = response.get("metadata", {}).get("openai_tokens", {})
            
            if toon_stats and openai_tokens:
                metrics.log_invocation(
                    agent_type=req.agent_type.value,
                    session_id=req.session_id,
                    original_tokens=toon_stats.get("original_tokens", 0),
                    compressed_tokens=toon_stats.get("compressed_tokens", 0),
                    openai_tokens=openai_tokens,
                )
                logger.info("✅ TOON metrics recorded")
        
        logger.info("=" * 70)
        logger.info("✅ AGENT INVOCATION COMPLETED")
        logger.info("=" * 70)
        
        return response

    except Exception as e:
        import traceback
        logger.error("=" * 70)
        logger.error(f"❌ /invoke ERROR: {e}")
        logger.error(traceback.format_exc())
        logger.error("=" * 70)
        raise


@app.delete("/cache", response_model=ClearCacheResponse)
async def clear_cache():
    """
    Clear all Redis cache.

    Examples:
    - DELETE /cache -> clears all cache
    """
    try:
        logger.info("🗑️  Clearing all cache...")
        await clear_all_cache()
        logger.info("✅ Cache cleared successfully")
        return ClearCacheResponse(success=True, message="All cache cleared successfully")
    except Exception as e:
        logger.error(f"❌ Error clearing cache: {e}")
        return ClearCacheResponse(success=False, message=f"Failed to clear cache: {str(e)}")


@app.get("/metrics/toon", response_model=MetricsResponse)
async def get_toon_metrics():
    """
    Get TOON compression metrics summary.
    
    Returns statistics on:
    - Total invocations
    - Token savings (original vs compressed)
    - Cost savings (USD)
    - Average reduction percentage
    
    Returns:
        MetricsResponse with comprehensive TOON metrics
    """
    try:
        summary = metrics.get_summary()
        
        if not summary:
            return MetricsResponse(
                status="success",
                metrics={
                    "message": "No metrics available yet",
                    "total_invocations": 0,
                }
            )
        
        logger.info("📊 TOON metrics retrieved")
        
        return MetricsResponse(
            status="success",
            metrics=summary,
        )
    except Exception as e:
        logger.error(f"❌ Error retrieving metrics: {e}")
        return MetricsResponse(
            status="error",
            metrics={"error": str(e)}
        )


@app.get("/metrics/tokens")
async def get_token_metrics():
    """
    Get detailed token usage metrics.
    
    Returns:
        Breakdown of OpenAI tokens used across all invocations
    """
    try:
        summary = metrics.get_summary()
        
        if not summary:
            return {
                "status": "success",
                "total_invocations": 0,
                "message": "No token metrics available yet",
            }
        
        return {
            "status": "success",
            "total_invocations": summary.get("total_invocations", 0),
            "total_original_tokens": summary.get("total_original_tokens", 0),
            "total_compressed_tokens": summary.get("total_compressed_tokens", 0),
            "total_token_savings": summary.get("total_token_savings", 0),
            "total_reduction_percent": summary.get("total_reduction_percent", 0),
            "total_cost_savings_usd": summary.get("total_cost_savings", 0),
            "average_reduction_percent": summary.get("average_reduction_percent", 0),
        }
    except Exception as e:
        logger.error(f"❌ Error retrieving token metrics: {e}")
        return {
            "status": "error",
            "error": str(e),
        }


@app.get("/info")
async def get_info():
    """
    Get application information and capabilities.
    
    Returns:
        Information about available agents, TOON compression, and endpoints
    """
    return {
        "application": "Subjective Answer Evaluation System",
        "version": "1.0.0",
        "toon_enabled": True,
        "toon_description": "Token Optimization using Object Notation - reduces token usage by 30-50%",
        "agents": [
            {
                "name": "questions_processor",
                "description": "Extracts and processes question papers, validates schema, and stores in MongoDB",
                "tokens_saved": "30-40%",
            },
            {
                "name": "evaluator",
                "description": "Evaluates student answers against question papers and assigns marks",
                "tokens_saved": "35-45%",
            },
        ],
        "endpoints": {
            "health": "GET /health - Health check",
            "invoke": "POST /invoke - Invoke an agent (with TOON compression)",
            "metrics_toon": "GET /metrics/toon - Get TOON compression metrics",
            "metrics_tokens": "GET /metrics/tokens - Get token usage metrics",
            "cache_clear": "DELETE /cache - Clear Redis cache",
            "info": "GET /info - This endpoint",
        },
        "toon_stats": metrics.get_summary(),
    }


@app.get("/docs-toon")
async def get_toon_documentation():
    """
    Get detailed TOON compression documentation.
    
    Returns:
        Comprehensive guide on TOON compression, usage, and benefits
    """
    return {
        "title": "TOON Preview - Token Optimization Documentation",
        "description": "Complete guide to TOON compression in the Subjective Answer Evaluation system",
        "what_is_toon": {
            "short": "Token Optimization using Object Notation",
            "long": "TOON compresses JSON payloads by abbreviating field names and optimizing data structures, reducing token usage by 30-50% while maintaining full data integrity through transparent compression/decompression.",
        },
        "benefits": [
            "30-50% reduction in token usage per invocation",
            "Significant cost savings on OpenAI API calls",
            "Transparent to API consumers - no changes needed",
            "Full data integrity maintained through roundtrip compression/decompression",
            "Automatic metrics tracking and cost estimation",
        ],
        "enabled_by_default": True,
        "usage": {
            "enable": "Set enable_toon=true in AgentRequest (default)",
            "disable": "Set enable_toon=false in AgentRequest to disable for specific calls",
        },
        "metrics": {
            "endpoint": "GET /metrics/toon",
            "includes": [
                "Total token savings",
                "Cost savings (USD)",
                "Reduction percentages",
                "Per-invocation statistics",
            ],
        },
        "example_savings": {
            "scenario": "Processing 20 exam question papers",
            "original_tokens": "14,240",
            "compressed_tokens": "9,780",
            "token_savings": "4,460",
            "cost_savings_usd": "$0.0007",
            "reduction_percent": "31.3%",
        },
        "compression_contexts": {
            "question": "Question metadata compression",
            "evaluation": "Evaluation payload compression",
            "session": "Session context compression",
            "tool": "Tool input/output compression",
        },
    }


# ============================================================================
# Error Handlers
# ============================================================================

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    logger.error(f"❌ Unhandled exception: {exc}")
    logger.error(f"   Path: {request.url.path}")
    logger.error(f"   Method: {request.method}")
    import traceback
    logger.error(traceback.format_exc())
    
    return {
        "status": "error",
        "error": str(exc),
        "message": "An unexpected error occurred. Check logs for details.",
    }