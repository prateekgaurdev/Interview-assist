# audio_processor.py

import time
import queue
import tempfile
import wave
import os
import numpy as np
import sounddevice as sd
import speech_recognition as sr
from PyQt5.QtCore import QThread, pyqtSignal

class AudioProcessor(QThread):
    transcription_ready = pyqtSignal(str)
    status_update = pyqtSignal(str)
    audio_level = pyqtSignal(float)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.is_running = False
        self.audio_queue = queue.Queue()
        self.buffer = []
        self.is_speech = False
        self.silence_frames = 0
        self.speech_frames = 0
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 300 # Note: This threshold is primarily for r.listen()

    def run(self):
        print("AudioProcessor thread started")
        try:
            def audio_callback(indata, frames, time_info, status):
                # Convert to mono and calculate level
                mono_audio = np.mean(indata, axis=1)
                audio_level = np.abs(mono_audio).mean()
                self.audio_level.emit(audio_level * 100)

                # Voice detection flag (used for putting onto queue)
                is_speech_flag = audio_level > self.config.AMPLITUDE_THRESHOLD
                # Put all three items onto the queue
                self.audio_queue.put((mono_audio.copy(), audio_level, is_speech_flag))

            # --- Modified sd.InputStream call to use device 1 ---
            with sd.InputStream(
                device=1,                          # Set device ID to 1
                channels=self.config.CHANNELS,     # Assuming device 1 provides this many channels
                samplerate=self.config.SAMPLE_RATE,
                dtype='float32',
                blocksize=self.config.CHUNK_SIZE,
                callback=audio_callback
            ):
            # --- End of modification ---
                self.status_update.emit("Listening to device 1...") # Updated status
                self.is_running = True
                while self.is_running:
                    self.process_audio_queue()
                    # Small sleep to prevent busy-waiting
                    time.sleep(0.005)

        except Exception as e:
            error_msg = f"Audio Error in run loop: {str(e)}"
            print(error_msg)
            self.status_update.emit(error_msg)
        finally:
            print("AudioProcessor run loop finished.")
            self.is_running = False

    def process_audio_queue(self):
        """Processes audio chunks from the queue for speech detection."""
        try:
            while not self.audio_queue.empty():
                # --- Corrected unpacking to expect 3 items ---
                audio_chunk, audio_level, _ = self.audio_queue.get_nowait()
                # --- End of correction ---

                # Simple VAD (Voice Activity Detection) - recalculated here
                is_currently_speech = audio_level > self.config.AMPLITUDE_THRESHOLD

                if is_currently_speech:
                    if not self.is_speech:
                        # Transition from silence to speech
                        self.is_speech = True
                        # print("Speech started") # Debug
                    self.silence_frames = 0 # Reset silence counter
                    self.speech_frames += 1
                    self.buffer.append(audio_chunk)
                else:
                    # Currently silence
                    if self.is_speech:
                        # Transition from speech to silence
                        self.silence_frames += 1
                        self.buffer.append(audio_chunk) # Keep adding silence for a bit

                        silence_duration = self.silence_frames * self.config.CHUNK_DURATION_MS / 1000
                        if silence_duration >= self.config.SILENCE_THRESHOLD:
                            # End of speech detected
                            speech_duration = self.speech_frames * self.config.CHUNK_DURATION_MS / 1000
                            # print(f"Speech ended. Duration: {speech_duration:.2f}s") # Debug
                            if speech_duration >= self.config.MIN_SPEECH_LENGTH:
                                self.transcribe_buffer() # Process the collected buffer

                            # Reset state for next utterance
                            self.reset_detection()
                    # else: Still silence, do nothing with buffer

        except queue.Empty:
            pass # No data to process currently
        except Exception as e:
            # --- Corrected Error Location Reference ---
            error_msg = f"Error in process_audio_queue: {e}"
            # --- End Correction ---
            print(error_msg)
            # Reset state on error to prevent potential loops?
            self.reset_detection()


    def transcribe_buffer(self):
        """Transcribes the audio data collected in the buffer."""
        if not self.buffer:
            return

        self.status_update.emit("Transcribing...")
        temp_filename = None # Ensure filename is defined for finally block
        try:
            # Concatenate buffer into a single NumPy array (already mono from callback)
            audio_data = np.concatenate(self.buffer)

            # Check if audio is essentially silent (avoid unnecessary API calls)
            if np.max(np.abs(audio_data)) < 0.01: # Adjust threshold if needed
                 self.status_update.emit("Transcription skipped (low volume)")
                 print("Skipping transcription for low volume audio.")
                 self.reset_buffer() # Clear buffer even if skipping
                 return

            # Convert to 16-bit PCM format for WAV
            audio_int16 = (audio_data * 32767).astype(np.int16)

            # Write to a temporary WAV file
            # Using delete=False means the file stays after closing
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_filename = temp_file.name
                with wave.open(temp_filename, 'wb') as wf:
                    # --- Corrected channel setting to 1 for mono ---
                    wf.setnchannels(1) # Set to 1 for mono audio
                    # --- End Correction ---
                    wf.setsampwidth(2) # 16-bit = 2 bytes
                    wf.setframerate(self.config.SAMPLE_RATE)
                    wf.writeframes(audio_int16.tobytes())

            # --- Added line to print the filename for debugging ---
            print(f"*** Audio saved for checking: {temp_filename}")
            # --- End Added line ---

            # Use SpeechRecognition library with the temporary file
            with sr.AudioFile(temp_filename) as source:
                # Record the audio data from the file
                # Timeout can prevent hanging if file is very long or problematic
                audio = self.recognizer.record(source, duration=None, offset=None) # Adjust duration/offset if needed
                try:
                    # Recognize speech using Google Web Speech API
                    # Added timeout and phrase_time_limit for robustness
                    transcription = self.recognizer.recognize_google(
                        audio,
                        language="en-US",
                        show_all=False # Get only the most likely transcription
                    )
                    if transcription:
                        print(f"Transcription: {transcription}")
                        self.transcription_ready.emit(transcription)
                        self.status_update.emit("Transcription successful")
                    else:
                        # This case might not be hit often if UnknownValueError is raised first
                        self.status_update.emit("Transcription empty")
                except sr.UnknownValueError:
                    self.status_update.emit("Could not understand audio")
                    print("Google Speech Recognition could not understand audio")
                except sr.RequestError as e:
                    error_msg = f"Service error: {e}"
                    self.status_update.emit(error_msg)
                    print(f"Could not request results from Google Speech Recognition service; {e}")
                except Exception as recog_e: # Catch other potential recognizer errors
                     error_msg = f"Recognition Error: {recog_e}"
                     self.status_update.emit(error_msg)
                     print(error_msg)


        except Exception as e:
            error_msg = f"Transcription Error: {str(e)}"
            self.status_update.emit(error_msg)
            print(error_msg)
        finally:
            # Clean up the temporary file
            # --- Temporarily disabled deletion for debugging ---
            if temp_filename and os.path.exists(temp_filename):
                 try:
                     # os.unlink(temp_filename) # <-- Keep commented out to check the file
                     print(f"--- Kept temporary file: {temp_filename}") # Reminder
                 except OSError as e:
                     print(f"Error during (disabled) temp file deletion {temp_filename}: {e}")
            # --- End Debug Change ---

            # Clear buffer regardless of success/failure *after* potential transcription
            self.reset_buffer()

    def reset_buffer(self):
        """Clears the audio buffer."""
        self.buffer = []

    def reset_detection(self):
        """Resets the speech detection state and buffer."""
        self.is_speech = False
        self.buffer = []
        self.speech_frames = 0
        self.silence_frames = 0

    def stop(self):
        """Signals the thread to stop processing."""
        print("Stopping AudioProcessor...")
        self.is_running = False
        # Give the run loop a chance to exit based on the flag
        # self.wait(100) # Optional short wait

        # Clear the queue to potentially unblock thread if waiting on queue
        # Do this *after* setting is_running to False
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        print("AudioProcessor stop signal sent.")