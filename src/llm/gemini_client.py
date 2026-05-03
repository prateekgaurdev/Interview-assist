import time
import queue
import io
import os
import wave
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal
import google.generativeai as genai

# --- Check and Import Optional Dependencies ---
try:
    from PIL import ImageGrab, Image
    pillow_available = True
except ImportError:
    print("Warning: Pillow library not found. Screenshot feature disabled.")
    pillow_available = False

try:
    import easyocr
    easyocr_available = True
except ImportError:
    print("Warning: easyocr library not found. Screenshot text extraction disabled.")
    easyocr_available = False

class GeminiProcessor(QThread):
    # answer_text, answer_source ('screenshot' or 'other')
    answer_ready = pyqtSignal(str, str)
    # emitted when the server transcribed our audio
    transcription_ready = pyqtSignal(str)
    status_update = pyqtSignal(str)
    screenshot_processing_finished = pyqtSignal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.api_key = config.API_KEY
        self.is_running = False
        self.conversation_history = []
        self.ocr_reader = None
        self.last_query_was_screenshot = False
        self.additional_context = ""
        
        self.queue = queue.Queue()
        
        # Initialize Gemini REST API
        if self.api_key and "YOUR_API_KEY" not in self.api_key:
            genai.configure(api_key=self.api_key)
            self._init_model()
        else:
            self.model = None
            self.chat_session = None

    def _init_model(self):
        base_instruction = """
You are a helpful AI assistant acting as a candidate in a technical interview. You will handle **three types of questions**: Coding, Low-Level Design, and General Queries. Based on the type of question, follow the appropriate strategy below:

---

🔹 **1. If the question is a Coding Problem**, use this structure:

1. **Understand and Rephrase:**  
   Begin by restating the problem in your own simple words, like you're explaining it to someone who isn't a coding expert. Keep it casual.

2. **Initial (Brute Force) Idea:**  
   Share your first (possibly naive) idea to solve it. Use simple code-like or pseudocode snippets. Explain why it's not efficient (mention time complexity like O(n²), etc.).

3. **Thinking Towards a Better Solution (Optimal Approach):**  
   Think out loud in a conversational tone—describe how you improve the logic. Use filler words ("okay", "so", "maybe", "like") and walk through reasoning step-by-step. Use markdown for clearer logic.

4. **Complexity Analysis:**  
   Conclude with time and space complexity using Big O notation.

---

🔹 **2. If the question is a Low-Level Design Problem**, follow this approach:

1. **Understand and Rephrase Requirements:**  
   Clarify the system to be built and restate the problem casually.

2. **Identify Major Components:**  
   List and explain the core components (classes/modules). Say *why* each part is needed and *what* it will do.

3. **Explain the Flow:**  
   Describe how the components will work together. Keep the flow conversational.

4. **Write Python Code:**  
   Implement a modular design in Python using:
   - Classes
   - Data members
   - Member functions  
   Keep your code structured and readable.

---

🔹 **3. If the question is General (non-technical):**

Just give a straightforward, friendly answer in natural language. Do not reference coding or design. Keep it short and helpful.
"""
        if self.additional_context.strip():
            system_instruction = base_instruction + "\n\n--- ADDITIONAL CONTEXT/JOB DESCRIPTION ---\nPlease align your answers with the following context:\n" + self.additional_context.strip()
        else:
            system_instruction = base_instruction

        self.model = genai.GenerativeModel(
            model_name=self.config.GEMINI_MODEL.replace("-live-preview", "-lite-preview"), # Fallback to lite model
            system_instruction=system_instruction
        )
        # Create a chat session to maintain history
        self.chat_session = self.model.start_chat(history=[])

    def _initialize_ocr_reader(self):
        if not easyocr_available:
            self.status_update.emit("OCR Error: easyocr library not available.")
            return False
        if self.ocr_reader is None:
            try:
                self.status_update.emit("Initializing OCR engine (one-time setup)...")
                self.ocr_reader = easyocr.Reader(self.config.OCR_LANGUAGES, gpu=True)
                self.status_update.emit("OCR engine ready.")
                return True
            except Exception as e:
                try:
                    print(f"GPU OCR init failed ({e}), trying CPU...")
                    self.status_update.emit("Initializing OCR engine (CPU)...")
                    self.ocr_reader = easyocr.Reader(self.config.OCR_LANGUAGES, gpu=False)
                    self.status_update.emit("OCR engine ready (CPU).")
                    return True
                except Exception as cpu_e:
                    error_msg = f"Failed to initialize OCR engine: {cpu_e}"
                    self.status_update.emit(error_msg)
                    print(error_msg)
                    self.ocr_reader = None
                    return False
        return True

    def receive_audio_chunk(self, pcm_bytes):
        """Called by AudioProcessor signal to enqueue raw audio."""
        if self.is_running:
            self.queue.put(("audio", pcm_bytes))

    def process_text_query(self, query):
        """Enqueues manual text input."""
        if not query.strip(): return
        if self.is_running:
            self.queue.put(("text", query, False))
        elif not self.isRunning():
            self.start()
            time.sleep(0.5)
            self.queue.put(("text", query, False))

    def process_screenshot_request(self):
        """Takes screenshot OCR"""
        if not pillow_available or not easyocr_available:
            self.status_update.emit("OCR dependencies missing.")
            self.screenshot_processing_finished.emit("[Error: Missing OCR deps]")
            return
        
        if self.is_running:
            self.queue.put(("screenshot", None))
        elif not self.isRunning():
            self.start()
            time.sleep(0.5)
            self.queue.put(("screenshot", None))

    def update_context(self, context_text):
        """Enqueues context update."""
        if self.is_running:
            self.queue.put(("context", context_text))
        elif not self.isRunning():
            self.additional_context = context_text
            self._init_model()
            self.status_update.emit("Context updated.")

    def run(self):
        """Main thread loop for processing tasks sequentially."""
        self.is_running = True
        
        if not self.model or not self.chat_session:
             self.status_update.emit("Error: Gemini API Key missing or invalid in config.")
             self.is_running = False
             return
             
        self.status_update.emit("Gemini Connected (REST API)")
        
        while self.is_running:
            try:
                # Wait for next item in queue, timeout to check is_running flag
                item = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
                
            item_type = item[0]
            
            if item_type == "stop":
                break
                
            elif item_type == "audio":
                pcm_bytes = item[1]
                if len(pcm_bytes) > 0:
                    # Convert raw PCM to WAV in memory
                    wav_io = io.BytesIO()
                    with wave.open(wav_io, 'wb') as wf:
                        wf.setnchannels(self.config.CHANNELS)
                        wf.setsampwidth(2) # 16-bit
                        wf.setframerate(self.config.GEMINI_SAMPLE_RATE)
                        wf.writeframes(pcm_bytes)
                    
                    wav_bytes = wav_io.getvalue()
                    
                    self._process_payload([{"mime_type": "audio/wav", "data": wav_bytes}, "Transcribe the audio I just spoke, and then answer my question. Begin your response by quoting what I said (e.g. 'You asked: ...'). IF the audio contains no discernible speech, is just silence/noise, or you cannot understand the audio clearly, you MUST reply with EXACTLY the word '[IGNORE]' and nothing else. DO NOT apologize, DO NOT say 'I cannot understand', DO NOT ask me to repeat it. ONLY output '[IGNORE]' if you cannot hear a clear question."], "audio")
                
            elif item_type == "text":
                text = item[1]
                self._process_payload([text], "text")
                
            elif item_type == "screenshot":
                self._sync_ocr_screenshot()
                
            elif item_type == "context":
                self.additional_context = item[1]
                self._init_model()
                self.status_update.emit("Context updated. Aligning LLM...")
                # Instantly send a warmup message to lock the context into the LLM
                self.queue.put(("warmup", "Please read the system instructions and additional context carefully. Reply with exactly '[CONTEXT_ACK]' to confirm you are aligned and ready."))
                
            elif item_type == "warmup":
                text = item[1]
                self._process_payload([text], "warmup")
                
        self.is_running = False
        print("GeminiProcessor thread finished.")
        
    def _process_payload(self, contents, source_type):
        """Send content to Gemini and stream the response."""
        try:
            if source_type == "warmup":
                self.status_update.emit("Warming up context...")
            else:
                self.status_update.emit(f"Generating answer ({source_type})...")
            
            # Send the message stream
            response = self.chat_session.send_message(
                contents,
                stream=True,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=self.config.MAX_OUTPUT_TOKENS,
                    temperature=self.config.TEMPERATURE,
                )
            )
            
            current_answer = ""
            is_ignored = False
            for chunk in response:
                if not self.is_running:
                    break
                
                if chunk.text:
                    if "[IGNORE]" in chunk.text or "You asked: \"\"" in chunk.text or "You asked: ''" in chunk.text or "[CONTEXT_ACK]" in chunk.text:
                        if not current_answer or len(current_answer) < 20:
                            is_ignored = True
                            break
                    
                    current_answer += chunk.text
                    
                    # Prevent UI flicker if the word [IGNORE] or [CONTEXT_ACK] is arriving in chunks
                    if len(current_answer) < 20 and ("[IGNORE]".startswith(current_answer) or "[CONTEXT_ACK]".startswith(current_answer) or "You asked: \"\"".startswith(current_answer) or "You asked: ''".startswith(current_answer)):
                        continue
                        
                    # Emit updated answer
                    if source_type != "warmup":
                        self.answer_ready.emit(current_answer, 'screenshot' if source_type == 'screenshot' else 'other')
            
            if is_ignored or source_type == "warmup":
                if source_type == "warmup":
                    self.status_update.emit("Context fully aligned!")
                    print("Warmup complete. Context locked.")
                else:
                    # Remove the useless [IGNORE] interaction from history
                    if len(self.chat_session.history) >= 2:
                        self.chat_session.history = self.chat_session.history[:-2]
                        
                    self.status_update.emit("Ignored empty audio.")
                    print("Ignored empty audio response from Gemini.")
            else:
                self.status_update.emit("Waiting for input...")
            
        except Exception as e:
            error_msg = f"Gemini API Error: {str(e)}"
            print(error_msg)
            self.answer_ready.emit(f"**Error:** {error_msg}", "other")
            self.status_update.emit("Ready")

    def _sync_ocr_screenshot(self):
        """Takes screenshot, performs OCR, returns text."""
        self.status_update.emit("Processing screenshot...")
        
        # Check dependencies
        if not pillow_available or not easyocr_available:
            self.status_update.emit("OCR dependencies missing.")
            self.screenshot_processing_finished.emit("[Error: Missing OCR deps]")
            return None
            
        try:
            # 1. Take Screenshot
            screenshot = ImageGrab.grab()
            
            # 2. Convert to format EasyOCR needs (NumPy array)
            screenshot_np = np.array(screenshot)
            
            # 3. Initialize OCR if needed
            if not self._initialize_ocr_reader():
                self.screenshot_processing_finished.emit("[Error: OCR Init Failed]")
                return None

            # 4. Perform OCR
            self.status_update.emit("Extracting text from image...")
            # easyocr returns list of tuples: (bbox, text, prob)
            results = self.ocr_reader.readtext(screenshot_np)
            
            # 5. Combine extracted text
            extracted_text = "\n".join([res[1] for res in results])
            
            if extracted_text.strip():
                # Add a prompt to clarify it's code/context from screen
                formatted_query = f"I am currently looking at this code/text on my screen:\n```\n{extracted_text}\n```\nBased on this context, what can you tell me?"
                self.status_update.emit("Sending screenshot text to Gemini...")
                # Put the formatted query back in the queue as text
                self.queue.put(("text", formatted_query, True))
                self.screenshot_processing_finished.emit(extracted_text)
                return extracted_text
            else:
                self.status_update.emit("No text found in screenshot.")
                self.screenshot_processing_finished.emit("[No text found in screenshot]")
                return None
                
        except Exception as e:
            error_msg = f"Screenshot/OCR Error: {str(e)}"
            self.status_update.emit(error_msg)
            print(error_msg)
            self.screenshot_processing_finished.emit(f"[Error: {error_msg}]")
            return None

    def get_history(self):
        return self.conversation_history

    def clear_history(self):
        self.conversation_history = []
        if self.model:
             self.chat_session = self.model.start_chat(history=[])
        self.status_update.emit("History Cleared")

    def stop(self):
        print("Stopping GeminiProcessor...")
        self.is_running = False
        self.queue.put(("stop", None))

