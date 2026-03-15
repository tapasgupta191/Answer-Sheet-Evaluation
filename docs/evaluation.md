# Evaluation Agent

## Overview

The Evaluation Agent scores student answer scripts against a stored question paper and its evaluation steps.

It processes:

- **Answer PDF** – student script (digital or scanned)
- **Question Paper ID** – reference to the stored question paper in MongoDB

The system uses the same **response shape** as the Question Processing Agent: **record_id** in the response (holds the stored answer paper `_id` when evaluation is stored).

The agent uses tools to:

1. Process the answer PDF into a structured schema (aligned with the question schema).
2. Fetch questions and evaluation steps from MongoDB by question paper id.
3. Run the evaluation and produce scores.

---

# Inputs

### 1. Answer PDF

Student answer script. May contain:

- Answers by question number
- Step-wise solutions
- Handwritten or typed text

OCR is applied for consistent extraction (same utils as question processor).

---

### 2. Question Paper ID

MongoDB document id of the question paper in **questions_metadata**. Used to load:

- Question text and numbers
- Model answers
- **evaluationSteps** (stepId, description, marks) for step-wise marking

---

### 3. Student ID

Identifier for the student whose script is being evaluated. Stored on the answer-paper document and used for reporting/filtering.

---

# Processing Flow

1. **Validate the request**  
   Ensure **answer PDF** (path), **question paper id**, and **student id** are provided.

2. **Call Tool 1: answer_pdf_processor**  
   - Input: path to the answer PDF.  
   - Processing: extract text (OCR), parse into the **answer** schema (questionNumber → studentAnswer, etc.).  
   - Output: **structured_answer_data** with an **answer** array (not "questions").

3. **Call Tool 2: get_questions_and_evaluation_steps**  
   - Input: **question_paper_id**.  
   - Processing: fetch the document from **questions_metadata** by `_id`.  
   - Output: questions array with **evaluationSteps** (and model answers, maxMarks, etc.).

4. **Call Tool 3: do_evaluation**  
   - Input: **structured_answer_data** (from Tool 1), **questions + evaluation steps** (from Tool 2), and **student_id**.  
   - Processing: compare student answers to model answers and step criteria; assign **allottedMarks** and **justification** per question.  
   - Output: evaluation result with **answer** array (studentAnswer, allottedMarks, justification, etc.) and **record_id** after storage.

5. **Persist and respond**  
   - Store the evaluation document (see **MongoDB schema** below) in **answer_papers** (or **evaluations**) with **answer** array and **studentId**.  
   - Return the same response format as the question processor (**record_id** in the response).

---

# Agent Tools

## Tool 1: answer_pdf_processor

**Purpose:** Get PDF data and process it into a schema aligned with the question schema.

**Inputs:**

- **answer_pdf**: str (file path to the student answer PDF)

**Processing:**

1. Use OCR (e.g. `utils/gemini_ocr`) to extract text from the PDF.
2. Parse by question number (and optional steps) into a structured form.
3. Return a structure that can be matched to questions by `questionNumber` (e.g. list of `{ questionNumber, answerText, steps? }`).

**Output:**

- **structured_answer_data**: object with **answer** array (field name is **answer**, not "questions"). Each item has at least **questionNumber** and **studentAnswer**; structure aligns with the stored **answer** schema below.

---

## Tool 2: get_questions_and_evaluation_steps

**Purpose:** Load questions and evaluation steps from MongoDB by question paper id.

**Inputs:**

- **question_paper_id**: str (MongoDB `_id` of the document in **questions_metadata**)

**Processing:**

1. Query **questions_metadata** by `_id` = `question_paper_id`.
2. Return the document (or the `questions` array with **evaluationSteps**, model **answer**, **maxMarks**, etc.).

**Output:**

- Question paper document or normalized **questions** array with **evaluationSteps** (stepId, description, marks) and model answers.

---

## Tool 3: do_evaluation

**Purpose:** Run the evaluation using student answers and question paper data.

**Inputs:**

- **structured_answer_data**: from Tool 1 (object with **answer** array: questionNumber, studentAnswer per item).
- **questions_with_evaluation_steps**: from Tool 2 (questions, model answers, evaluationSteps, maxMarks).
- **student_id**: str (student identifier; stored on the answer-paper document).

**Processing:**

1. Match each item in **answer** to the corresponding question by `questionNumber`.
2. For each question, compare **studentAnswer** to model answer and/or step criteria.
3. Assign **allottedMarks** and **justification** per question (and per step if applicable).
4. Compute total marks.
5. Store the document (see MongoDB schema) and return **record_id** (the stored document `_id`).

**Output:**

- Evaluation result with **answer** array: each item has **all question fields** (questionNumber, questionText, questionType, answer, maxMarks, evaluationSteps, supportedImages) **plus** studentAnswer, allottedMarks, justification; and **record_id** after storage.

---

# MongoDB Schema (Answer Evaluation)

The evaluation result is stored in a separate collection from question papers. Use **answer** as the array field name (not "questions").

**Database:** `agent_db`  
**Collection:** `answer_papers` (or `evaluations`)

**Document:**

| Field | Type | Description |
|-------|------|-------------|
| `_id` | string | UUID; answer paper record id (returned to client as **record_id** in the agent response). |
| `studentId` | string | Student identifier (required). |
| `questionPaperId` | string | MongoDB `_id` of the question paper in **questions_metadata**. |
| `totalMarks` | number | Total marks allotted for this script. |
| `answer` | array | List of answer objects (see below). **Not** "questions". |
| *(optional)* `createdAt` | date | When the record was created. |
| *(optional)* `updatedAt` | date | When the record was last updated. |

**Answer object** (each element of `answer`):

Each item includes **all question fields** (copied from the question paper) **plus** the evaluation-only fields.

**All question fields** (from question paper / questions_metadata):

| Field | Type | Description |
|-------|------|-------------|
| `questionNumber` | string | e.g. `"1"`, `"2a"`, `"2b"`. |
| `questionText` | string | Question text. |
| `questionType` | string | mcq, trueFalse, shortAnswer, longAnswer, numerical, fillBlank, multiPart. |
| `answer` | string | Model / correct answer (from question paper). |
| `maxMarks` | number | Max marks for this question. |
| `evaluationSteps` | array | Step-wise marking: `[{ stepId, description, marks }, ...]`. |
| `supportedImages` | array | Reserved; from question paper (e.g. `[]`). |

**Evaluation-only fields** (added for each answer):

| Field | Type | Description |
|-------|------|-------------|
| `studentAnswer` | string | The student's answer text (extracted from PDF or typed). |
| `allottedMarks` | number | Marks given for this question. |
| `justification` | string | Reason for the mark (e.g. "Correct formula and substitution; final answer matches model." or "Partial credit: formula correct, arithmetic error."). |

*(optional)* `stepMarks`: array of marks per step if step-wise evaluation is done.

Naming: camelCase, Mongo-friendly. All field names above are the canonical names for the evaluation store.

**Example document:**

```json
{
  "_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "studentId": "student-001",
  "questionPaperId": "550e8400-e29b-41d4-a716-446655440000",
  "totalMarks": 7,
  "answer": [
    {
      "questionNumber": "1",
      "questionText": "Solve 2x + 3 = 11",
      "questionType": "shortAnswer",
      "answer": "x = 4",
      "maxMarks": 5,
      "evaluationSteps": [
        { "stepId": 1, "description": "Rearrange equation", "marks": 2 },
        { "stepId": 2, "description": "Solve for x", "marks": 3 }
      ],
      "supportedImages": [],
      "studentAnswer": "2x = 8, x = 4",
      "allottedMarks": 5,
      "justification": "Correct rearrangement and solution; answer matches model."
    },
    {
      "questionNumber": "2a",
      "questionText": "Find the derivative of x^2.",
      "questionType": "shortAnswer",
      "answer": "2x",
      "maxMarks": 2,
      "evaluationSteps": null,
      "supportedImages": [],
      "studentAnswer": "2x",
      "allottedMarks": 2,
      "justification": "Correct formula applied."
    }
  ]
}
```

---

# Response Format (strict JSON)

Same shape as the Question Paper Processor: **record_id** (not a different field name).

```json
{
  "response": "<markup: status / errors / summary for the user>",
  "record_id": "",
  "suggestions": []
}
```

- **response** (str): Message to the user – evaluation status, errors, or what is missing. All text goes here.
- **record_id** (str): Same as question processor. ID of the stored answer paper / evaluation record after a successful run; `""` when nothing has been stored yet.
- **suggestions** (array of str): Clickable options; when the user clicks one, that exact string is sent as their reply. Phrase as **user responses**. Use `[]` when there are no options.

---

# Session / Context

**No session context.** The evaluator is a single-shot flow: process once and done. No conversation history or prior turns are loaded. Each request is independent (answer PDF + question paper id + student id → run tools → return result). If the API still accepts `user_id` and `session_id` for consistency, they are not used to fetch or store session context for this agent.

---

# API Endpoint

**POST /invoke**

- **agent_type**: `"evaluator"` for this flow.
- **user_prompt**: Must convey (or reference) **answer PDF path**, **question paper id**, and **student id**.
- **user_id**, **session_id**: May be required by the shared endpoint; no session context is used for the evaluator.

---

# Notes

- **No session context**: Evaluator runs once per request; no follow-up or conversation history.
- **studentId** is required and must be stored on every answer-paper document.
- The stored array is named **answer** (not "questions"). Each item has **all question fields** (questionNumber, questionText, questionType, answer, maxMarks, evaluationSteps, supportedImages) **plus** **studentAnswer**, **allottedMarks**, and **justification**.
- Answer PDF processor should reuse the same OCR utilities as the question processor (`utils/gemini_ocr`) and produce an **answer** array that aligns with question numbering (e.g. 1a, 1b) for matching.
- Evaluation can be step-based (using **evaluationSteps**) or overall per question; the exact scoring logic is defined in **do_evaluation**.
- **record_id** in the response is the `_id` of the stored answer-paper record when evaluation is stored, not the question paper id.
