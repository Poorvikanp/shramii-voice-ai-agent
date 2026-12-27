from dotenv import load_dotenv
load_dotenv()

import os
from langchain.chat_models import init_chat_model

print("Initializing Gemini...")

llm = init_chat_model(
    os.environ["MODEL"]
)

response = llm.invoke(
    "Reply with exactly: Shramii AI Agent is ready!"
)

print("\nGemini response:")
print(response.content)