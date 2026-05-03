# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Audio Settings
    USE_SYSTEM_AUDIO = True      # Capture computer's internal audio instead of microphone
    AUDIO_DEVICE_ID = None       # Let processor auto-select
    
    # Gemini requires 16000Hz PCM
    GEMINI_SAMPLE_RATE = 16000
    CHANNELS = 1
    CHUNK_DURATION_MS = 100
    
    AMPLITUDE_THRESHOLD = 0.04  # Increased to 0.04 to safely ignore background noise
    SILENCE_THRESHOLD = 2.0      # Silence duration to consider speech finished
    MIN_SPEECH_LENGTH = 0.3      # Minimum length of valid speech

    # Gemini Settings
    # Use API Key from environment variable or secure storage in production
    API_KEY = os.environ.get('GEMINI_API_KEY', 'YOUR_API_KEY') # Loaded securely from .env
    # Live API WebSocket model
    GEMINI_MODEL = "gemini-3.1-flash-live-preview"
    MAX_OUTPUT_TOKENS = 1024
    TEMPERATURE = 0.3

    # OCR Settings
    OCR_LANGUAGES = ['en'] # Add other languages if needed: ['en', 'es']

    # UI Settings
    UI_UPDATE_INTERVAL = 50 # ms (Currently unused, but kept for potential future use)
    DEFAULT_FONT_SIZE = 12

    # Stealth Settings
    START_HIDDEN = False # Start minimized to tray