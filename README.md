# AI Interview Assistant

A stealthy, real-time AI assistant for interviews. It captures system audio (or microphone), uses the Gemini API to transcribe and answer questions instantly, and provides code outputs and low-level design structures natively in a customizable dark-themed UI.

## Features

- **Live Audio Capture**: Uses WASAPI Loopback to cleanly capture system audio (the interviewer's voice) without microphone noise.
- **Fast AI Responses**: Powered by Gemini 3.1 Flash Lite for blazing fast responses.
- **Voice Activity Detection**: Custom amplitude and silence-threshold based VAD automatically stops recording when the interviewer finishes speaking.
- **Context Awareness**: Provide a Job Description or specific context to align the AI's answers directly to the job profile.
- **Stealth UI**: Frameless window dragging, top-most window properties, and optional screen-capture evasion (display affinity).
- **Code Highlighting**: Formats code snippets directly inside the UI using Pygments.
- **Screen OCR**: Quickly analyze text on your screen (requires optional Pillow and easyocr dependencies).

## Project Structure

```
ai_interviewer/
│
├── main.py                 # Application entry point
├── src/                    # Source Code
│   ├── core/               # Core configurations and utilities
│   ├── audio/              # WASAPI Loopback audio capture and VAD
│   ├── llm/                # Gemini REST API interactions
│   └── ui/                 # PyQt5 UI components and styling
│
├── tests/                  # Test scripts for audio, VAD, and LLM
├── requirements.txt        # Python dependencies
└── .env                    # API keys
```

## Setup & Installation

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create a `.env` file in the root directory and add your Gemini API Key:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

3. Run the app:
   ```bash
   python main.py
   ```
