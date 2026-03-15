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

The agent uses tools to extract question metadata and build a structured schema.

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

1. Agent validates the request using guardrails.

2. Agent calls tool:

   **extract_question_metadata**

3. Tool processes answer key first.

4. If answer key contains complete data:

   - Skip question paper processing.

5. If answer key does not contain all information:

   - Process question paper.

6. Extracted data from both PDFs is merged.

7. Agent analyzes the tool response.

8. If required information is missing:

   - Agent asks the user for missing data.

9. If all information is available:

   - Agent calls second tool:

   **validate_and_ingest_questions**

10. Final structured schema is stored.

---

# Utils Layer

File:
`utils/gemini_ocr.py`

Gemini OCR must be implemented in utils and not as an agent tool.

Functions:

**extract_text_from_pdf(pdf_file) -> str**

- Receives PDF
- Returns extracted raw text

**process_pdf_with_prompt(prompt, pdf_file) -> str**

- Sends prompt + PDF to Gemini
- Returns structured response

These utilities are used internally by tools.

---

# Agent Tools

## Tool 1

**extract_question_metadata**

Inputs:

- question_paper_pdf
- answer_key_pdf
- rubric
- exam_details
- additional_context

Processing steps:

1. Process answer_key_pdf first using Gemini OCR utilities.

2. Detect if answer key contains:

   - questions
   - answers
   - sections
   - marks
   - instructions

3. If answer key already contains complete information:

   - Skip question paper processing.

4. Otherwise process question_paper_pdf.

5. Extract:

   - question blocks
   - answers
   - sections
   - marks
   - instructions

6. Merge extracted information.

7. Return structured metadata.

Output:

**structured_question_metadata**

---

## Tool 2

**validate_and_ingest_questions**

Responsibilities:

**Validation:**

- Schema validation
- Question numbering validation
- Section validation
- Marks validation

**Ingestion:**

- Store structured schema in database

Example collection:

**questions_metadata**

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

# Question paper processor – API response shape (strict JSON)

The **result** object is always strict JSON:

```json
{
  "response": "<markup: follow-up question / agent run status etc>",
  "record_id": "",
  "suggestions": []
}
```

- **response** (str): Markup shown to the user – follow-up question, agent run status, or what is missing. All questions go here.
- **record_id** (str): MongoDB record id (UUID) after a successful ingest; `""` when not yet stored.
- **suggestions** (array of str): Clickable options. When the user clicks one, that exact string is sent as their reply. Phrase as **user responses**, e.g. `["Generate the answer keys and rubric by LLM"]`, not as questions. Empty array when no options.

**Missing info flow:**

- If answer key, rubric, or other fields are missing, the agent puts the **question** in **response** and adds **suggestions** like `["Generate the answer keys and rubric by LLM"]`.
- User clicks a suggestion (or types equivalent) → that text is sent to the agent. If it means “generate”, the agent generates missing fields and ingests. If the user provides the info instead, the agent extracts and ingests.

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

- Images are ignored for now but reserved in schema.
- OCR is always applied for consistent parsing.
- Schema is designed for AI-based subjective answer evaluation systems.
