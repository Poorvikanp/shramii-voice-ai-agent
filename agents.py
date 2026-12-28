
import os
import re
from typing import Literal, Optional, TypedDict

from pydantic import BaseModel, Field
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.retrievers import BM25Retriever
from langgraph.graph import StateGraph, START, END

import db
from data import FAQ, SLOTS, TOMORROW


# ==================================================
# 1. LLM CONFIGURATION
# ==================================================

llm = init_chat_model(os.environ["MODEL"])

retriever = BM25Retriever.from_texts(
    FAQ,
    preprocess_func=lambda text: re.findall(
        r"\w+", text.lower()
    ),
    k=3
)


# ==================================================
# 2. STRUCTURED OUTPUT MODELS
# ==================================================

class Details(BaseModel):

    problem: Optional[str] = None
    landmark: Optional[str] = None

    slot: Optional[
        Literal["09-11", "11-13", "14-16", "16-18"]
    ] = None

    slot_is_vague: bool = False
    other_day: bool = False
    will_not_be_home: bool = False

    urgent: bool = Field(
        False,
        description=(
            "Safety risk: burning, smoke, sparks, "
            "electric shock or gas leak"
        )
    )

    do_not_call: bool = False

    question_english: Optional[str] = None


class Answer(BaseModel):
    answerable: bool
    answer: str


# ==================================================
# 3. LANGCHAIN PROMPTS
# ==================================================

extract = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        Extract details from a Hindi, English or Hinglish
        reply about a home appliance repair visit.

        Never guess. Use null when information is missing.

        Valid slots:
        09-11, 11-13, 14-16, 16-18.

        Detect:
        - Appliance problem
        - Nearby landmark
        - Preferred time slot
        - Vague time preference
        - Different-day request
        - Customer unavailable at home
        - Urgent safety concerns
        - Do-not-call requests
        - Questions about repair services
        """
    ),
    ("human", "{speech}")
]) | llm.with_structured_output(Details)


rag = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        Answer ONLY using the supplied context.

        If the context does not contain the answer
        to the exact question, set answerable=false.

        Never invent prices.

        A technician visit fee is not the same
        as an appliance repair cost.

        Context:
        {context}
        """
    ),
    ("human", "{question}")
]) | llm.with_structured_output(Answer)


# ==================================================
# 4. LANGGRAPH STATE
# ==================================================

class State(TypedDict, total=False):

    customer_id: int
    keys: list
    speech: str

    outcome: str
    details: dict

    replies: list
    reasons: list

    decision: str
    needs_human: bool


MENU = (
    "Press 1 to confirm tomorrow's visit, "
    "2 to cancel, 3 to reschedule."
)


REPLY = {
    "confirm": "Thank you, your visit is confirmed.",
    "cancel": "Your visit is cancelled.",
    "reschedule": "Sure, let us find another time.",
    "no_answer": "No answer after 2 attempts.",
    "wrong_key": (
        "We could not understand your response. "
        "Please try again."
    ),
    "dnc": "Skipped: customer is on the do-not-call list."
}


# ==================================================
# 5. CALLING AGENT
# ==================================================

def call_agent(s: State):

    cid = s["customer_id"]

    outcome = "no_answer"
    replies = []

    customer = db.q(
        "SELECT do_not_call FROM customers WHERE id=%s",
        cid
    )

    if not customer:
        raise ValueError(
            f"Customer {cid} not found"
        )

    # Check do-not-call preference before calling
    if customer[0][0]:

        outcome = "dnc"

    else:

        for key in s["keys"][:2]:

            outcome = {
                "1": "confirm",
                "2": "cancel",
                "3": "reschedule",
                None: "no_answer"
            }.get(key, "wrong_key")

            db.q(
                """
                INSERT INTO call_responses
                (customer_id, key_pressed, outcome)
                VALUES (%s, %s, %s)
                """,
                cid,
                key,
                outcome
            )

            replies.append(MENU)

            if outcome not in ("no_answer", "wrong_key"):
                break

            if outcome == "wrong_key":
                replies.append(
                    "Invalid key. Please press 1, 2 or 3."
                )

    replies.append(REPLY[outcome])

    reasons = []

    if outcome not in (
        "confirm",
        "cancel",
        "reschedule"
    ):
        reasons.append(
            f"Call result: {outcome}"
        )

    return {
        "outcome": outcome,
        "replies": replies,
        "reasons": reasons,
        "details": {}
    }


# ==================================================
# 6. DETAIL AGENT
# ==================================================

def detail_agent(s: State):

    # Used only to generate a controlled failed LangSmith trace
    if os.getenv("FORCE_FAIL"):
        raise RuntimeError(
            "Simulated model failure for LangSmith testing"
        )

    speech = s.get("speech", "")

    d = extract.invoke({
        "speech": speech
    })

    text = speech.lower()

    replies = list(s["replies"])
    replies.append(
        "Please tell us the appliance problem, an address landmark "
        "and your preferred time slot."
    )
    reasons = list(s["reasons"])

    # ------------------------------------------------
    # Safety keyword checks
    # ------------------------------------------------

    d.urgent |= any(
        word in text
        for word in (
            "burning",
            "smoke",
            "spark",
            "shock",
            "jalne",
            "dhuan",
            "gas leak"
        )
    )

    # ------------------------------------------------
    # Do-not-call keyword checks
    # ------------------------------------------------

    d.do_not_call |= any(
        word in text
        for word in (
            "do not call",
            "don't call",
            "call mat",
            "stop calling"
        )
    )

    # ------------------------------------------------
    # Urgent safety handling
    # ------------------------------------------------

    if d.urgent:

        replies.append(
            "Please switch off and unplug the appliance "
            "if it is safe to do so. Our team will arrange "
            "urgent human assistance."
        )

        reasons.append(
            "URGENT: safety risk reported"
        )

    # ------------------------------------------------
    # RAG FAQ handling
    # ------------------------------------------------

    if d.question_english:

        documents = retriever.invoke(
            d.question_english
        )

        answer = rag.invoke({
            "context": "\n".join(
                doc.page_content
                for doc in documents
            ),
            "question": d.question_english
        })

        if answer.answerable:

            replies.append(
                answer.answer
            )

        else:

            replies.append(
                "I don't have that information. "
                "Our team will get back to you."
            )

            reasons.append(
                f"Unanswered question: {d.question_english}"
            )

    # ------------------------------------------------
    # Do-not-call handling
    # ------------------------------------------------

    if d.do_not_call:

        db.q(
            """
            UPDATE customers
            SET do_not_call=TRUE
            WHERE id=%s
            """,
            s["customer_id"]
        )

        replies.append(
            "Understood. We will not call you again."
        )

        reasons.append(
            "Do-not-call request; future phone contact blocked"
        )

    # ------------------------------------------------
    # Availability handling
    # ------------------------------------------------

    if d.will_not_be_home:

        reasons.append(
            "Customer says they will not be home"
        )

        replies.append(
            "Your appointment is on hold because "
            "you will not be home. Our scheduling team "
            "will contact you through an appropriate channel."
        )

    # ------------------------------------------------
    # Different day handling
    # ------------------------------------------------

    if d.other_day:

        reasons.append(
            "Customer requested a different day"
        )

        replies.append(
            "You requested a different day. "
            "Our scheduling team will review your request."
        )

    # ------------------------------------------------
    # Vague time handling
    # ------------------------------------------------

    if d.slot_is_vague:

        reasons.append(
            "Time preference is unclear"
        )

        replies.append(
            "Could you please confirm your preferred "
            "time slot? Our team will follow up."
        )

    # ------------------------------------------------
    # Missing information handling
    # ------------------------------------------------

    if not (
        d.urgent
        or d.do_not_call
        or d.will_not_be_home
        or d.other_day
    ):

        missing = [
            field
            for field in (
                "problem",
                "landmark",
                "slot"
            )
            if not getattr(d, field)
        ]

        if missing:

            reasons.append(
                "Missing: " + ", ".join(missing)
            )

    if s["outcome"] == "confirm" and reasons:
        replies = [
            "Your visit needs follow-up and has not been confirmed."
            if reply == REPLY["confirm"]
            else reply
            for reply in replies
        ]

    return {
        "details": d.model_dump(),
        "replies": replies,
        "reasons": reasons
    }


# ==================================================
# 7. DECISION AGENT
# ==================================================

def decision_agent(s: State):

    cid = s["customer_id"]

    details = s["details"]

    reasons = list(s["reasons"])

    old = db.current_slot(cid)

    # ------------------------------------------------
    # Case 1: Customer cancellation
    # ------------------------------------------------

    if s["outcome"] == "cancel":

        db.free(cid)

        db.q(
            """
            UPDATE visits
            SET status='cancelled'
            WHERE customer_id=%s
            AND visit_date=%s
            """,
            cid,
            TOMORROW
        )

        return {
            "decision": (
                "Appointment cancelled; slot freed"
            ),
            "reasons": reasons
        }

    # ------------------------------------------------
    # Case 2: Customer unavailable at home
    # ------------------------------------------------

    if details.get("will_not_be_home"):

        explanation = (
            "Customer unavailable; "
            "appointment requires rescheduling"
        )

        db.q(
            """
            UPDATE schedule
            SET status='on_hold', reason=%s
            WHERE customer_id=%s
            """,
            explanation,
            cid
        )

        return {
            "decision": (
                "Appointment on hold; rescheduling required"
            ),
            "reasons": reasons
        }

    # ------------------------------------------------
    # Case 3: Different day requested
    # ------------------------------------------------

    if details.get("other_day"):

        explanation = (
            "Different day requested; "
            "human scheduling required"
        )

        db.q(
            """
            UPDATE schedule
            SET status='on_hold', reason=%s
            WHERE customer_id=%s
            """,
            explanation,
            cid
        )

        return {
            "decision": explanation,
            "reasons": reasons
        }

    # ------------------------------------------------
    # Case 4: Reschedule requested
    # ------------------------------------------------

    new_slot = details.get("slot")

    if new_slot and new_slot != old and not details.get("slot_is_vague"):

        success, previous = db.reschedule(
            cid,
            new_slot
        )

        if success:

            explanation = (
                f"Appointment rescheduled from "
                f"{previous} to {new_slot}"
            )

            status = (
                "on_hold" if reasons else "confirmed"
            )

            db.q(
                """
                UPDATE schedule
                SET status=%s, reason=%s
                WHERE customer_id=%s
                """,
                status,
                (
                    "; ".join(reasons)
                    if reasons
                    else explanation
                ),
                cid
            )

            return {
                "decision": explanation + (
                    "; additional human follow-up required"
                    if reasons else ""
                ),
                "reasons": reasons
            }

        # Requested slot unavailable
        reasons.append(
            f"Requested slot {new_slot} is full; "
            f"original slot {previous} retained"
        )

        # Tell customer the requested slot is full
        s["replies"].append(
            f"Sorry, slot {new_slot} is full. "
            f"Your original slot {previous} is retained "
            "pending confirmation."
        )

    # ------------------------------------------------
    # Case 5: Final appointment status
    # ------------------------------------------------

    status = (
        "on_hold" if reasons else "confirmed"
    )

    explanation = (
        "; ".join(reasons)
        if reasons
        else "Customer confirmed, details complete"
    )

    db.q(
        """
        UPDATE schedule
        SET status=%s, reason=%s
        WHERE customer_id=%s
        """,
        status,
        explanation,
        cid
    )

    return {
        "decision": f"{status}: {explanation}",
        "reasons": reasons
    }


# ==================================================
# 8. HUMAN HANDOFF AGENT
# ==================================================

def human_handoff(s: State):

    return {
        "needs_human": True,

        "decision": (
            f"{s['decision']} | Pending human review"
        ),

        "reasons": list(s["reasons"])
    }


# ==================================================
# 9. LANGGRAPH WORKFLOW
# ==================================================

g = StateGraph(State)

g.add_node("call", call_agent)
g.add_node("detail", detail_agent)
g.add_node("decide", decision_agent)
g.add_node("human", human_handoff)

g.add_edge(START, "call")


# Routing after calling agent
def route_after_call(s: State):

    if s["outcome"] in (
        "confirm",
        "reschedule"
    ):
        return "detail"

    return "decide"


g.add_conditional_edges(
    "call",
    route_after_call,
    {
        "detail": "detail",
        "decide": "decide"
    }
)

g.add_edge("detail", "decide")


# Routing after decision agent
def route_after_decision(s: State):

    if s["reasons"]:
        return "human"

    return END


g.add_conditional_edges(
    "decide",
    route_after_decision,
    {
        "human": "human",
        END: END
    }
)

g.add_edge("human", END)


# Compile graph
graph = g.compile()

