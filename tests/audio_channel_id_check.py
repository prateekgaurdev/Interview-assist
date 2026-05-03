import sounddevice as sd
devices = sd.query_devices()
for i, dev in enumerate(devices):
    print(f"Device {i}: {dev['name']}")
    print(f"  API: {dev['hostapi']} (0=MME, 1=WASAPI, 2=ASIO, 3=WDM-KS)")
    print(f"  Max Input Channels: {dev['max_input_channels']}")
    print("-" * 40)