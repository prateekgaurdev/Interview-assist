import time
import sys
from PyQt5.QtWidgets import QApplication
from audio_processor import AudioProcessor
from config import Config

def main():
    app = QApplication(sys.argv)
    
    config = Config()
    # increase min speech length for testing
    config.MIN_SPEECH_LENGTH = 0.5
    
    processor = AudioProcessor(config)
    
    def on_audio(pcm_data):
        print(f"Received audio buffer: {len(pcm_data)} bytes")
        
    def on_status(msg):
        pass # print(f"Status: {msg}")
        
    def on_level(lvl):
        pass
        
    processor.audio_completed.connect(on_audio)
    processor.status_update.connect(on_status)
    processor.audio_level.connect(on_level)
    
    processor.start()
    
    try:
        print("Speak into microphone... press Ctrl+C to stop.")
        while True:
            time.sleep(0.1)
            app.processEvents()
    except KeyboardInterrupt:
        processor.stop()
        processor.wait()
        
if __name__ == "__main__":
    main()