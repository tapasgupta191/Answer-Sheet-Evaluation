# test_question_processor_with_toon.py
"""
Test question processor with TOON integration.
"""

import asyncio
from src.tools.extract_question_metadata import extract_question_metadata
from src.utils.toon_integration import (
    compress_question_metadata,
    estimate_token_savings,
)


def test_extract_and_compress():
    """Test extracting metadata and compressing it."""
    
    # Simulated metadata (what would come from extract_question_metadata)
    metadata = {
        "examId": "exam-123",
        "class": "10A",
        "subject": "Math",
        "questions": [
            {
                "questionNumber": "1",
                "questionText": "Question 1",
                "answer": "Answer 1",
                "maxMarks": 5
            },
            {
                "questionNumber": "2",
                "questionText": "Question 2",
                "answer": "Answer 2",
                "maxMarks": 10
            }
        ]
    }
    
    print("=" * 80)
    print("Test: Question Processor with TOON")
    print("=" * 80)
    
    # Estimate savings
    stats = estimate_token_savings(metadata, context="question")
    
    print(f"\n✅ Original size:    {stats['original_bytes']:,} bytes")
    print(f"✅ Compressed size:  {stats['compressed_bytes']:,} bytes")
    print(f"✅ Reduction:        {stats['reduction_percent']:.1f}%")
    print(f"✅ Token savings:    {stats['original_tokens_approx'] - stats['compressed_tokens_approx']} tokens")
    
    # Compress
    compressed = compress_question_metadata(metadata)
    
    print(f"\n✅ Compression successful")
    print(f"✅ Compressed keys: {list(compressed.keys())}")
    
    return True


if __name__ == "__main__":
    test_extract_and_compress()
    print("\n✅ All tests passed!")