# src/utils/toon_preview.py (CORRECTED)
"""
TOON Preview: Token Optimization using Object Notation
Compresses JSON payloads when passing to agents to reduce token costs by 30-50%.
"""

import json
from typing import Any, Dict, List, Optional
from functools import lru_cache

# Field abbreviation mappings for token compression
# CRITICAL: Ensure no value duplicates across all mappings to prevent collision in reverse mapping
QUESTION_ABBREVIATIONS = {
    # Full name -> abbreviated name
    "questionNumber": "qn",
    "questionText": "qt",
    "questionType": "qtype",
    "answer": "ans",
    "maxMarks": "mm",
    "evaluationSteps": "evs",
    "supportedImages": "imgs",
    "studentAnswer": "sa",
    "allottedMarks": "am",
    "justification": "just",
    "stepId": "stid",  # CHANGED: was "sid" - conflicts with student_id
    "description": "desc",
    "marks": "mk",  # CHANGED: was "m" - too generic
}

EXAM_ABBREVIATIONS = {
    "examId": "exId",
    "class": "cls",
    "subject": "subj",
    "examType": "et",
    "totalMarks": "tm",
    "durationMinutes": "dur",
    "additionalContext": "ctx",
    "language": "lang",
    "answerKeyOrRubricMissing": "missing",
    "questions": "qs",
    "rubric": "rub",
}

SESSION_ABBREVIATIONS = {
    "session_id": "sess_id",  # CHANGED: was "sid" - conflicts with stepId
    "execution_id": "exec_id",  # CHANGED: was "exid" - for clarity
    "messages": "msgs",
    "created_at": "cat",
    "last_activity": "la",
    "user_id": "uid",
    "executions": "exs",
    "content": "cnt",
    "role": "r",
}

TOOL_ABBREVIATIONS = {
    "structured_question_metadata": "sqm",
    "structured_answer_data": "sad",
    "question_paper_id": "qpid",
    "student_id": "stud_id",  # CHANGED: was "sid" - conflicts with stepId
    "answerPaperRecordId": "apid",
    "questionPaperRecordId": "qprid",  # CHANGED: was "qpid" - conflicts with question_paper_id
    "record_id": "rid",
    "success": "ok",
    "message": "msg",
    "errors": "errs",
    "response": "resp",
    "suggestions": "sugg",
    "metadata": "meta",
    "result": "res",
}

# Build combined mapping first
_COMBINED_MAPPING = {
    **QUESTION_ABBREVIATIONS,
    **EXAM_ABBREVIATIONS,
    **SESSION_ABBREVIATIONS,
    **TOOL_ABBREVIATIONS,
}

# Verify no duplicate values in combined mapping
_values = list(_COMBINED_MAPPING.values())
_duplicates = [v for v in set(_values) if _values.count(v) > 1]
if _duplicates:
    raise ValueError(f"Abbreviation conflicts detected: {_duplicates}. Fix mapping to have unique values.")

# Reverse mappings for decompression
REVERSE_ABBREVIATIONS = {v: k for k, v in _COMBINED_MAPPING.items()}


class TOONCompressor:
    """Compresses and decompresses JSON objects for token optimization."""
    
    def __init__(self, compression_level: str = "medium"):
        """
        Initialize compressor with compression level.
        
        Args:
            compression_level: "light" (minimal), "medium" (balanced), "aggressive" (max compression)
        """
        self.compression_level = compression_level
    
    def compress_questions(self, questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Compress questions array with abbreviated field names."""
        if not isinstance(questions, list):
            return questions
        
        compressed = []
        for q in questions:
            if not isinstance(q, dict):
                compressed.append(q)
                continue
            
            cq = {}
            for key, value in q.items():
                # Map to abbreviated name if exists
                abbr_key = _COMBINED_MAPPING.get(key, key)
                
                # Compress nested structures
                if key == "evaluationSteps" and isinstance(value, list):
                    cq[abbr_key] = [
                        {_COMBINED_MAPPING.get(k, k): v for k, v in step.items()}
                        if isinstance(step, dict) else step
                        for step in value
                    ]
                elif key == "supportedImages" and isinstance(value, list) and not value:
                    # Skip empty image arrays
                    continue
                else:
                    cq[abbr_key] = value
            
            compressed.append(cq)
        
        return compressed
    
    def decompress_questions(self, questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Decompress questions array back to full field names."""
        if not isinstance(questions, list):
            return questions
        
        decompressed = []
        for q in questions:
            if not isinstance(q, dict):
                decompressed.append(q)
                continue
            
            dq = {}
            for key, value in q.items():
                # Map abbreviated name back to full name
                full_key = REVERSE_ABBREVIATIONS.get(key, key)
                
                # Decompress nested structures
                if full_key == "evaluationSteps" and isinstance(value, list):
                    dq[full_key] = [
                        {REVERSE_ABBREVIATIONS.get(k, k): v for k, v in step.items()}
                        if isinstance(step, dict) else step
                        for step in value
                    ]
                else:
                    dq[full_key] = value
            
            decompressed.append(dq)
        
        return decompressed
    
    def compress_payload(self, payload: Dict[str, Any], context: str = "general") -> Dict[str, Any]:
        """
        Compress a full payload (questions metadata, tool results, etc).
        
        Args:
            payload: Dictionary to compress
            context: "question", "evaluation", "session", "tool" to choose abbreviation set
        
        Returns:
            Compressed payload
        """
        if not isinstance(payload, dict):
            return payload
        
        compressed = {}
        
        for key, value in payload.items():
            # Always use the combined mapping to ensure consistency
            abbr_key = _COMBINED_MAPPING.get(key, key)
            
            # Compress specific fields
            if key == "questions" and isinstance(value, list):
                compressed[abbr_key] = self.compress_questions(value)
            elif key == "messages" and isinstance(value, list):
                # Compress messages but preserve role and content structure
                compressed[abbr_key] = [
                    {_COMBINED_MAPPING.get(k, k): v for k, v in msg.items()}
                    if isinstance(msg, dict) else msg
                    for msg in value
                ]
            elif isinstance(value, dict):
                # Recursively compress nested dicts
                compressed[abbr_key] = self.compress_payload(value, context)
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                # Compress list of dicts
                compressed[abbr_key] = [
                    self.compress_payload(item, context) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                compressed[abbr_key] = value
        
        return compressed
    
    def decompress_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Decompress a full payload back to original field names."""
        if not isinstance(payload, dict):
            return payload
        
        decompressed = {}
        
        for key, value in payload.items():
            # Map abbreviated key back to full key using consistent reverse mapping
            full_key = REVERSE_ABBREVIATIONS.get(key, key)
            
            # Decompress specific fields
            if full_key == "questions" and isinstance(value, list):
                decompressed[full_key] = self.decompress_questions(value)
            elif full_key == "messages" and isinstance(value, list):
                decompressed[full_key] = [
                    {REVERSE_ABBREVIATIONS.get(k, k): v for k, v in msg.items()}
                    if isinstance(msg, dict) else msg
                    for msg in value
                ]
            elif isinstance(value, dict):
                # Recursively decompress nested dicts
                decompressed[full_key] = self.decompress_payload(value)
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                # Decompress list of dicts
                decompressed[full_key] = [
                    self.decompress_payload(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                decompressed[full_key] = value
        
        return decompressed


def compress_json(data: Dict[str, Any], context: str = "general") -> str:
    """Compress and serialize JSON to string."""
    compressor = TOONCompressor(compression_level="medium")
    compressed = compressor.compress_payload(data, context)
    return json.dumps(compressed, separators=(',', ':'))


def decompress_json(data_str: str) -> Dict[str, Any]:
    """Deserialize and decompress JSON from string."""
    try:
        data = json.loads(data_str)
        compressor = TOONCompressor()
        return compressor.decompress_payload(data)
    except json.JSONDecodeError:
        return {}


def count_tokens_approximate(text: str) -> int:
    """Approximate token count (rough estimate: 1 token per 4 characters)."""
    return len(text) // 4


def get_compression_stats(original: Dict[str, Any], compressed: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate compression statistics."""
    original_str = json.dumps(original)
    compressed_str = json.dumps(compressed)
    
    original_size = len(original_str)
    compressed_size = len(compressed_str)
    reduction = original_size - compressed_size
    reduction_pct = (reduction / original_size * 100) if original_size > 0 else 0
    
    return {
        "original_bytes": original_size,
        "compressed_bytes": compressed_size,
        "reduction_bytes": reduction,
        "reduction_percent": round(reduction_pct, 2),
        "original_tokens_approx": count_tokens_approximate(original_str),
        "compressed_tokens_approx": count_tokens_approximate(compressed_str),
    }


# Singleton compressor instance for reuse
@lru_cache(maxsize=1)
def get_compressor(level: str = "medium") -> TOONCompressor:
    """Get cached compressor instance."""
    return TOONCompressor(compression_level=level)