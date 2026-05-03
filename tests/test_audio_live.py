import asyncio
import json
import base64
import os
import sys

try:
    import websockets
except ImportError:
    print("pip install websockets")
    sys.exit(1)

from dotenv import load_dotenv
load_dotenv()

LIVE_WS_URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"

async def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    url = f"{LIVE_WS_URL}?key={api_key}"
    
    setup_message = {
        "setup": {
            "model": "models/gemini-3.1-flash-live-preview",
            "generationConfig": {
                "responseModalities": ["AUDIO"],
            },
            "systemInstruction": {"parts": [{"text": "You are a helpful assistant."}]},
        }
    }
    
    async with websockets.connect(url) as ws:
        await ws.send(json.dumps(setup_message))
        
        async for init_msg in ws:
            init_data = json.loads(init_msg)
            if "setupComplete" in init_data:
                print("setupComplete received")
                break
                
        text_msg = {
            "clientContent": {
                "turns": [{
                    "role": "user",
                    "parts": [{"text": "Hello, please reply by saying exactly the word 'pineapple' and nothing else."}]
                }],
                "turnComplete": True
            }
        }
        print("Sending text msg")
        await ws.send(json.dumps(text_msg))
        
        async for msg in ws:
            print("Received:", msg[:100])

asyncio.run(main())
