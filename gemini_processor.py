# gemini_processor.py

import time
import queue
import io
import numpy as np # Needed for easyocr image conversion
import google.generativeai as genai
from PyQt5.QtCore import QThread, pyqtSignal, QObject # Added QObject for potential future use

# --- Check and Import Optional Dependencies ---
try:
    from PIL import ImageGrab, Image
    pillow_available = True
except ImportError:
    print("Warning: Pillow library not found. Screenshot feature disabled.")
    pillow_available = False

# --- Reinstate easyocr check ---
try:
    import easyocr
    easyocr_available = True
except ImportError:
    print("Warning: easyocr library not found. Screenshot text extraction disabled.")
    easyocr_available = False

# --- Constants for Query Types ---
TEXT_QUERY = 1
SCREENSHOT_EXTRACT_TEXT_QUERY = 2

class GeminiProcessor(QThread):
    # --- Modified answer_ready signal ---
    # answer_text, answer_source ('screenshot' or 'other')
    answer_ready = pyqtSignal(str, str)
    # --- End modification ---
    status_update = pyqtSignal(str)
    # Passes extracted text or error status string
    screenshot_processing_finished = pyqtSignal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.api_key = config.API_KEY
        self.query_queue = queue.Queue()
        self.is_running = False
        self.conversation_history = []
        self.chat = None
        self.model = None
        self.ocr_reader = None # Initialize lazily
        self.last_query_was_screenshot = False # Add flag
        self._setup_gemini()

    def _initialize_ocr_reader(self):
        """Initializes the EasyOCR reader if not already done."""
        if not easyocr_available:
            self.status_update.emit("OCR Error: easyocr library not available.")
            return False
        if self.ocr_reader is None:
            try:
                self.status_update.emit("Initializing OCR engine (one-time setup)...")
                # Use GPU if available (default), otherwise CPU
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

    def _setup_gemini(self):
        """Configures the Gemini client and chat session with coding focus."""
        if not self.api_key or "YOUR_API_KEY" in self.api_key:
             self.status_update.emit("Error: Gemini API Key missing or invalid in config.")
             print("Error: Gemini API Key missing or invalid in config.")
             self.model = None
             self.chat = None
             return

        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel(model_name=self.config.GEMINI_MODEL)

            # Using the previous system prompt focusing on coding interview answers
            initial_history = [
    {
        "role": "user",
        "parts": [
            """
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

---

Based on the question type, switch your tone and structure automatically. Keep everything clear, interview-friendly, and well-explained.
            """
        ]
    },
    {
        "role": "model",
        "parts": [
            "Understood. I will automatically detect the question type—coding, low-level design, or general—and respond using the appropriate expert structure while keeping the tone clear, conversational, and easy to follow."
        ]
    }
]


            self.chat = self.model.start_chat(history=initial_history)
            self.status_update.emit("Gemini Ready")
            print("Gemini Processor Initialized and Ready (OCR Coding Focus).")
        except Exception as e:
            self.status_update.emit(f"Gemini Setup Error: {str(e)}")
            print(f"Gemini setup error: {e}")
            self.model = None
            self.chat = None

    def process_text_query(self, query):
        """Adds a text query (from voice or manual) to the processing queue."""
        if not query.strip(): return
        if not self.chat:
            self.status_update.emit("Gemini not ready (check API key/setup).")
            return
        # Flag that this is NOT from a screenshot initially
        # This will be read when _handle_text_query runs for this item
        # self.last_query_was_screenshot = False # Flag reset happens in run loop *after* use
        self.query_queue.put((TEXT_QUERY, query))
        if not self.isRunning(): self.start()

    def process_screenshot_request(self):
        """Adds a screenshot OCR request to the queue."""
        if not pillow_available:
             self.status_update.emit("Screenshot Error: Pillow library not available.")
             self.screenshot_processing_finished.emit("[Error: Pillow Missing]")
             return
        if not easyocr_available:
             self.status_update.emit("OCR Error: easyocr library not available.")
             self.screenshot_processing_finished.emit("[Error: EasyOCR Missing]")
             return
        if not self.chat:
             self.status_update.emit("Gemini chat not ready.")
             self.screenshot_processing_finished.emit("[Error: Gemini Chat Missing]")
             return

        # Flag that the NEXT text query will be from a screenshot
        self.last_query_was_screenshot = True # Set flag before putting screenshot task
        self.query_queue.put((SCREENSHOT_EXTRACT_TEXT_QUERY, None))
        if not self.isRunning(): self.start()

    def run(self):
        """Main processing loop."""
        self.is_running = True
        print("GeminiProcessor thread started.")
        # Track if the text query being processed originated from a screenshot request
        processing_screenshot_text = False
        while self.is_running:
            try:
                query_type, data = self.query_queue.get(timeout=0.2)

                if query_type is None: break # Signal to stop
                if not self.is_running: break # Check flag again after potential wait

                if query_type == TEXT_QUERY:
                    # Handle the text query, passing the flag
                    self._handle_text_query(data, processing_screenshot_text)
                    # Reset the flag *after* processing the text it applied to
                    processing_screenshot_text = False
                elif query_type == SCREENSHOT_EXTRACT_TEXT_QUERY:
                    # Set the flag *before* handling the screenshot request
                    # This flag will be used when the resulting TEXT_QUERY is processed
                    processing_screenshot_text = True
                    self._handle_screenshot_ocr_request()
                else:
                    print(f"Warning: Unknown query type received: {query_type}")

            except queue.Empty:
                continue # No items, loop again
            except Exception as e:
                 print(f"Gemini run loop error: {e}")
                 self.status_update.emit(f"Error: {e}")
                 # Reset flag on error? Maybe safer.
                 processing_screenshot_text = False
                 time.sleep(0.1) # Prevent tight loop on continuous error

        self.is_running = False
        print("GeminiProcessor thread finished.")

    def _handle_text_query(self, query, came_from_screenshot):
        """Sends text query to Gemini and signals answer with source."""
        if not self.chat:
            self.status_update.emit("Gemini chat not ready.")
            # Maybe emit an error answer?
            self.answer_ready.emit("Error: Gemini chat not ready.", 'other')
            return

        clean_query = query.strip()
        if not clean_query: return # Don't process empty queries

        self.status_update.emit("Processing text / Generating answer...")
        try:
            # Send the text directly. The system prompt guides Gemini.
            response = self.chat.send_message(clean_query)
            answer = response.text

            # Determine the source for the signal based on the flag passed from run()
            answer_source = 'screenshot' if came_from_screenshot else 'other'

            # Add to internal history (question origin doesn't matter here)
            # Use the original query text for history, not just the answer
            self.conversation_history.append({"question": clean_query, "answer": answer})

            # --- Emit signal with answer AND source ---
            self.answer_ready.emit(answer, answer_source)
            # --- End modification ---

            self.status_update.emit("Answer generated")

        except Exception as e:
            error_msg = f"Gemini text processing error: {str(e)}"
            self.status_update.emit(error_msg)
            # Emit the error message with 'other' source type
            self.answer_ready.emit(f"⚠️ {error_msg}", 'other')
            print(error_msg)

    def _handle_screenshot_ocr_request(self):
        """Takes screenshot, performs OCR, and enqueues extracted text."""
        extracted_text_for_signal = "[OCR Error]" # Default status for finish signal
        try:
            if not self._initialize_ocr_reader():
                # Error message already emitted by initializer
                self.screenshot_processing_finished.emit(extracted_text_for_signal)
                return

            self.status_update.emit("Taking screenshot...")
            if not pillow_available:
                 raise ImportError("Pillow library is required for screenshots.")
            screenshot = ImageGrab.grab()
            # Convert PIL Image to NumPy array for EasyOCR
            screenshot_np = np.array(screenshot)
            self.status_update.emit("Performing OCR...")

            # Use paragraph=False, might be better for code structure
            ocr_results = self.ocr_reader.readtext(screenshot_np, detail=0, paragraph=False)

            if ocr_results:
                # Join lines recognized separately
                extracted_text = "\n".join(ocr_results).strip()
                if extracted_text:
                    self.status_update.emit(f"Extracted text, processing...")
                    print(f"--- OCR Result ---\n{extracted_text}\n------------------")
                    extracted_text_for_signal = extracted_text # Update status for finish signal
                    # --- Enqueue the extracted text as a standard TEXT_QUERY ---
                    # The 'processing_screenshot_text' flag in run() loop is already True
                    # because this task (SCREENSHOT_EXTRACT_TEXT_QUERY) set it.
                    # That flag will be used when _handle_text_query processes this queued item.
                    self.query_queue.put((TEXT_QUERY, extracted_text))
                else:
                    extracted_text_for_signal = "[No Text Found]"
                    self.status_update.emit("No text found in screenshot.")
                    # Maybe emit empty answer for 'other' source? Or just status update?
                    # self.answer_ready.emit("(No text was detected in the screenshot.)", 'other')
            else:
                extracted_text_for_signal = "[No Text Found]"
                self.status_update.emit("No text found in screenshot.")
                # self.answer_ready.emit("(No text was detected in the screenshot.)", 'other')

        except ImportError as ie:
             error_msg = f"Import Error: {ie}"
             extracted_text_for_signal = f"[Error: {ie}]"
             self.status_update.emit(error_msg)
             # self.answer_ready.emit(f"⚠️ {error_msg}", 'other')
             print(error_msg)
        except Exception as e:
            error_msg = f"Screenshot/OCR Error: {str(e)}"
            extracted_text_for_signal = f"[Error: {e}]"
            self.status_update.emit(error_msg)
            # self.answer_ready.emit(f"⚠️ {error_msg}", 'other')
            print(f"Error in _handle_screenshot_ocr_request: {e}")
            import traceback
            traceback.print_exc()
        finally:
            # Signal UI that OCR step is done and provide the text/status
            # This signal is separate from the answer_ready signal
            self.screenshot_processing_finished.emit(extracted_text_for_signal)

    def stop(self):
        """Signals the thread to stop processing."""
        print("Stopping GeminiProcessor...")
        self.is_running = False
        # Put None on the queue to unblock the get() call in the run loop
        self.query_queue.put((None, None))
        print("GeminiProcessor stop signal sent.")

    def get_history(self):
        """Returns the conversation history."""
        return self.conversation_history

    def clear_history(self):
        """Clears the conversation history and restarts the chat session."""
        self.conversation_history = []
        print("Clearing history and restarting Gemini chat session...")
        # Re-initialize the chat session with the system prompt
        # Ensure API key is still valid before trying to restart
        if self.api_key and "YOUR_API_KEY" not in self.api_key:
            self._setup_gemini()
        else:
             self.status_update.emit("Cannot restart chat: API Key invalid.")
             print("Cannot restart chat: API Key invalid.")