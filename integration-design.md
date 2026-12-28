<img width="1536" height="1024" alt="Shramii Voice AI Integration Design" src="https://github.com/user-attachments/assets/79d47897-0334-4796-9b99-ef9193a76d5f" />
# Integration Design — Shramii Voice AI Agent

## 1. Overview

The system is designed to automate customer appointment confirmation and management for home appliance repair services using a multi-agent AI architecture. It processes simulated customer calls, extracts repair information, manages appointment slots, retrieves FAQs, and escalates unresolved cases to human operators.

## 2. High-Level Architecture

**Customer / Call Simulator → FastAPI Backend → LangGraph Orchestrator**
## Architecture Diagram

![Shramii Voice AI Agent Integration Design](integration-design.png)

The LangGraph workflow coordinates three agents:

- **Calling Agent:** Handles simulated calls, confirmation, cancellation, rescheduling, invalid inputs, no-answer scenarios, and Do Not Call requests.
- **Detail Agent:** Uses an LLM to extract appliance problems, landmarks, and preferred time slots from English, Hindi, and Hinglish responses. Uses RAG to retrieve relevant FAQs and pricing information.
- **Decision Agent:** Checks appointment availability, updates bookings, allocates available slots, and identifies cases requiring human intervention.

**Output:** Appointment confirmation, rescheduling, cancellation, or human escalation.

## 3. API and Integration Layer

The FastAPI backend exposes the following endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /health` | Checks application and database connectivity |
| `POST /calls/{customer_id}` | Initiates a simulated customer-call workflow |
| `GET /calls/{customer_id}/history` | Retrieves stored call history |

For a future telephony integration, a provider such as Twilio or Exotel can initiate outbound calls and send call-status and customer-response webhooks to the backend. The webhook payload would be validated and passed to the LangGraph workflow.

**Current implementation:** Text-based call simulation through FastAPI. External telephony integration is a proposed extension.

## 4. Database Design

- **PostgreSQL:** Stores structured customer records, appointment schedules, technician availability, and booking information.
- **MongoDB:** Stores call transcripts, interaction history, and agent execution results.

The Decision Agent reads appointment availability and updates booking records. Call interactions are logged in MongoDB for tracking and review.

## 5. Failure Handling and Reliability

- No answer: Records the outcome and marks the case for follow-up.
- Invalid keypad input: Allows another attempt before escalation.
- Full appointment slot: Preserves the existing booking and requests human assistance.
- Urgent complaints: Flags the case for priority human intervention.
- Do Not Call: Blocks future simulated calling attempts for that customer.
- LLM or processing failure: Captures the error for debugging and monitoring through LangSmith.
- Database failure: Returns an API error instead of treating the operation as successful.

For production deployment, webhook signature verification, idempotency keys, retry policies, authentication, and persistent job queues should be added.

## 6. Monitoring and Security

LangSmith is used to trace agent executions and investigate successful and failed workflows. Environment variables store API keys and database connection strings; secrets are excluded from source control.

## 7. Future Integration

The system can be extended with Twilio or Exotel for real outbound calls, webhook-based response processing, and a human-agent dashboard for reviewing escalated cases. The current implementation demonstrates the workflow using simulated customer interactions without placing real calls.
