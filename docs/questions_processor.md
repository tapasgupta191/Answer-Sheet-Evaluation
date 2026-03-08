# Question Processing Agent

## Overview
The Question Processing Agent extracts structured question data from exam documents.
It processes **question paper PDFs, answer key PDFs, rubric text, and exam metadata** to generate a standardized schema used for **evaluation and grading systems**.

The system supports:
- Digital PDFs
- Scanned PDFs

OCR is always applied to ensure consistent text extraction.

The system is implemented using the **DeepAgents framework**, where the agent uses tools to parse documents and construct structured question data.

The system must handle cases where:
- Only **question paper** is provided
- Only **answer key** is provided
- Both are provided
- Question paper contains answers
- Answer key contains questions

The agent must merge and normalize all information into a single structured schema.

---

# Inputs

### 1. Question Paper PDF
May contain:
- Questions
- Answers (sometimes)
- Sections and instructions

### 2. Answer Key PDF
May contain:
- Answers only
- Questions + answers
- Step solutions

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

### 5. Additional Context
Optional text instructions that help interpret the paper.

Example:

```
Section A contains MCQs.
Section B contains short answer questions.
```

---

# Processing Flow

1. **OCR Processing**
   - Extract text from all PDFs.

2. **Document Parsing**
   - Detect sections and question numbering.

3. **Question Extraction**
   - Extract question statements and normalize numbering.

4. **Answer Extraction**
   - Extract answers from answer key or question paper.

5. **Question Matching**
   - Merge questions and answers using question numbers or similarity.

6. **Question Type Detection**
   - Identify type (mcq, short answer, etc.).

7. **Rubric Parsing**
   - Convert rubric text into step-level evaluation rules.

8. **Schema Builder**
   - Generate final structured JSON.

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

A **single normalized schema** is generated for the exam.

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

Field naming follows:
- **camelCase**
- **Mongo-friendly naming**
- **minimal redundancy**

---

# Agent Tools

The DeepAgents workflow uses the following tools.

### OCR Tool
Extracts text from PDFs.

Input:
```
pdfPath
```

Output:
```
ocrText
```

---

### Document Parser
Detects question blocks and numbering.

Input:
```
ocrText
```

Output:
```
structuredBlocks
```

---

### Question Extractor
Extracts question statements.

Output:
```
[
 {questionNumber, questionText}
]
```

---

### Answer Extractor
Extracts answers from question paper or answer key.

Output:
```
{questionNumber: answer}
```

---

### Question Type Classifier
Determines the question type.

Input:
```
questionText
```

Output:
```
questionType
```

---

### Rubric Parser
Converts rubric text into evaluation steps.

Output:
```
evaluationSteps
```

---

### Schema Builder
Combines extracted data into the final schema.

Input:
```
examDetails
questions
answers
rubric
```

Output:
```
finalSchema
```

---

# Special Handling

**Only question paper provided**
- Extract questions and detect answers if present.

**Only answer key provided**
- Extract both questions and answers if available.

**Both provided**
- Merge using question number matching.

**Multi-page questions**
- Merge text across pages.

**OCR noise normalization**

Example:

```
Q l → Q1
```

---

# Notes

- Images are ignored for now but reserved in schema.
- OCR is always applied for consistent parsing.
- Schema is designed for **AI-based subjective answer evaluation systems**.
