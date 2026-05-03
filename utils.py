# utils.py

import sys
import ctypes
from ctypes import wintypes
from PyQt5.QtCore import QTimer

def set_display_affinity(window, block_capture=True):
    """Attempts to set window display affinity to block screen capture (Windows only)."""
    if sys.platform != 'win32':
        return False

    try:
        # Constants for SetWindowDisplayAffinity
        WDA_NONE = 0x00000000
        WDA_EXCLUDEFROMCAPTURE = 0x00000011 # Requires Win 11 22H2+ (preferred)
        # WDA_MONITOR = 0x00000001 # Older flag, usually shows black

        desired_flag = WDA_EXCLUDEFROMCAPTURE
        affinity = desired_flag if block_capture else WDA_NONE
        flag_name = "EXCLUDEFROMCAPTURE"

        user32 = ctypes.windll.user32
        set_window_display_affinity = user32.SetWindowDisplayAffinity
        set_window_display_affinity.restype = wintypes.BOOL
        set_window_display_affinity.argtypes = [wintypes.HWND, wintypes.DWORD]

        # Ensure window handle is valid before calling
        hwnd = window.winId()
        if not hwnd:
             # Try getting handle again after a very short delay if first attempt failed
             # Use a lambda to capture the current 'window' and 'block_capture' state
             QTimer.singleShot(30, lambda w=window, b=block_capture: set_display_affinity(w, b))
             # print("Window handle not ready yet for affinity setting, retrying shortly.")
             return False # Indicate temporary failure

        hwnd_int = int(hwnd) # Cast to integer HWND
        success = set_window_display_affinity(hwnd_int, affinity)

        if success:
            # print(f"Display affinity set to {'BLOCK' if block_capture else 'NONE'} (using {flag_name}).")
            return True
        else:
            error_code = ctypes.get_last_error()
            print(f"Failed to set display affinity. Error code: {error_code}")
            if error_code == 87: # ERROR_INVALID_PARAMETER
                print(f"-> This might indicate the {flag_name} flag is not supported on this Windows version.")
            # Resetting to NONE might fail if the window is already destroyed
            if not block_capture and error_code != 0:
                 print("-> Info: Failed to reset display affinity (window might be closing).")
            return False # Indicate failure

    except AttributeError:
        print("Failed to load user32.dll or SetWindowDisplayAffinity function.")
        return False
    except Exception as e:
        print(f"Error setting display affinity: {e}")
        return False