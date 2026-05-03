import pyttsx3
import wave
import numpy as np

def generate_test_audio():
    engine = pyttsx3.init()
    # Save speech to a WAV file
    engine.save_to_file("What is the capital of Delhi?", "test_speech.wav")
    engine.runAndWait()

if __name__ == "__main__":
    generate_test_audio()
    print("Generated test_speech.wav")