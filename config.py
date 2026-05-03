# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Audio Settings
    AUDIO_DEVICE_ID = None  # Let sounddevice auto-select
    SAMPLE_RATE = 44100
    CHANNELS = 2
    CHUNK_DURATION_MS = 300
    CHUNK_SIZE = int(SAMPLE_RATE * CHUNK_DURATION_MS / 1000)
    AMPLITUDE_THRESHOLD = 0.01  # Increase if stopping immediately
    SILENCE_THRESHOLD = 1.2      # Longer silence before stopping
    MIN_SPEECH_LENGTH = 1.0      # Require longer minimum speech

    # Gemini Settings
    # Use API Key from environment variable or secure storage in production
    API_KEY = os.environ.get('GEMINI_API_KEY', 'YOUR_API_KEY') # Loaded securely from .env
    GEMINI_MODEL = "models/gemini-1.5-flash" # Model for text generation
    MAX_OUTPUT_TOKENS = 1024
    TEMPERATURE = 0.3

    # OCR Settings
    OCR_LANGUAGES = ['en'] # Add other languages if needed: ['en', 'es']

    # UI Settings
    UI_UPDATE_INTERVAL = 50 # ms (Currently unused, but kept for potential future use)
    DEFAULT_FONT_SIZE = 12

    # Stealth Settings
    START_HIDDEN = False # Start minimized to tray