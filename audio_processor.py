import time
import queue
import numpy as np
import sounddevice as sd
from PyQt5.QtCore import QThread, pyqtSignal

class AudioProcessor(QThread):
    # Emits complete PCM audio buffer when speech finishes (16-bit, mono, 16000Hz)
    audio_completed = pyqtSignal(bytes)
    status_update = pyqtSignal(str)
    audio_level = pyqtSignal(float)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.is_running = False
        self.audio_queue = queue.Queue()
        
        # VAD State
        self.is_speaking = False
        self.silence_start_time = None
        self.speech_start_time = None
        self.audio_buffer = bytearray()

    def run(self):
        print("AudioProcessor thread started")
        try:
            def audio_callback(indata, frames, time_info, status):
                # Calculate level for UI
                mono_audio = np.mean(indata, axis=1)
                audio_level = np.abs(mono_audio).mean()
                self.audio_level.emit(audio_level * 100)

                # Convert to 16-bit PCM format
                audio_int16 = (indata * 32767).astype(np.int16)
                
                # Put raw bytes and level onto the queue for VAD processing
                self.audio_queue.put((audio_int16.tobytes(), audio_level))

            with sd.InputStream(
                device=self.config.AUDIO_DEVICE_ID,
                channels=self.config.CHANNELS,
                samplerate=self.config.SAMPLE_RATE,
                dtype='float32',
                blocksize=self.config.CHUNK_SIZE,
                callback=audio_callback
            ):
                self.status_update.emit("Listening to mic...")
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
        """Processes audio chunks from the queue and applies simple VAD."""
        try:
            while not self.audio_queue.empty():
                chunk_bytes, level = self.audio_queue.get_nowait()
                
                current_time = time.time()
                is_currently_speaking = level > self.config.AMPLITUDE_THRESHOLD

                if is_currently_speaking:
                    if not self.is_speaking:
                        self.is_speaking = True
                        self.speech_start_time = current_time
                        self.audio_buffer.clear()
                        self.status_update.emit("Listening... (Speech detected)")
                        print(f"Speech detected (Level: {level:.4f})")
                    self.silence_start_time = None
                    self.audio_buffer.extend(chunk_bytes)
                else:
                    if self.is_speaking:
                        self.audio_buffer.extend(chunk_bytes)
                        if self.silence_start_time is None:
                            self.silence_start_time = current_time
                        elif current_time - self.silence_start_time > self.config.SILENCE_THRESHOLD:
                            # Silence duration exceeded threshold
                            speech_duration = current_time - self.speech_start_time
                            if speech_duration > self.config.MIN_SPEECH_LENGTH:
                                print(f"Speech finished. Duration: {speech_duration:.2f}s")
                                self.status_update.emit("Processing speech...")
                                self.audio_completed.emit(bytes(self.audio_buffer))
                            else:
                                print(f"Speech too short ({speech_duration:.2f}s), discarding.")
                                self.status_update.emit("Listening to mic...")
                            
                            self.is_speaking = False
                            self.silence_start_time = None
                            self.audio_buffer.clear()
                    # If not speaking, do nothing (ignore silence)

        except queue.Empty:
            pass
        except Exception as e:
            print(f"Error in process_audio_queue: {e}")

    def stop(self):
        """Signals the thread to stop processing."""
        print("Stopping AudioProcessor...")
        self.is_running = False
        
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        print("AudioProcessor stop signal sent.")
