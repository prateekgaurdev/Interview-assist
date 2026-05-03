import asyncio
import json
import base64
import os
import sys
import websockets
from dotenv import load_dotenv

load_dotenv()

async def main():
    url = f"wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key={os.environ['GEMINI_API_KEY']}"
    
    setup = {
        "setup": {
            "model": "models/gemini-3.1-flash-live-preview",
            "generationConfig": {"responseModalities": ["AUDIO"]}
        }
    }
    
    try:
        async with websockets.connect(url) as ws:
            print("Connected. Sending setup...")
            await ws.send(json.dumps(setup))
            
            # read forever
            async for msg in ws:
                print("Got:", msg[:200])
                
                # if setup complete, send audio
                data = json.loads(msg)
                if "setupComplete" in data:
                    print("Sending text...")
                    text_msg = {
                        "realtimeInput": {
                            "text": "Hello, please reply with exactly 'PINEAPPLE' and nothing else."
                        }
                    }
                    await ws.send(json.dumps(text_msg))
                    
    except Exception as e:
        print("Error:", e)

asyncio.run(main())