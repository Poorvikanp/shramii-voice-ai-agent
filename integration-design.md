# Shramii Voice AI Agent - Integration Design

**Status key:** Solid paths and the listed FastAPI/database workflow describe the current implementation. Dashed paths and items marked **Proposed** are production integrations, not implemented features.

## Architecture

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart LR
    subgraph Current["Current implementation"]
        Simulator["Customer and call simulator"]
        API["FastAPI integration layer"]
        Graph["LangGraph orchestrator"]
        Calling["Calling Agent"]
        Route["Response routing"]
        Retry["Invalid key retry"]
        Detail["Detail Agent"]
        Decision["Decision Agent"]
        Followup["Pending human follow-up flag"]
        DNC["Stop future calls and record request"]
        PG[("PostgreSQL")]
        Mongo[("MongoDB calls")]
        LangSmith["LangSmith tracing"]
    end
    subgraph Proposed["Proposed production integrations"]
        Platform["Existing Booking Platform"]
        Telephony["Telephony provider"]
        ReviewQueue["Human Review Queue"]
    end

    Simulator -->|"simulated call input"| API
    API -->|"invoke workflow"| Graph
    Graph --> Calling
    Calling --> Route
    Route -->|"confirm or reschedule"| Detail
    Detail --> Decision
    Route -->|"cancel"| Decision
    Route -->|"no answer; skip Detail"| Decision
    Decision -->|"follow-up required"| Followup
    Route -->|"invalid key"| Retry
    Retry -->|"retry Calling Agent"| Calling
    Retry -->|"repeated failure"| Decision
    Route -.->|"proposed DNC bypasses Detail"| DNC
    DNC -.->|"proposed request record"| PG
    Detail -->|"current DNC record update"| PG
    Decision -->|"booking and schedule data"| PG
    API -->|"transcript and decision record"| Mongo
    Graph -->|"execution traces"| LangSmith

    Telephony -.->|"proposed call webhooks"| API
    Platform -.->|"proposed booking webhooks"| API
    API -.->|"proposed visit and slot APIs"| Platform
    Decision -.->|"proposed escalation"| ReviewQueue
    Followup -.->|"proposed production queue"| ReviewQueue
```

**Conditional routing:** Confirm/reschedule goes through Calling → Detail → Decision; cancel goes Calling → Decision. No answer skips Detail and is flagged for follow-up. Invalid keys retry Calling and repeated failures are escalated. The Do Not Call early exit shown dashed is proposed: currently, the Detail Agent detects the request and updates the customer's record. The current workflow records human-follow-up reasons; the separate queue is proposed.

The current system accepts simulated call inputs and uses its own PostgreSQL booking workflow. It is **not connected** to an external booking platform or live telephony service.

## API and Webhook Contract

### Currently implemented FastAPI endpoints

| Method and endpoint | Purpose |
|---|---|
| `GET /health` | Check application database connectivity |
| `POST /calls/{customer_id}` | Run the simulated call workflow |
| `GET /calls/{customer_id}/history` | Retrieve stored call history |

These are the current application endpoints, not the proposed booking-platform contract below.

### Proposed external integration APIs and webhooks

| Direction | API / Webhook | Purpose |
|---|---|---|
| Platform → Us | Webhook `booking.created / updated / cancelled` | Keep visits in sync |
| Telephony → Us | Webhook `call.status / keypress / speech` | Receive customer responses |
| Us → Platform | `GET /visits?date=tomorrow` | Fetch visits to call |
| Us → Platform | `GET /technicians/slots` | Check availability |
| Us → Platform | `PATCH /visits/{id}` | Confirm, cancel or reschedule |

All external APIs, webhooks, and provider connections in this table are **proposed**; the current implementation uses simulated inputs and local database operations.

## Data Stores

| Store | Tables / collection | Purpose and status |
|---|---|---|
| PostgreSQL | `customers`, `visits`, `technicians`, `waiting_list`, `call_responses`, `schedule` | Current structured customer, visit, response, and scheduling data |
| MongoDB collection `calls` | `transcript`, extracted JSON, `decision`, `reasons`, `needs_human` | Current call history and workflow decision record |

The PostgreSQL schema defines `UNIQUE(technician_id, visit_date, slot)` on `schedule` to prevent double booking of technician appointment slots. Retain this constraint when adding the proposed platform integration.

## Human Review and Failure Handling

Urgent complaints, unresolved cases, booking conflicts, and failed processing require human attention. Today the workflow flags cases with reasons / a pending human-follow-up state; it does **not** provide a persistent production review queue. The separate Human Review Queue in the diagram is proposed.

| Failure or risk | Current behavior | Proposed production safeguard |
|---|---|---|
| Duplicate webhooks | No external webhooks are implemented | Detect by idempotency key and ignore duplicates |
| Booking platform unavailable | No external platform connection | Queue updates, retry with exponential backoff, then alert |
| LLM / model failure | Workflow errors are returned by the API and can be traced in LangSmith | Retry, then escalate to the Human Review Queue |
| Invalid or fake webhook | No webhook receiver is implemented | Verify provider signatures before processing |
| Database failure | Health check reports failure; workflow API returns an error | Return an error and never report an unsuccessful booking as confirmed |
| Urgent complaint, unresolved case, booking conflict | Reasons are recorded and cases are flagged for follow-up | Route to a staffed Human Review Queue with urgency and outcome tracking |

LangSmith provides execution tracing in the current implementation. Webhook security, durable queuing, retry/alert policies, live telephony, external booking-platform synchronization, and the production human-review queue remain proposed.
