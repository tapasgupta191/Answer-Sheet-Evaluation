# Evaluation Agent

## Overview

The Evaluation Agent scores student answer scripts against a stored question paper and its evaluation steps.

It processes:

- **Answer PDF** – student script (digital or scanned)
- **Question Paper ID** – reference to the stored question paper in MongoDB

The system uses the same **response shape** as the Question Processing Agent, with **answer_paper_id** in place of **record_id**.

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

# Processing Flow

1. **Validate the request**  
   Ensure both **answer PDF** (path) and **question paper id** are provided.

2. **Call Tool 1: answer_pdf_processor**  
   - Input: path to the answer PDF.  
   - Processing: extract text (OCR), parse into a schema similar to the question schema (e.g. questionNumber → student answer text, optional step-wise breakdown).  
   - Output: **structured_answer_data** (e.g. list of `{ questionNumber, answerText, steps? }` or equivalent).

3. **Call Tool 2: get_questions_and_evaluation_steps**  
   - Input: **question_paper_id**.  
   - Processing: fetch the document from **questions_metadata** by `_id`.  
   - Output: questions array with **evaluationSteps** (and model answers, maxMarks, etc.).

4. **Call Tool 3: do_evaluation**  
   - Input: **structured_answer_data** (from Tool 1) and **questions + evaluation steps** (from Tool 2).  
   - Processing: compare student answers to model answers and step criteria; assign marks per question and per step where applicable.  
   - Output: evaluation result (e.g. total marks, per-question marks, optional step-wise breakdown).

5. **Persist and respond**  
   - Store the evaluation result (e.g. in an **evaluations** or **answer_papers** collection) and get the stored document id (**answer_paper_id**).  
   - Return the **same response format** as the question processor, with **answer_paper_id** instead of **record_id**.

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

- **structured_answer_data**: object/list suitable for evaluation (e.g. `{ "answers": [ { "questionNumber": "1", "answerText": "..." }, ... ] }`).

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

- **structured_answer_data**: from Tool 1 (student answers by question number).
- **questions_with_evaluation_steps**: from Tool 2 (questions, model answers, evaluationSteps, maxMarks).

**Processing:**

1. Match each student answer to the corresponding question by `questionNumber`.
2. For each question, compare student answer to model answer and/or step criteria.
3. Apply **evaluationSteps** (step-wise marks) where applicable.
4. Compute per-question marks and total marks.
5. Optionally store the result and return the new document id (**answer_paper_id**).

**Output:**

- Evaluation result (e.g. totalMarks, perQuestionMarks, step-wise details) and **answer_paper_id** after storage.

---

# Response Format (strict JSON)

Same shape as the Question Paper Processor; only the id field name changes.

```json
{
  "response": "<markup: status / errors / summary for the user>",
  "answer_paper_id": "",
  "suggestions": []
}
```

- **response** (str): Message to the user – evaluation status, errors, or what is missing. All text goes here.
- **answer_paper_id** (str): ID of the stored answer paper / evaluation record after a successful run; `""` when nothing has been stored yet.
- **suggestions** (array of str): Clickable options; when the user clicks one, that exact string is sent as their reply. Phrase as **user responses**. Use `[]` when there are no options.

---

# Session Management

Same as Question Processor:

- **user_id** and **session_id** are required on each agent call.
- Use the latest 1 session (current session excluded) for context.
- Session context and response metadata follow the same rules.

---

# API Endpoint

**POST /invoke**

- **agent_type**: `"evaluator"` for this flow.
- **user_prompt**: Must convey (or reference) **answer PDF path** and **question paper id**; same pattern as other agents.
- **user_id**, **session_id**: Required.

---

# Notes

- Answer PDF processor should reuse the same OCR utilities as the question processor (`utils/gemini_ocr`) and produce a schema that aligns with question numbering (e.g. 1a, 1b) for matching.
- Evaluation can be step-based (using **evaluationSteps**) or overall per question; the exact scoring logic is defined in **do_evaluation**.
- **answer_paper_id** is the id of the stored evaluation/answer-paper record, not the question paper id.
