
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
    Run["run.py simulation"] -->|"direct graph invocation"| Graph["LangGraph"]
    API["FastAPI"] -->|"API request"| Graph
    Graph --> Calling["Calling Agent - internal invalid-key retries"]
    Calling -->|"confirm or reschedule"| Detail["Detail Agent - extraction and FAQ"]
    Calling -->|"cancel, no answer or repeated invalid key"| Decision["Decision Agent"]
    Detail --> Decision
    Decision -->|"booking and schedule updates"| PG[("PostgreSQL")]
    Detail -->|"do-not-call update"| PG
    Run -->|"stores call record"| Mongo[("MongoDB calls")]
    API -->|"stores call record"| Mongo
    Decision -->|"reasons require follow-up"| Human["Human handoff - sets a flag"]
    Graph --> LangSmith["LangSmith tracing"]
    Platform["Existing Booking Platform"]
    Platform -.->|"proposed APIs and webhooks"| API
    API -.->|"proposed APIs and webhooks"| Platform
```

The response-specific paths are LangGraph conditional edges. `run.py` invokes the graph directly and bypasses FastAPI; the API is a separate entry point. Human handoff currently sets a follow-up flag only: there is no live review queue or LangGraph interrupt. The booking-platform connection is proposed and is not implemented.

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
shramii-voice-ai-agent/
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
git clone https://github.com/Poorvikanp/shramii-voice-ai-agent.git
cd shramii-voice-ai-agent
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

Create `.env` from `.env.example` and add any required model-provider credentials there. Keep `.env` private; do not add keys to source files or commit them.

PowerShell:

```powershell
Copy-Item .env.example .env
```

Bash:

```bash
cp .env.example .env
```

The example's PostgreSQL URL matches the Compose service's local `postgres` user and database. Update it only if you change the Compose configuration.

### 5. Start databases

```bash
docker compose up -d
```

#### Initialize PostgreSQL

Run this once for a new database, from the project root.

PowerShell:

```powershell
Get-Content schema.sql | docker compose exec -T postgres psql -U postgres -d postgres
```

Bash:

```bash
docker compose exec -T postgres psql -U postgres -d postgres < schema.sql
```

**Use carefully:** `schema.sql` drops and recreates the project tables. Re-running this command resets PostgreSQL table data. The service name, database, and user above match `docker-compose.yml` and `.env.example`.

Ensure PostgreSQL and MongoDB are accessible using the configured connection strings.

### 6. Run the simulation

```bash
python run.py
```

The simulation processes ten customer scenarios, records call information, and writes the eight designated cases to `results.md`. This report comes from the simulation; it is not a pytest test suite.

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

The current implementation sets a human-follow-up flag and records reasons. It does not implement a live review queue or a LangGraph interrupt.

## LangSmith Observability

Tracing is enabled using:

```env
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<your-key>
LANGSMITH_PROJECT=voice-repair-agent
```

When tracing is enabled, LangSmith captures graph executions, including the controlled failure below.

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

The ten simulation scenarios cover confirmation, invalid keys, no answer, unavailability, vague rescheduling, full slots, urgent safety concerns, cost questions, do-not-call requests, cancellation, and Hinglish input. The generated report includes the eight cases listed in `data.py`.

See `results.md` for generated results.

The project also includes ten structured JSONL examples in `samples.jsonl`.

## Limitations

- Voice calls are simulated using text and keypad inputs; no live telephony provider is connected.
- No external booking platform is connected; booking operations use the local PostgreSQL workflow.
- Human escalation is a follow-up flag, not a live queue or interrupt.
- The FAQ knowledge base contains a limited set of service information.
- The API currently processes calls synchronously.
- In follow-up cases, the "not confirmed" message replaces an earlier reply, so the transcript order is not chronological.
- A successful slot change does not yet tell the customer the new time.

## Future Improvements

- Integrate Twilio or Exotel for real voice calls.
- Integrate an external booking platform through authenticated APIs and webhooks.
- Add speech-to-text and text-to-speech.
- Build a persistent human-review dashboard.
- Add webhook authentication and idempotency.
- Improve retrieval with embeddings and reranking.
- Add automated integration tests and monitoring.
