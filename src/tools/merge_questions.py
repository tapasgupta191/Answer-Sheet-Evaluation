"""
Merge two question lists (e.g. from question paper + answer key) by question number.
Used by extract_question_metadata to merge paper and key results.
"""

from typing import Any, Dict, List


def _normalize_qnum(qnum: Any) -> str:
    """Normalize question number for matching (e.g. 1a, 1(a), 1A -> 1a)."""
    if qnum is None:
        return ""
    s = str(qnum).strip().lower()
    # 1(a) -> 1a, 1 (a) -> 1a
    for c in "()[] ":
        s = s.replace(c, "")
    return s


def merge_questions(
    questions_from_paper: List[Dict[str, Any]],
    questions_from_key: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Merge two question lists by questionNumber.
    Use for: question paper PDF result + answer key PDF result.

    - Same questionNumber: merge into one item; prefer answer key for answer,
      and prefer non-empty fields from either (questionText, maxMarks, evaluationSteps, etc.).
    - Questions only in one list: included as-is.

    Returns a single list of merged questions, ordered by first appearance of questionNumber
    (paper order preserved, then key-only items appended).
    """
    if not isinstance(questions_from_paper, list):
        questions_from_paper = []
    if not isinstance(questions_from_key, list):
        questions_from_key = []

    by_num: Dict[str, Dict[str, Any]] = {}

    for q in questions_from_paper:
        if not isinstance(q, dict):
            continue
        num = _normalize_qnum(q.get("questionNumber"))
        if not num:
            num = f"_paper_{len(by_num)}"
        q_copy = dict(q)
        if "supportedImages" not in q_copy:
            q_copy["supportedImages"] = []
        by_num[num] = q_copy

    seen_keys = set()
    for q in questions_from_key:
        if not isinstance(q, dict):
            continue
        num = _normalize_qnum(q.get("questionNumber"))
        if not num:
            num = f"_key_{len(by_num)}"
        seen_keys.add(num)
        if num in by_num:
            # Merge: prefer key for answer, fill missing from key
            existing = by_num[num]
            if q.get("answer"):
                existing["answer"] = q.get("answer") or existing.get("answer", "")
            for key in ("questionText", "questionType", "maxMarks", "evaluationSteps"):
                if key in q and (q[key] or q[key] == 0) and not (existing.get(key)):
                    existing[key] = q[key]
            if q.get("evaluationSteps") and isinstance(q["evaluationSteps"], list):
                existing["evaluationSteps"] = q["evaluationSteps"]
        else:
            q_copy = dict(q)
            if "supportedImages" not in q_copy:
                q_copy["supportedImages"] = []
            by_num[num] = q_copy

    # Preserve order: paper order first, then key-only in key order

    order: list = []
    for q in questions_from_paper:
        if isinstance(q, dict):
            num = _normalize_qnum(q.get("questionNumber")) or f"_paper_{len(order)}"
            if num not in order and num in by_num:
                order.append(num)
    for q in questions_from_key:
        if isinstance(q, dict):
            num = _normalize_qnum(q.get("questionNumber")) or f"_key_{len(order)}"
            if num not in order and num in by_num:
                order.append(num)
    for k in by_num:
        if k not in order:
            order.append(k)

    return [by_num[n] for n in order if n in by_num]
