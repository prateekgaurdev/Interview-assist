import sys
import wave
import librosa
import numpy as np
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from gemini_processor import GeminiProcessor
from config import Config

def test_pipeline():
    app = QApplication(sys.argv)
    
    config = Config()
    processor = GeminiProcessor(config)
    
    def on_answer(ans, source):
        print(f"\n--- Gemini Answer ---\n{ans}\n---------------------\n")
        
    def on_status(status):
        print(f"Status: {status}")
        
    processor.answer_ready.connect(on_answer)
    processor.status_update.connect(on_status)
    processor.start()
    
    # Wait for it to connect
    print("Waiting for Gemini to initialize...")
    
    def send_audio():
        print("Loading test_speech.wav...")
        # Load and resample to 16000Hz mono using librosa
        y, sr = librosa.load("test_speech.wav", sr=16000, mono=True)
        # Convert float32 to int16 PCM
        pcm_int16 = (y * 32767).astype(np.int16)
        pcm_bytes = pcm_int16.tobytes()
        
        print(f"Sending {len(pcm_bytes)} bytes of audio to GeminiProcessor...")
        processor.receive_audio_chunk(pcm_bytes)
        
    QTimer.singleShot(2000, send_audio)
    
    # Run the event loop for a while to let Gemini answer
    QTimer.singleShot(15000, app.quit)
    sys.exit(app.exec_())

if __name__ == "__main__":
    test_pipeline()
