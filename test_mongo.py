import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

client = MongoClient(
    os.getenv("MONGO_URL"),
    serverSelectionTimeoutMS=10000
)

try:
    client.admin.command("ping")
    print("MongoDB connected successfully!")

    db = client["shramii_voice_agent"]
    print("Database:", db.name)

except Exception as e:
    print("MongoDB connection failed:", e)

finally:
    client.close()