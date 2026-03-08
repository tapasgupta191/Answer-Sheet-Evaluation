from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime


# -----------------------------
# Shared Models
# -----------------------------


class ExamDetails(BaseModel):
    examId: Optional[str] = None
    className: Optional[str] = None
    subject: Optional[str] = None
    examType: Optional[str] = None
    board: Optional[str] = None
    language: Optional[str] = "en"
    totalMarks: Optional[int] = None
    durationMinutes: Optional[int] = None


# -----------------------------
# Input Schema
# -----------------------------


class QuestionProcessingInput(BaseModel):
    questionPaperPdfUrl: Optional[str] = None
    answerKeyPdfUrl: Optional[str] = None
    rubricText: Optional[str] = None
    examDetails: Optional[ExamDetails] = None
    additionalContext: Optional[str] = None


# -----------------------------
# Question Models
# -----------------------------


class EvaluationStep(BaseModel):
    stepId: int
    description: str
    marks: float


class Question(BaseModel):
    questionNumber: str
    questionText: str
    questionType: Optional[str] = None
    answer: Optional[str] = None
    maxMarks: Optional[float] = None
    evaluationSteps: Optional[List[EvaluationStep]] = None
    supportedImages: Optional[List[str]] = None


# -----------------------------
# Output Schema
# -----------------------------


class QuestionProcessingOutput(BaseModel):
    examDetails: Optional[ExamDetails] = None
    questions: List[Question]

    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None
