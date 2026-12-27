
from dotenv import load_dotenv

# Load environment variables before importing database and agents.
load_dotenv()

from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import db
from agents import graph


app = FastAPI(
    title="Shramii Voice AI Agent API",
    description=(
        "API for simulated home appliance repair "
        "visit confirmation, rescheduling and cancellation."
    ),
    version="1.0.0"
)


class CallRequest(BaseModel):
    keys: list[Optional[str]] = Field(
        default_factory=list,
        max_length=2,
        description="Customer key presses. None represents no answer."
    )

    speech: str = Field(
        default="",
        max_length=2000,
        description="Customer response in English, Hindi or Hinglish."
    )


class CallResponse(BaseModel):
    customer_id: int
    outcome: str
    details: dict
    replies: list[str]
    decision: str
    reasons: list[str]
    needs_human: bool


@app.get("/")
def root():
    return {
        "application": "Shramii Voice AI Agent",
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/health")
def health():
    try:
        return {
            "status": "healthy",
            "databases": db.health_check()
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database health check failed."
        )


@app.post(
    "/calls/{customer_id}",
    response_model=CallResponse
)
def process_call(customer_id: int, request: CallRequest):

    # Verify that the customer exists.
    customer = db.q(
        "SELECT id FROM customers WHERE id=%s",
        customer_id
    )

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found."
        )

    try:
        call = {
            "keys": request.keys,
            "speech": request.speech
        }

        config = {
            "configurable": {
                "thread_id": f"api-{customer_id}"
            },
            "run_name": f"api-customer-{customer_id}"
        }

        # Execute the existing LangGraph workflow.
        output = graph.invoke(
            {
                "customer_id": customer_id,
                **call
            },
            config
        )

        # Store the interaction in MongoDB.
        db.mongo.calls.insert_one(
            {
                "customer_id": customer_id,
                "source": "fastapi",
                "transcript": {
                    "system": output["replies"],
                    "keys": request.keys,
                    "customer": request.speech
                },
                "extracted": output.get("details", {}),
                "decision": output["decision"],
                "reasons": output["reasons"],
                "needs_human": bool(output["reasons"])
            }
        )

        return {
            "customer_id": customer_id,
            "outcome": output["outcome"],
            "details": output.get("details", {}),
            "replies": output["replies"],
            "decision": output["decision"],
            "reasons": output["reasons"],
            "needs_human": bool(output["reasons"])
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="The voice-agent workflow could not be completed."
        )


@app.get("/calls/{customer_id}/history")
def call_history(customer_id: int):

    customer = db.q(
        "SELECT id FROM customers WHERE id=%s",
        customer_id
    )

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found."
        )

    records = list(
        db.mongo.calls.find(
            {"customer_id": customer_id},
            {"_id": 0}
        ).sort("_id", -1)
    )

    return {
        "customer_id": customer_id,
        "total_calls": len(records),
        "calls": records
    }
