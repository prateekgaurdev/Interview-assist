# main.py

import sys
import os
import traceback
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon

# Import local modules
from src.core.config import Config
from src.ui.main_window import MainWindow

def main():
    # Enable High DPI scaling for clearer UI
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)

    # Prevent app from exiting when the main window is hidden/closed via 'X'
    app.setQuitOnLastWindowClosed(False)

    # Load configuration
    config = Config()

    # Set a window icon (optional, shown briefly on some systems)
    icon_path = "icon.png"
    if os.path.exists(icon_path):
         app.setWindowIcon(QIcon(icon_path))
    else:
         print(f"App icon '{icon_path}' not found.")

    # Create and show the main window
    window = MainWindow(config)
    # Visibility (show/hide) is handled within MainWindow's initUI

    print("Starting Application Event Loop...")
    exit_code = app.exec_()
    print(f"Application exited with code {exit_code}.")
    sys.exit(exit_code)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # Log the fatal error
        print("------------------------------------------------------")
        print("FATAL ERROR during application startup or runtime:")
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Details: {e}")
        print("Traceback:")
        traceback.print_exc()
        print("------------------------------------------------------")

        # Attempt to show a GUI error message if possible
        try:
            # Check if QApplication object exists before creating QMessageBox
            if QApplication.instance():
                msg = QMessageBox()
                msg.setIcon(QMessageBox.Critical)
                msg.setText("A fatal error occurred.")
                msg.setInformativeText(f"{type(e).__name__}: {e}\n\nApplication will now exit.\nSee console for detailed traceback.")
                msg.setWindowTitle("Application Error")
                msg.exec_()
            else:
                # Fallback if GUI cannot be shown
                print("GUI not available to display error message.")
        except Exception as msg_e:
             print(f"Could not display GUI error message: {msg_e}")

        sys.exit(1) # Exit with error code