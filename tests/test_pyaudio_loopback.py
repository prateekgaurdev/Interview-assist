import pyaudiowpatch as pyaudio

def test_loopback():
    p = pyaudio.PyAudio()
    
    # Find default WASAPI loopback
    wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
    default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
    
    if not default_speakers["isLoopbackDevice"]:
        for loopback in p.get_loopback_device_info_generator():
            if default_speakers["name"] in loopback["name"]:
                default_speakers = loopback
                break
    
    print(f"Found Loopback: {default_speakers['name']} (SR: {default_speakers['defaultSampleRate']})")
    p.terminate()

if __name__ == "__main__":
    test_loopback()