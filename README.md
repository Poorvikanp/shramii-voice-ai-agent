
# Shramii Voice AI Agent

A simulated multilingual voice AI agent for home appliance repair-visit confirmation, cancellation, rescheduling and technician allocation.

The application uses LangGraph and LangChain to process customer responses in English, Hindi and Hinglish. It combines structured extraction, FAQ retrieval, scheduling decisions and human escalation.

## Features

- Simulated calling workflow with two attempts for invalid or unanswered keys.
- Customer confirmation, cancellation and rescheduling.
- Hindi, English and Hinglish detail extraction.
- Urgent safety detection and do-not-call handling.
- BM25-based FAQ retrieval with LLM-grounded answers.
- Technician scheduling and waiting-list allocation.
- Human escalation for uncertain or urgent cases.
- PostgreSQL for structured scheduling data.
- MongoDB for transcripts and agent decision logs.
- FastAPI endpoints for workflow integration.
- LangSmith tracing for successful and failed executions.

## Architecture

```mermaid
flowchart TD
    A[Customer] --> B[Calling Agent]
    B --> C{Call outcome}
    C -->|Confirm or reschedule| D[Detail Agent]
    C -->|Cancel or no answer| E[Decision Agent]
    D --> F[BM25 FAQ Retrieval]
    F --> G[LLM Response]
    G --> E
    E --> H{Needs human review?}
    H -->|Yes| I[Human Handoff]
    H -->|No| J[Completed]
    I --> K[Pending Human Review]
    E --> L[(PostgreSQL)]
    D --> M[(MongoDB)]
    B --> N[LangSmith Tracing]
    D --> N
    E --> N
```

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| Agent orchestration | LangGraph |
| LLM integration | LangChain |
| Language model | Google Gemini |
| Retrieval | BM25 |
| API | FastAPI |
| API server | Uvicorn |
| Relational database | PostgreSQL |
| Document database | MongoDB |
| Observability | LangSmith |
| Validation | Pydantic |

## Project Structure

```text
voice-repair-agent/
├── agents.py
├── api.py
├── data.py
├── db.py
├── schema.sql
├── run.py
├── samples.jsonl
├── results.md
├── requirements.txt
├── docker-compose.yml
├── .env.example
└── README.md
```

## Setup

### 1. Clone the repository

```bash
git clone <your-github-repository-url>
cd voice-repair-agent
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create `.env` from `.env.example`.

Configure:

```env
MODEL=google_genai:<model-name>
GOOGLE_API_KEY=<your-google-api-key>
GROQ_API_KEY=<your-groq-api-key>

LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<your-langsmith-api-key>
LANGSMITH_PROJECT=voice-repair-agent

PG_URL=postgresql://<user>:<password>@localhost:5432/shramii_voice_agent
MONGO_URL=<your-mongodb-connection-uri>
```

Never commit `.env` or API keys.

### 5. Start databases

```bash
docker compose up -d
```

Ensure PostgreSQL and MongoDB are accessible using the configured connection strings.

### 6. Run the simulation

```bash
python run.py
```

The simulation processes ten customer scenarios, records call information and generates `results.md`.

### 7. Start the API

```bash
uvicorn api:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Database health |
| POST | `/calls/{customer_id}` | Process a customer call |
| GET | `/calls/{customer_id}/history` | Retrieve call history |

Example request:

```json
{
  "keys": ["1"],
  "speech": "AC not cooling, near SBI ATM, morning 9 to 11"
}
```

## Database Design

### PostgreSQL

Stores structured operational information:

- Customers
- Technicians
- Visits
- Waiting list
- Call responses
- Technician schedule

Unique database constraints prevent double booking of a technician's time slot.

### MongoDB

Stores flexible call records:

- Customer transcript
- Pressed keys
- Extracted structured details
- Agent decision
- Escalation reasons

## RAG Design

The FAQ knowledge base contains information about:

- Technician visit charges
- Service warranty
- Payment methods
- Available visit timings
- Cancellation
- Selected service prices

BM25 retrieves relevant FAQ entries. The LLM generates answers using retrieved context and refuses to invent unavailable repair prices.

## Human Escalation

The workflow flags cases requiring human review, including:

- No answer after two attempts
- Unclear customer availability
- Ambiguous time preferences
- Fully booked requested slots
- Urgent appliance safety concerns
- Unanswered questions
- Do-not-call requests

The current implementation records a pending human-review state. It does not implement a persistent human approval queue.

## LangSmith Observability

Tracing is enabled using:

```env
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<your-key>
LANGSMITH_PROJECT=voice-repair-agent
```

The project includes successful and controlled failed execution traces.

A controlled failure can be tested in Windows PowerShell:

```powershell
$env:FORCE_FAIL = "1"
python -c "from dotenv import load_dotenv; load_dotenv(); from agents import graph; graph.invoke({'customer_id': 10, 'keys': ['1'], 'speech': 'Machine ghoom nahi rahi'}, {'run_name': 'forced-failure-customer-10'})"
Remove-Item Env:FORCE_FAIL
```

The expected simulated RuntimeError demonstrates failure tracing.

## Failure Handling

| Scenario | Handling |
|---|---|
| No answer | Two attempts, then escalation |
| Invalid key | Retry prompt |
| Missing details | Human review |
| Requested slot full | Retain original slot and escalate |
| Safety concern | Urgent human assistance |
| Unknown repair price | Refuse to invent an answer |
| Database unavailable | API health check reports failure |
| Model failure | Error is captured in LangSmith |

## Test Results

The simulation includes ten customers covering confirmation, invalid keys, no answer, unavailability, vague rescheduling, full slots, urgent safety concerns, cost questions, do-not-call requests, cancellation and Hinglish input.

See `results.md` for generated results.

The project also includes ten structured JSONL examples in `samples.jsonl`.

## Limitations

- Voice calls are simulated using text and keypad inputs; no live telephony provider is connected.
- Human escalation is recorded as a pending state, not a persistent approval workflow.
- The FAQ knowledge base contains a limited set of service information.
- The API currently processes calls synchronously.

## Future Improvements

- Integrate Twilio or Exotel for real voice calls.
- Add speech-to-text and text-to-speech.
- Build a persistent human-review dashboard.
- Add webhook authentication and idempotency.
- Improve retrieval with embeddings and reranking.
- Add automated integration tests and monitoring.
