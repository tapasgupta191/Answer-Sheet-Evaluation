# tests/test_toon_preview.py (UPDATED)
"""
Unit tests for TOON Preview token optimization.
Run with: python -m pytest tests/test_toon_preview.py -v
"""

import json
from src.utils.toon_preview import (
    TOONCompressor,
    compress_json,
    decompress_json,
    get_compression_stats,
    count_tokens_approximate,
    REVERSE_ABBREVIATIONS,
)


def test_compress_questions():
    """Test question compression."""
    questions = [
        {
            "questionNumber": "1",
            "questionText": "What is 2+2?",
            "questionType": "numerical",
            "answer": "4",
            "maxMarks": 5,
            "evaluationSteps": [
                {"stepId": 1, "description": "Check answer", "marks": 5}
            ]
        }
    ]
    
    compressor = TOONCompressor()
    compressed = compressor.compress_questions(questions)
    
    # Verify keys are abbreviated
    assert "qn" in compressed[0]
    assert "qt" in compressed[0]
    assert "qtype" in compressed[0]
    assert "mm" in compressed[0]
    
    # Verify values are preserved
    assert compressed[0]["qn"] == "1"
    assert compressed[0]["ans"] == "4"
    
    print("✓ Question compression test passed")


def test_decompress_questions():
    """Test question decompression."""
    compressed = [
        {
            "qn": "1",
            "qt": "What is 2+2?",
            "qtype": "numerical",
            "ans": "4",
            "mm": 5,
            "evs": [
                {"stid": 1, "desc": "Check answer", "mk": 5}
            ]
        }
    ]
    
    compressor = TOONCompressor()
    decompressed = compressor.decompress_questions(compressed)
    
    # Verify keys are restored
    assert "questionNumber" in decompressed[0]
    assert "questionText" in decompressed[0]
    assert "questionType" in decompressed[0]
    assert "maxMarks" in decompressed[0]
    
    # Verify values are preserved
    assert decompressed[0]["questionNumber"] == "1"
    assert decompressed[0]["answer"] == "4"
    
    print("✓ Question decompression test passed")


def test_no_abbreviation_conflicts():
    """Test that there are no abbreviation conflicts."""
    # All values must be unique
    values = list(REVERSE_ABBREVIATIONS.keys())
    unique_values = set(values)
    
    assert len(values) == len(unique_values), f"Duplicate abbreviations found: {[v for v in unique_values if values.count(v) > 1]}"
    print("✓ No abbreviation conflicts test passed")


def test_compress_payload():
    """Test full payload compression."""
    payload = {
        "examId": "exam-123",
        "class": "10A",
        "subject": "Mathematics",
        "totalMarks": 100,
        "durationMinutes": 180,
        "questions": [
            {
                "questionNumber": "1",
                "questionText": "Long question text here",
                "maxMarks": 10,
                "evaluationSteps": []
            }
        ]
    }
    
    compressor = TOONCompressor()
    compressed = compressor.compress_payload(payload, context="question")
    
    # Verify compression happened
    original_str = json.dumps(payload)
    compressed_str = json.dumps(compressed)
    assert len(compressed_str) < len(original_str)
    
    print(f"✓ Payload compression test passed (reduction: {len(original_str) - len(compressed_str)} bytes)")


def test_roundtrip():
    """Test compression/decompression roundtrip."""
    original = {
        "examId": "exam-456",
        "questions": [
            {
                "questionNumber": "2a",
                "questionText": "Question text",
                "answer": "Answer text",
                "maxMarks": 20,
                "evaluationSteps": [
                    {"stepId": 1, "description": "Step 1", "marks": 10}
                ]
            }
        ]
    }
    
    compressor = TOONCompressor()
    compressed = compressor.compress_payload(original)
    decompressed = compressor.decompress_payload(compressed)
    
    # Debug: print if they don't match
    if decompressed != original:
        print("\nDEBUG: Original vs Decompressed:")
        print(f"Original: {json.dumps(original, indent=2)}")
        print(f"Decompressed: {json.dumps(decompressed, indent=2)}")
    
    # Verify roundtrip
    assert decompressed == original, f"Roundtrip failed:\nOriginal: {original}\nDecompressed: {decompressed}"
    print("✓ Roundtrip test passed")


def test_compression_stats():
    """Test compression statistics."""
    payload = {
        "questions": [
            {"questionNumber": str(i), "questionText": f"Q{i}", "maxMarks": 5}
            for i in range(10)
        ]
    }
    
    compressor = TOONCompressor()
    compressed = compressor.compress_payload(payload)
    stats = get_compression_stats(payload, compressed)
    
    assert stats["reduction_percent"] > 10
    assert stats["reduction_bytes"] > 0
    print(f"✓ Compression stats test passed (reduction: {stats['reduction_percent']:.1f}%)")


def test_token_counting():
    """Test approximate token counting."""
    text = "This is a test sentence for token counting." * 10
    tokens = count_tokens_approximate(text)
    
    # Rough estimate: 1 token per 4 chars
    expected_tokens = len(text) // 4
    assert tokens == expected_tokens
    print(f"✓ Token counting test passed ({tokens} tokens)")


def test_json_functions():
    """Test compress_json and decompress_json functions."""
    data = {
        "questions": [
            {
                "questionNumber": "1",
                "questionText": "Test question",
                "maxMarks": 10
            }
        ]
    }
    
    # Test compression
    compressed_str = compress_json(data, context="question")
    assert isinstance(compressed_str, str)
    assert len(compressed_str) > 0
    
    # Test decompression
    decompressed = decompress_json(compressed_str)
    assert "questions" in decompressed
    assert decompressed["questions"][0]["questionNumber"] == "1"
    
    print("✓ JSON functions test passed")


if __name__ == "__main__":
    test_no_abbreviation_conflicts()
    test_compress_questions()
    test_decompress_questions()
    test_compress_payload()
    test_roundtrip()
    test_compression_stats()
    test_token_counting()
    test_json_functions()
    print("\n✅ All TOON Preview tests passed!")