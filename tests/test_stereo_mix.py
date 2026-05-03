import sounddevice as sd

devices = sd.query_devices()
stereo_mix_idx = None
for i, dev in enumerate(devices):
    if "Stereo Mix" in dev["name"] and dev["max_input_channels"] > 0:
        stereo_mix_idx = i
        break

if stereo_mix_idx is not None:
    print(f"Found Stereo Mix at index {stereo_mix_idx}: {devices[stereo_mix_idx]['name']}")
    for sr in [16000, 44100, 48000]:
        try:
            with sd.InputStream(device=stereo_mix_idx, channels=1, samplerate=sr):
                print(f"Success opening at {sr}Hz!")
        except Exception as e:
            print(f"Failed at {sr}Hz: {e}")
else:
    print("Stereo Mix not found.")