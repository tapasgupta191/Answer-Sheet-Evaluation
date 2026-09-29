# src/utils/toon_integration.py
"""
TOON integration helpers for agents and tools.
Provides convenient functions for applying compression at key points.
"""

import json
from typing import Any, Dict, List
from src.utils.toon_preview import (
    TOONCompressor,
    get_compression_stats,
    get_compressor,
)
from src import logger


def compress_tool_input(tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compress tool input arguments before sending to agent.
    
    Args:
        tool_name: Name of the tool (e.g., "do_evaluation")
        args: Tool arguments dictionary
    
    Returns:
        Compressed arguments
    """
    compressor = get_compressor("medium")
    
    # Determine context based on tool name
    if "question" in tool_name.lower():
        context = "question"
    elif "evaluation" in tool_name.lower():
        context = "evaluation"
    else:
        context = "tool"
    
    compressed = compressor.compress_payload(args, context)
    
    # Log compression stats for large payloads
    if isinstance(args, dict) and "questions" in args:
        stats = get_compression_stats(args, compressed)
        if stats["reduction_percent"] > 10:
            logger.info(f"Tool {tool_name}: {stats['reduction_percent']:.1f}% token reduction")
    
    return compressed


def decompress_tool_input(compressed_args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Decompress tool input arguments after receiving from agent.
    
    Args:
        compressed_args: Compressed tool arguments
    
    Returns:
        Decompressed arguments
    """
    compressor = get_compressor("medium")
    return compressor.decompress_payload(compressed_args)


def compress_session_context(session_data: Dict[str, Any]) -> str:
    """
    Compress session data for context injection into agent prompt.
    
    Args:
        session_data: Session dictionary with executions and messages
    
    Returns:
        Compressed and serialized session data as string
    """
    compressor = get_compressor("medium")
    compressed = compressor.compress_payload(session_data, context="session")
    
    # Minimize JSON serialization
    return json.dumps(compressed, separators=(',', ':'))


def compress_question_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compress question metadata for passing to agent.
    
    Args:
        metadata: Full question metadata dictionary
    
    Returns:
        Compressed metadata
    """
    compressor = get_compressor("medium")
    return compressor.compress_payload(metadata, context="question")


def decompress_question_metadata(compressed_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Decompress question metadata from agent.
    
    Args:
        compressed_metadata: Compressed metadata
    
    Returns:
        Full metadata with original field names
    """
    compressor = get_compressor("medium")
    return compressor.decompress_payload(compressed_metadata)


def compress_evaluation_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compress evaluation payload for scoring LLM.
    
    Args:
        payload: Evaluation payload with questions and answers
    
    Returns:
        Compressed payload
    """
    compressor = get_compressor("aggressive")  # More aggressive for large evaluations
    return compressor.compress_payload(payload, context="evaluation")


def estimate_token_savings(original_payload: Dict[str, Any], context: str = "general") -> Dict[str, Any]:
    """
    Estimate token savings from compression.
    
    Args:
        original_payload: Original uncompressed payload
        context: Context for compression type
    
    Returns:
        Statistics dictionary
    """
    compressor = get_compressor("medium")
    compressed = compressor.compress_payload(original_payload, context)
    return get_compression_stats(original_payload, compressed)