# Shramii Voice AI Agent - Integration Design

**Status:** Solid paths are implemented. Dashed paths and items labeled Proposed are future integrations.

## Architecture and conditional routing

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart LR
    subgraph Current["Current implementation"]
        Run["run.py simulation"]
        API["FastAPI Integration Layer"]
        Graph["LangGraph"]
        Calling["Calling Agent - retries invalid keys internally"]
        Detail["Detail Agent"]
        Decision["Decision Agent"]
        Handoff["Human handoff - sets follow-up flag"]
        PG[("PostgreSQL")]
        Mongo[("MongoDB calls")]
        Trace["LangSmith"]
    end
    subgraph Proposed["Proposed production integrations"]
        Platform["Existing Booking Platform"]
        Telephony["Telephony provider"]
        Queue["Human Review Queue"]
        DNC["Early Do Not Call stop and record"]
    end

    Run -->|"direct graph invocation; bypasses FastAPI"| Graph
    API -->|"current call API"| Graph
    Graph --> Calling
    Calling -->|"confirm or reschedule"| Detail
    Detail --> Decision
    Calling -->|"cancel"| Decision
    Calling -->|"no answer; skip Detail"| Decision
    Calling -->|"invalid key after internal retries"| Decision
    Decision -->|"reasons present"| Handoff
    Decision -->|"booking and schedule"| PG
    Detail -->|"current Do Not Call record"| PG
    Run -->|"call history"| Mongo
    API -->|"call history"| Mongo
    Graph -->|"traces"| Trace

    Platform -.->|"proposed booking webhooks"| API
    API -.->|"proposed visit and slot APIs"| Platform
    Telephony -.->|"proposed call webhooks"| API
    API -.->|"proposed early DNC check"| DNC
    DNC -.->|"record request"| PG
    Decision -.->|"proposed escalation"| Queue
```

**Current:** `run.py` invokes the graph directly, bypassing FastAPI. The API separately exposes `GET /health`, `POST /calls/{customer_id}`, and `GET /calls/{customer_id}/history`. The three workflow agents are Calling, Detail, and Decision; invalid-key retries are internal Calling Agent logic, and outcome routing uses LangGraph conditional edges. The Detail Agent currently detects Do Not Call speech and updates the customer record. Human handoff sets a follow-up flag; it does not create a live queue or use `interrupt()`.

**Proposed:** The Existing Booking Platform integration, live telephony, early Do Not Call route, and separate Human Review Queue are not implemented. The production queue should receive urgent complaints, unresolved cases, booking conflicts, and processing failures.

## Proposed platform APIs and webhooks

| Direction | API / Webhook | Purpose |
|---|---|---|
| Platform → Us | Webhook `booking.created / updated / cancelled` | Keep visits in sync |
| Telephony → Us | Webhook `call.status / keypress / speech` | Receive customer responses |
| Us → Platform | `GET /visits?date=tomorrow` | Fetch visits to call |
| Us → Platform | `GET /technicians/slots` | Check availability |
| Us → Platform | `PATCH /visits/{id}` | Confirm, cancel or reschedule |

All listed platform and telephony interfaces are proposed. The current system uses simulated call inputs and its own PostgreSQL booking workflow.

## Data and production safeguards

| Store | Current data |
|---|---|
| PostgreSQL | `customers`, `visits`, `technicians`, `waiting_list`, `call_responses`, `schedule` |
| MongoDB collection `calls` | `transcript`, extracted JSON, `decision`, `reasons`, `needs_human` |

`UNIQUE(technician_id, visit_date, slot)` on `schedule` prevents double-booking technician slots.

| Risk | Current handling | Proposed production safeguard |
|---|---|---|
| Duplicate or invalid webhooks | No external webhook receiver | Idempotency keys; verify provider signatures |
| Booking platform unavailable | No external platform connection | Queue updates, retry with exponential backoff, then alert |
| LLM/model failure | API returns an error; LangSmith traces executions | Retry, then escalate to human review |
| Database failure | Health check reports failure; workflow returns an error | Do not report a failed booking as confirmed |
| Urgent, unresolved, conflict, or failed processing | Workflow records reasons and sets a follow-up flag | Route to a staffed Human Review Queue |

LangSmith tracing and local database operations are current. External synchronization, webhook security, durable retries/alerts, live telephony, and the production human-review queue remain proposed.
