
import os
import psycopg
from pymongo import MongoClient

from data import (
    TECHS,
    TOMORROW,
    NAMES,
    VISIT_SLOTS,
    APPLIANCES
)


# ==================================================
# 1. DATABASE CONNECTIONS
# ==================================================

# PostgreSQL
pg = psycopg.connect(
    os.environ["PG_URL"],
    autocommit=True
)

# MongoDB Atlas
mongo_client = MongoClient(
    os.environ["MONGO_URL"],
    serverSelectionTimeoutMS=15000,
    connectTimeoutMS=15000,
    socketTimeoutMS=15000
)

# Application database and collection
mongo = mongo_client["repair"]
calls = mongo["calls"]


# ==================================================
# 2. POSTGRESQL QUERY HELPER
# ==================================================

def q(sql, *args):
    """Execute PostgreSQL query."""

    cur = pg.execute(sql, args)

    return cur.fetchall() if cur.description else []


# ==================================================
# 3. BOOKING FUNCTION
# ==================================================

def book(cid, slot, status, reason):
    """
    Allocate an available technician.

    Database constraints prevent double booking.
    """

    for tech_id, tech_name in TECHS:

        result = q(
            """
            INSERT INTO schedule
            (
                technician_id,
                visit_date,
                slot,
                customer_id,
                status,
                reason
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            RETURNING 1
            """,
            tech_id,
            TOMORROW,
            slot,
            cid,
            status,
            reason
        )

        if result:
            return True

    return False


# ==================================================
# 4. FREE APPOINTMENT
# ==================================================

def free(cid):
    """Free customer's appointment slot."""

    q(
        """
        DELETE FROM schedule
        WHERE customer_id=%s
        AND visit_date=%s
        """,
        cid,
        TOMORROW
    )


# ==================================================
# 5. CURRENT SLOT
# ==================================================

def current_slot(cid):
    """Get customer's current appointment slot."""

    result = q(
        """
        SELECT slot
        FROM schedule
        WHERE customer_id=%s
        AND visit_date=%s
        """,
        cid,
        TOMORROW
    )

    return result[0][0] if result else None


# ==================================================
# 6. RESCHEDULE APPOINTMENT
# ==================================================

def reschedule(cid, new_slot):
    """
    Reschedule an appointment transactionally.

    If the requested slot is full,
    the original booking remains unchanged.

    Returns:
        (True, old_slot) on success
        (False, old_slot) on failure
    """

    old_slot = current_slot(cid)

    if not old_slot:
        return False, None

    if new_slot == old_slot:
        return True, old_slot

    with pg.transaction():

        for tech_id, tech_name in TECHS:

            result = pg.execute(
                """
                UPDATE schedule
                SET
                    technician_id=%s,
                    slot=%s,
                    status='confirmed',
                    reason='Rescheduled'

                WHERE customer_id=%s
                AND visit_date=%s

                AND NOT EXISTS (
                    SELECT 1
                    FROM schedule
                    WHERE technician_id=%s
                    AND visit_date=%s
                    AND slot=%s
                    AND customer_id<>%s
                )

                RETURNING 1
                """,
                (
                    tech_id,
                    new_slot,
                    cid,
                    TOMORROW,
                    tech_id,
                    TOMORROW,
                    new_slot,
                    cid
                )
            ).fetchone()

            if result:

                pg.execute(
                    """
                    UPDATE visits
                    SET
                        slot=%s,
                        status='confirmed'
                    WHERE customer_id=%s
                    AND visit_date=%s
                    """,
                    (
                        new_slot,
                        cid,
                        TOMORROW
                    )
                )

                return True, old_slot

    return False, old_slot


# ==================================================
# 7. CANCEL APPOINTMENT
# ==================================================

def cancel_appointment(cid):
    """Cancel visit and free its technician slot."""

    with pg.transaction():

        pg.execute(
            """
            UPDATE visits
            SET status='cancelled'
            WHERE customer_id=%s
            AND visit_date=%s
            """,
            (cid, TOMORROW)
        )

        pg.execute(
            """
            DELETE FROM schedule
            WHERE customer_id=%s
            AND visit_date=%s
            """,
            (cid, TOMORROW)
        )


# ==================================================
# 8. SEED DEMO DATA
# ==================================================

def seed():
    """
    Insert initial demo records.

    Does not drop tables or delete existing records.
    """

    # Technicians
    for technician in TECHS:

        q(
            """
            INSERT INTO technicians (id, name)
            VALUES (%s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            *technician
        )

    # Customers
    for cid, name in enumerate(NAMES, 1):

        q(
            """
            INSERT INTO customers (id, name, phone)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            cid,
            name,
            f"+91-00000-{cid:05d}"
        )

    # Original visits and appointments
    for cid, slot in enumerate(VISIT_SLOTS, 1):

        appliance = APPLIANCES[
            cid % len(APPLIANCES)
        ]

        q(
            """
            INSERT INTO visits
            (id, customer_id, appliance, visit_date, slot)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            cid,
            cid,
            appliance,
            TOMORROW,
            slot
        )

        existing = q(
            """
            SELECT 1
            FROM schedule
            WHERE customer_id=%s
            AND visit_date=%s
            """,
            cid,
            TOMORROW
        )

        if not existing:

            book(
                cid,
                slot,
                "booked",
                "Original booking"
            )

    # Synchronize automatic visit IDs
    q(
        """
        SELECT setval(
            'visits_id_seq',
            COALESCE(
                (SELECT MAX(id) FROM visits),
                1
            ),
            EXISTS (
                SELECT 1 FROM visits
            )
        )
        """
    )

    # Waiting-list customers
    for position, cid in enumerate(
        range(11, 15),
        start=1
    ):

        appliance = APPLIANCES[
            cid % len(APPLIANCES)
        ]

        q(
            """
            INSERT INTO waiting_list
            (position, customer_id, appliance)
            VALUES (%s, %s, %s)
            ON CONFLICT (position) DO NOTHING
            """,
            position,
            cid,
            appliance
        )


# ==================================================
# 9. DATABASE HEALTH CHECK
# ==================================================

def health_check():
    """Check PostgreSQL and MongoDB connectivity."""

    postgres_result = q(
        "SELECT current_database()"
    )

    mongo_client.admin.command("ping")

    return {
        "postgresql": postgres_result[0][0],
        "mongodb": "Connected"
    }


# ==================================================
# 10. CLOSE CONNECTIONS
# ==================================================

def close_connections():

    pg.close()
    mongo_client.close()
