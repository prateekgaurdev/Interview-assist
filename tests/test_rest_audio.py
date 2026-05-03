import asyncio
import os
import google.generativeai as genai
import time

from dotenv import load_dotenv
load_dotenv()

genai.configure(api_key=os.environ["GEMINI_API_KEY"])

def main():
    model = genai.GenerativeModel("gemini-3.1-flash-lite-preview")
    
    # generate 1 second of dummy audio
    audio_data = b'\x00' * 32000
    
    print("Sending generateContent...")
    start = time.time()
    response = model.generate_content(
        [
            {"mime_type": "audio/pcm;rate=16000", "data": audio_data},
            "Transcribe this audio and reply."
        ],
        stream=True
    )
    for chunk in response:
        print(chunk.text, end="", flush=True)
        
    print(f"\nDone in {time.time() - start:.2f}s")

main()