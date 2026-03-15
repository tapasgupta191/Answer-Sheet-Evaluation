# Question Processing Agent

## Overview
The Question Processing Agent extracts structured question data from exam documents.

It processes:

- Question Paper PDFs
- Answer Key PDFs
- Rubric text
- Exam metadata
- Additional context

The system generates a **standardized schema** used for evaluation and grading systems.

Supported documents:
- Digital PDFs
- Scanned PDFs

OCR is always applied to ensure consistent text extraction.

The system is implemented using the **DeepAgents framework**.

The agent uses **3 tools** (each in its own file) to extract question metadata, validate and ingest, and load record data for follow-ups.

The system must handle cases where:

- Only question paper is provided
- Only answer key is provided
- Both are provided
- Question paper contains answers
- Answer key contains questions

The agent merges and normalizes all information into a single structured schema.

---

# Inputs

### 1. Question Paper PDF

May contain:
- Questions
- Answers (sometimes)
- Sections
- Instructions

---

### 2. Answer Key PDF

May contain:
- Answers only
- Questions + answers
- Step solutions

---

### 3. Rubric (Text)

Defines evaluation rules and step-level mark allocation.

Example:

```
Each question carries 5 marks.

Step allocation:
1 mark – formula
2 marks – substitution
2 marks – final answer
```

---

### 4. Exam Details (Object)

Example:

```json
{
  "examId": "uuid",
  "class": "10",
  "subject": "Mathematics",
  "examType": "midterm",
  "totalMarks": 80,
  "durationMinutes": 180,
  "language": "en"
}
```

---

### 5. Additional Context

Optional text instructions that help interpret the paper.

Example:

```
Section A contains MCQs.
Section B contains short answer questions.
```

---

# Processing Flow

1. **New request**: Agent calls **extract_question_metadata** (processes answer key first, then question paper if needed, merges and returns structured_question_metadata).

2. **Follow-up and need questions data**: Agent calls **get_question_paper_record(record_id)** to load the current stored record, then acts on the user’s request (e.g. update and re-ingest, or generate missing fields and ingest).

3. **When information is missing** (e.g. no answer key or rubric): Agent puts the question in **response** and adds **suggestions** (e.g. `["Generate the answer keys and rubric by LLM"]`). User can select or type; agent acts on the user prompt. No ingest until user responds.

4. **When user confirms generation** (e.g. sends a suggestion like “Generate the answer keys and rubric by LLM”): Agent generates missing fields by its own capability, then calls **validate_and_ingest_questions** with complete data.

5. **When user provides the missing info**: Agent extracts and uses it, then calls **validate_and_ingest_questions**.

6. **When validate_and_ingest_questions returns success: false**: Agent reads the **errors** array, corrects the payload, and calls the tool again.

7. Final structured schema is stored in **questions_metadata** (record_id returned in response).

---

# Utils Layer

**File:** `src/utils/gemini_ocr.py`

Gemini OCR is in utils and is not an agent tool. Used internally by the extract tool.

- **extract_text_from_pdf(pdf_file) -> str** – Receives PDF; returns extracted raw text.
- **process_pdf_with_prompt(prompt, pdf_file) -> str** – Sends prompt + PDF to Gemini; returns structured response.

**Helper (not an agent tool):** `src/tools/merge_questions.py` – **merge_questions()** merges two question lists by question number. Used by **extract_question_metadata** to combine question paper and answer key results.

---

# Agent Tools (3 tools, each in its own file)

| Tool | File | Purpose |
|------|------|---------|
| extract_question_metadata | `src/tools/extract_question_metadata.py` | Extract and merge from PDFs |
| validate_and_ingest_questions | `src/tools/validate_and_ingest_questions.py` | Validate schema and store in DB |
| get_question_paper_record | `src/tools/get_question_paper_record.py` | Fetch record by record_id for follow-up context |

---

## Tool 1: extract_question_metadata

**File:** `src/tools/extract_question_metadata.py`

Extracts and merges question metadata from question paper and/or answer key PDFs. Uses `src/utils/gemini_ocr` and `src/tools/merge_questions`.

**Inputs (all optional):**

- question_paper_pdf (str)
- answer_key_pdf (str)
- rubric (str)
- exam_details (dict)
- additional_context (str)

**Processing:**

1. Process answer_key_pdf first (Gemini OCR).
2. If answer key has complete information, skip question paper; otherwise process question_paper_pdf.
3. Merge by question number; return structured_question_metadata.

**Output:** structured_question_metadata (exam-level fields + questions array). May include **answerKeyOrRubricMissing**: true when no rubric and no answers were found.

---

## Tool 2: validate_and_ingest_questions

**File:** `src/tools/validate_and_ingest_questions.py`

Validates the schema and stores the document in the database.

**Input:** structured_question_metadata (dict)

**Validation:** Schema, question numbering, types (e.g. questionNumber, maxMarks, evaluationSteps). Returns actionable **errors** array on failure.

**Ingestion:** Store in MongoDB collection **questions_metadata** with **\_id** = UUID string (record_id).

**Output:** On success: `{ "success": true, "message": "...", "questionPaperRecordId": "<uuid>" }`. On failure: `{ "success": false, "message": "...", "errors": ["...", ...] }`. Agent must correct payload from **errors** and call the tool again.

---

## Tool 3: get_question_paper_record

**File:** `src/tools/get_question_paper_record.py`

Fetches a question paper record by record_id for **follow-up context**. Call when you receive a follow-up and need the questions data (e.g. to answer, modify, add rubric, or re-ingest).

**Input:** record_id (str) – from the previous response in the conversation.

**Output:** On success: `{ "success": true, "data": { ... full document ... } }`. On failure: `{ "success": false, "message": "...", "errors": [...] }`.

---

# Question Types

Supported types:

```
mcq
trueFalse
shortAnswer
longAnswer
numerical
fillBlank
multiPart
```

Example:

```
1(a)
1(b)
```

Stored as:

```
1a
1b
```

---

# Output Schema

A single normalized schema is generated for the exam.

```json
{
  "examId": "uuid",
  "class": "10",
  "subject": "Mathematics",
  "examType": "midterm",
  "totalMarks": 80,
  "durationMinutes": 180,
  "rubric": "",
  "additionalContext": "",
  "language": "en",
  "questions": [
    {
      "questionNumber": "1",
      "questionText": "Solve 2x + 3 = 11",
      "questionType": "shortAnswer",
      "answer": "x = 4",
      "maxMarks": 5,
      "evaluationSteps": [
        {
          "stepId": 1,
          "description": "Rearrange equation",
          "marks": 2
        },
        {
          "stepId": 2,
          "description": "Solve for x",
          "marks": 3
        }
      ],
      "supportedImages": []
    }
  ]
}
```

Naming rules:

- camelCase
- Mongo-friendly naming
- minimal redundancy

---

# Agent response (question paper processor)

**POST /invoke** with `agent_type: "questions_processor"` returns the following. The agent always returns strict JSON in **result**; the API wraps it with **metadata**.

## Full API response shape

```json
{
  "result": {
    "response": "<markup: follow-up question / agent run status / what is missing>",
    "record_id": "",
    "suggestions": []
  },
  "metadata": {
    "session_id": "",
    "execution_id": "",
    "agent_type": "questions_processor",
    "user_id": "",
    "tools_called": [],
    "message_count": 0,
    "conversation_turns": 0
  }
}
```

## result (strict JSON)

| Field | Type | Description |
|-------|------|-------------|
| **response** | string | Markup shown to the user: follow-up question, agent run status, or what is missing. All questions go here. |
| **record_id** | string | MongoDB record id (UUID) after a successful ingest; `""` when not yet stored. |
| **suggestions** | array of strings | Clickable options for UX. When the user selects one, that exact string is sent as their next message. Phrase as user responses, e.g. `["Generate the answer keys and rubric by LLM"]`. Empty array when no options. |

## metadata

| Field | Type | Description |
|-------|------|-------------|
| session_id | string | Conversation session id. |
| execution_id | string | This execution id. |
| agent_type | string | `"questions_processor"`. |
| user_id | string | Present when provided in the request. |
| tools_called | array | List of { name, args } for tools invoked this turn. |
| message_count | number | Number of messages in the turn. |
| conversation_turns | number | Total user+assistant pairs in the session. |

## Example responses

**After successful ingest:**

```json
{
  "result": {
    "response": "Question paper stored successfully.",
    "record_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "suggestions": []
  },
  "metadata": { "session_id": "...", "execution_id": "...", "agent_type": "questions_processor", "user_id": "user-123", "tools_called": [...], "message_count": 5, "conversation_turns": 2 }
}
```

**When info is missing (agent asking user):**

```json
{
  "result": {
    "response": "Answer key and rubric are missing. What would you like to do?",
    "record_id": "",
    "suggestions": ["Generate the answer keys and rubric by LLM"]
  },
  "metadata": { ... }
}
```

**Missing info flow:**

- If answer key, rubric, or other fields are missing, the agent puts the **question** in **response** and adds **suggestions** like `["Generate the answer keys and rubric by LLM"]`.
- User selects a suggestion or types their own → that text is sent as the next user_prompt. If it means “generate”, the agent generates missing fields and ingests. If the user provides the info, the agent extracts and ingests.

---

# Session Management

Each execution must be stored.

Database:
MongoDB

On each agent call:

- **user_id** and **session_id** are required (mandatory).
- Fetch the **latest 1 session** (not 3) for agent context; current session is excluded to avoid duplication.
- user_id is stored on the session document and passed to the agent in context; response metadata includes user_id.
- Session context (conversation history) is stored with each execution and loaded as the latest session state.

---

# API Endpoint

**POST /invoke**

Single endpoint for all agents. Use **agent_type** to select which agent runs; inputs are the same for all.

**AgentType enum:**

- **questions_processor** – Question paper processor (extract and store question metadata).
- **evaluator** – Student answer evaluator. See [Evaluation Agent](evaluation.md) for inputs, tools, and response format.

**JSON body:**

- **agent_type** (str, **required**) – One of: `"questions_processor"`, `"evaluator"`.
- **user_prompt** (str, **required**) – All inputs and instructions, or follow-up message.
- **user_id** (str, **required**) – Stored on the session and used by the agent.
- **session_id** (str, **required**) – Conversation continuity; same value for follow-ups.

---

# Special Handling

**Only question paper provided**

- Extract questions
- Detect answers if present

**Only answer key provided**

- Extract answers
- Extract questions if available

**Both provided**

- Merge using question number matching

**Multi-page questions**

- Merge text across pages

**OCR noise normalization**

Example:

```
Q l → Q1
```

---

# Notes

- The question processor uses **3 agent tools**, each in a separate file under `src/tools/`. OCR is in `src/utils/gemini_ocr.py`; merge logic is in `src/tools/merge_questions.py` (helper only, not an agent tool).
- Images are ignored for now but reserved in schema.
- OCR is always applied for consistent parsing.
- Schema is designed for AI-based subjective answer evaluation systems.
- On validation or ingest failure, the tool returns an **errors** array; the agent corrects the payload and calls the tool again.
