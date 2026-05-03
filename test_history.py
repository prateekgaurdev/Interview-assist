import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.environ.get("GEMINI_API_KEY")
genai.configure(api_key=api_key)

model = genai.GenerativeModel("gemini-2.5-flash")
chat = model.start_chat()

response = chat.send_message("Say exactly [IGNORE]")
print("Response:", response.text)
print("History before:", len(chat.history))

# Try modifying history
chat.history = chat.history[:-2]
print("History after:", len(chat.history))
