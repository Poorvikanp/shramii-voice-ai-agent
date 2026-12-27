from dotenv import load_dotenv
import os
import psycopg
from pymongo import MongoClient

load_dotenv()

# PostgreSQL test
try:
    with psycopg.connect(os.environ["PG_URL"]) as conn:
        print("PostgreSQL:", conn.execute(
            "SELECT current_database()"
        ).fetchone()[0])
except Exception as e:
    print("PostgreSQL error:", e)

# MongoDB test
try:
    client = MongoClient(
        os.environ["MONGO_URL"],
        serverSelectionTimeoutMS=10000
    )
    client.admin.command("ping")
    print("MongoDB: Connected successfully!")
    client.close()
except Exception as e:
    print("MongoDB error:", e)