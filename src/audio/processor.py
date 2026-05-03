import time
import queue
import numpy as np
import pyaudiowpatch as pyaudio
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
        p = pyaudio.PyAudio()
        try:
            device_index = None
            sample_rate = self.config.GEMINI_SAMPLE_RATE

            if getattr(self.config, 'USE_SYSTEM_AUDIO', False):
                # Setup WASAPI Loopback with loopback=True flag
                wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
                
                loopback_device = None
                if not default_speakers["isLoopbackDevice"]:
                    for loopback in p.get_loopback_device_info_generator():
                        if default_speakers["name"] in loopback["name"]:
                            loopback_device = loopback
                            break
                else:
                    loopback_device = default_speakers
                    
                if loopback_device:
                    device_index = loopback_device["index"]
                    sample_rate = int(loopback_device["defaultSampleRate"])
                    self.status_update.emit(f"Capturing System Audio: {loopback_device['name']}")
                    print(f"System Audio SR: {sample_rate}Hz")
                else:
                    self.status_update.emit("Loopback device not found! Falling back to Mic.")
            else:
                self.status_update.emit("Listening to Mic...")
                
            chunk_size = int(sample_rate * getattr(self.config, 'CHUNK_DURATION_MS', 100) / 1000)

            # Pre-calculate decimation indices for performance if downsampling is needed
            downsample_indices = None
            expected_audio_len = chunk_size * (2 if self.config.CHANNELS == 1 and device_index is not None and getattr(self.config, 'USE_SYSTEM_AUDIO', False) else 1)
            # Actually, audio_data length after stereo->mono conversion will be exactly frame_count
            if sample_rate != self.config.GEMINI_SAMPLE_RATE:
                downsample_indices = np.round(np.arange(0, chunk_size, sample_rate / self.config.GEMINI_SAMPLE_RATE)).astype(int)
                downsample_indices = downsample_indices[downsample_indices < chunk_size]

            def audio_callback(in_data, frame_count, time_info, status):
                if in_data:
                    # Convert bytes to numpy float32 array
                    audio_data = np.frombuffer(in_data, dtype=np.float32)
                    
                    # If stereo, convert to mono
                    if self.config.CHANNELS == 1 and audio_data.size > frame_count:
                        audio_data = np.mean(audio_data.reshape(-1, 2), axis=1)

                    # Downsample to 16000Hz if needed
                    if sample_rate != self.config.GEMINI_SAMPLE_RATE:
                        # Use precalculated indices if size matches, else fallback
                        if downsample_indices is not None and len(audio_data) == chunk_size:
                            audio_data = audio_data[downsample_indices]
                        else:
                            indices = np.round(np.arange(0, len(audio_data), sample_rate / self.config.GEMINI_SAMPLE_RATE)).astype(int)
                            indices = indices[indices < len(audio_data)]
                            audio_data = audio_data[indices]

                    # Calculate level for UI
                    level = np.abs(audio_data).mean()
                    self.audio_level.emit(level * 100)

                    # Convert to 16-bit PCM
                    audio_int16 = (audio_data * 32767).astype(np.int16)
                    self.audio_queue.put((audio_int16.tobytes(), level))
                
                return (in_data, pyaudio.paContinue)

            # PyAudio Stream
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=2 if device_index is not None else 1, # Loopback is usually stereo
                rate=sample_rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=chunk_size,
                stream_callback=audio_callback
            )

            self.is_running = True
            stream.start_stream()

            while self.is_running and stream.is_active():
                self.process_audio_queue()
                time.sleep(0.005)

            stream.stop_stream()
            stream.close()

        except Exception as e:
            error_msg = f"Audio Error in run loop: {str(e)}"
            print(error_msg)
            self.status_update.emit(error_msg)
        finally:
            p.terminate()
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
                        self.status_update.emit("Listening... (Audio detected)")
                        print(f"Audio detected (Level: {level:.4f})")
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
                                print(f"Audio capture finished. Duration: {speech_duration:.2f}s")
                                self.status_update.emit("Processing audio...")
                                self.audio_completed.emit(bytes(self.audio_buffer))
                            else:
                                print(f"Audio too short ({speech_duration:.2f}s), discarding.")
                                self.status_update.emit("Listening to system...")
                            
                            self.is_speaking = False
                            self.silence_start_time = None
                            self.audio_buffer.clear()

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