# Subjective Answer Evaluation

AI agents for processing exam question papers and evaluating student subjective answers. Built with FastAPI and the DeepAgents framework.

## Use case

This repo provides:

1. **Question Processing Agent** (`questions_processor`)  
   - Ingests **question paper PDFs** and **answer key PDFs** (digital or scanned).  
   - Extracts questions, model answers, sections, marks, and step-wise evaluation criteria (rubric).  
   - Merges and validates the data, then stores it in MongoDB in a standardized schema.  
   - Use for: setting up an exam’s question bank and marking scheme before evaluating scripts.

2. **Evaluation Agent** (`evaluator`)  
   - Takes a **student answer PDF**, **question paper ID**, and **student ID**.  
   - Extracts student answers from the PDF, loads the question paper and evaluation steps from MongoDB, runs the evaluation, and stores the result (per-question marks, justification).  
   - Use for: one-shot grading of a student’s script against a stored question paper.

Question data is stored in **questions_metadata**; evaluation results are stored in **answer_papers**. See [docs/questions_processor.md](docs/questions_processor.md) and [docs/evaluation.md](docs/evaluation.md) for schemas and flows.

---

## Clone the repo

```bash
git clone <repository-url>
cd newsubjectiveAi
```

Replace `<repository-url>` with your repo URL (e.g. `https://github.com/your-org/newsubjectiveAi.git`).

---

## Prerequisites

- **Python 3.11+**
- **Poetry** ([install](https://python-poetry.org/docs/#installation)) — recommended; if it is not on your PATH, tests and installs can still use `py -3` / `python` (see **Tests** below).

Optional (for full functionality):

- **MongoDB** – required for storing question papers and evaluation results.
- **Redis** – optional, used for caching.

---

## Install

```bash
poetry install
```

Or use the setup script (installs deps and can create a venv):

```bash
./bin/setup
```

---

## Configuration

1. Copy the example env file:

   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and set at least:

   - **OPENAI_API_KEY** – required for the agents (DeepAgents/LLM).
   - **MONGO_CONNECTION_STRING** – e.g. `mongodb://localhost:27017` if you use MongoDB.

   Redis (REDIS_HOST, REDIS_PORT, etc.) is optional.

---

## Run the app

From the project root:

```bash
poetry run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

On Unix you can use:

```bash
./bin/run
```

Server runs at **http://localhost:8000**.  
- API docs: **http://localhost:8000/docs**  
- Health: **GET http://localhost:8000/health**

---

## Tests

From the project root, run **`bin/test.py`** (single entry point; works on Windows, macOS, and Linux):

```bash
py bin/test.py
```

Or: `python3 bin/test.py` / `python bin/test.py`.

- With **no arguments**, the script prompts for a scope.
- With an argument, it runs non-interactively, e.g. `py bin/test.py 1`, `py bin/test.py both`, `py bin/test.py 4`.

| Choice | Scope |
|--------|--------|
| **1** | Questions processor agent only (`pytest -m questions_processor`) |
| **2** | Evaluator agent only (`pytest -m evaluator`) |
| **3** | Both agents |
| **4** | Full suite (all tests, including health and optional live API/DB checks) |

Pytest is invoked via **`poetry run pytest`** when `poetry` is on your PATH; otherwise **`py -3 -m pytest`** or **`python -m pytest`**. Without Poetry, install the project and dev tools first, for example:

```bash
py -3 -m pip install -e .
py -3 -m pip install pytest httpx pytest-mock
```

Sample exam PDFs for local checks live under **`tests/fixtures/sslc_subjective/`** (see `tests/test_tools_questions_processor.py`).

---

## API overview

- **POST /invoke** – Run an agent.  
  Body: `agent_type` (`"questions_processor"` or `"evaluator"`), `user_prompt`, `user_id`, `session_id`.  
  Returns agent result (e.g. `response`, `record_id`, `suggestions`) and metadata.

- **GET /health** – Health check.

- **DELETE /cache** – Clear Redis cache (if enabled).

For detailed request/response shapes and agent behaviour, see [docs/questions_processor.md](docs/questions_processor.md) and [docs/evaluation.md](docs/evaluation.md).
