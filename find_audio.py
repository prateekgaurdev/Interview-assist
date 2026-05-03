import sounddevice as sd

def find_system_audio_device():
    devices = sd.query_devices()
    
    # Try to find Stereo Mix
    for i, dev in enumerate(devices):
        if "Stereo Mix" in dev["name"] and dev["max_input_channels"] > 0:
            return i
            
    # Fallback to default
    return None

if __name__ == "__main__":
    idx = find_system_audio_device()
    print(f"Found Device Index: {idx}")