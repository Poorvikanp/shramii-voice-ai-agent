
from dotenv import load_dotenv
load_dotenv()

import db
from data import *
from agents import graph


def fill_from_waiting_list():
    """Allocate freed technician slots to waiting customers."""

    waiting = db.q(
        """
        SELECT customer_id, appliance
        FROM waiting_list
        ORDER BY position
        """
    )

    allocated = []

    for cid, appliance in waiting:
        for slot in SLOTS:

            success = db.book(
                cid,
                slot,
                "tentative",
                "Allocated from waiting list; confirmation required"
            )

            if success:
                db.q(
                    """
                    INSERT INTO visits
                    (customer_id, appliance, visit_date, slot, status)
                    VALUES (%s, %s, %s, %s, 'tentative')
                    """,
                    cid,
                    appliance,
                    TOMORROW,
                    slot
                )

                db.q(
                    "DELETE FROM waiting_list WHERE customer_id=%s",
                    cid
                )

                allocated.append((cid, slot))
                break

    return allocated


def main():

    # Prevent accidental duplicate demo execution
    existing_calls = db.q(
        "SELECT COUNT(*) FROM call_responses"
    )[0][0]

    existing_logs = db.mongo.calls.count_documents({})

    if existing_calls > 0 or existing_logs > 0:
        raise RuntimeError(
            "Demo already executed. Reset demo data before running again."
        )

    # Initialize demo database
    db.seed()

    print("\nDemo data initialized successfully!")

    results = {}

    # Process all 10 customer calls
    for cid, call in CALLS.items():

        print(f"\nProcessing customer {cid}...")

        config = {
            "configurable": {
                "thread_id": str(cid)
            },
            "run_name": f"customer-{cid}"
        }

        output = graph.invoke(
            {
                "customer_id": cid,
                **call
            },
            config
        )

        results[cid] = output

        # Store call information in MongoDB
        db.mongo.calls.insert_one(
            {
                "customer_id": cid,
                "transcript": {
                    "system": output["replies"],
                    "keys": call["keys"],
                    "customer": call["speech"]
                },
                "extracted": output["details"],
                "decision": output["decision"],
                "reasons": output["reasons"],
                "needs_human": bool(output["reasons"])
            }
        )

        print("Outcome:", output["outcome"])
        print("Decision:", output["decision"])

    # Allocate available slots to waiting customers
    allocated = fill_from_waiting_list()

    print("\nWaiting-list allocations:")
    print(allocated)

    # Generate test results report
    with open("results.md", "w", encoding="utf-8") as file:

        file.write(
            "| Case | Customer input | Outcome | Decision | What the customer heard |\n"
        )

        file.write("|---|---|---|---|---|\n")

        for case, cid in TEST_CASES.items():

            result = results[cid]
            call = CALLS[cid]
            customer_input = (
                call["speech"] or f"Key presses: {call['keys']}"
            ).replace("|", "\\|")
            decision = result["decision"].replace("|", "\\|")
            replies = " / ".join(result["replies"]).replace("|", "\\|")

            file.write(
                f"| {case} | {customer_input} | {result['outcome']} | "
                f"{decision} | "
                f"{replies} |\n"
            )

    print("\n========== TEST RESULTS ==========")

    with open("results.md", encoding="utf-8") as file:
        print(file.read())

    # Display final technician schedule
    print("\n========== FINAL SCHEDULE ==========")

    schedule = db.q(
        """
        SELECT
            t.name,
            s.slot,
            c.name,
            s.status,
            s.reason
        FROM schedule s
        JOIN technicians t ON t.id = s.technician_id
        JOIN customers c ON c.id = s.customer_id
        WHERE s.visit_date = %s
        ORDER BY t.name, s.slot
        """,
        TOMORROW
    )

    for row in schedule:
        print(row)

    # Display MongoDB sample
    print("\n========== MONGODB SAMPLE ==========")

    sample = db.mongo.calls.find_one(
        {},
        {"_id": 0}
    )

    print(sample)

    # Display cases requiring human review
    print("\n========== HUMAN ESCALATIONS ==========")

    escalations = list(
        db.mongo.calls.find(
            {"needs_human": True},
            {
                "_id": 0,
                "customer_id": 1,
                "reasons": 1
            }
        )
    )

    for item in escalations:
        print(item)

    print("\nApplication execution completed!")


if __name__ == "__main__":
    main()
