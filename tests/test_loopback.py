import sounddevice as sd

try:
    wasapi_index = None
    for i, api in enumerate(sd.query_hostapis()):
        if api['name'] == 'Windows WASAPI':
            wasapi_index = i
            break
            
    wasapi_info = sd.query_hostapis(wasapi_index)
    default_output = wasapi_info['default_output_device']
    print(f"Default WASAPI output: {default_output}")
    
    # Try opening it with loopback
    def callback(indata, frames, time, status):
        if status:
            print(status)

    with sd.InputStream(
        device=default_output,
        channels=2,
        samplerate=48000,
        extra_settings=sd.WasapiSettings(exclusive=False, loopback=True),
        callback=callback
    ):
        print("Successfully opened WASAPI loopback!")
except Exception as e:
    print(f"Error: {e}")