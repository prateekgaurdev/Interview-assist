# main_window.py

import sys
import os
import re
from datetime import datetime
from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QPushButton,
                           QTextEdit, QLabel, QComboBox, QHBoxLayout,
                           QSplitter, QProgressBar, QFontDialog,
                           QSystemTrayIcon, QMenu, QAction, QStyle,
                           QApplication, QMessageBox, QSizePolicy,QDialog)
from PyQt5.QtCore import Qt, QTimer, QPoint, QSize
from PyQt5.QtGui import QFont, QIcon, QCursor, QTextOption,QMovie
import random
import time
import os
os.environ["QT_LOGGING_RULES"] = "qt.qpa.fonts=false"

app = QApplication(sys.argv)
# Set default font
default_font = QFont("Arial", 10)  # or "Segoe UI" on Windows
app.setFont(default_font)

# --- Add Markdown and Pygments Imports ---
try:
    import markdown
    markdown_available = True
except ImportError:
    markdown_available = False
    print("Warning: 'Markdown' library not found. Formatting will be basic.")
    print("Install it: pip install Markdown")

try:
    from pygments import highlight, util as pygments_util
    from pygments.lexers import get_lexer_by_name, guess_lexer, TextLexer
    from pygments.formatters import HtmlFormatter
    pygments_available = True
except ImportError:
    pygments_available = False
    print("Warning: 'Pygments' library not found. Code syntax highlighting disabled.")
    print("Install it: pip install Pygments")

from config import Config
from audio_processor import AudioProcessor
from gemini_processor import GeminiProcessor, pillow_available, easyocr_available
from utils import set_display_affinity

# --- (Place this CodeWindow class definition after imports and before MainWindow) ---
# --- (Place this CodeWindow class definition after imports and before MainWindow) ---
class ContextDialog(QDialog):
    """Dialog to input context or Job Description."""
    def __init__(self, current_context, app_palette, parent=None):
        super().__init__(parent)
        self.app_palette = app_palette
        self.setWindowTitle("Align Context / JD")
        self.setGeometry(250, 250, 600, 400)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {self.app_palette['background']};
                border: 1px solid {self.app_palette['border']};
            }}
            QLabel {{
                color: {self.app_palette['foreground']};
                font-weight: bold;
            }}
        """)
        
        layout = QVBoxLayout(self)
        
        # Title bar
        title_bar_layout = QHBoxLayout()
        title_label = QLabel("Job Description / Context")
        title_bar_layout.addWidget(title_label)
        title_bar_layout.addStretch()
        
        self.exit_button = QPushButton("✕")
        self.exit_button.setFixedSize(30, 30)
        self.exit_button.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: #e06c75;
                font-weight: bold;
                font-size: 16px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: rgba(224, 108, 117, 0.2);
                border-radius: 15px;
            }}
        """)
        self.exit_button.clicked.connect(self.reject)
        title_bar_layout.addWidget(self.exit_button)
        layout.addLayout(title_bar_layout)
        
        # Text input
        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("Paste the Job Description or specific interview context here. The LLM will prioritize this information when answering.")
        self.text_input.setText(current_context)
        self.text_input.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border: 1px solid {self.app_palette['border']};
                border-radius: 4px;
                padding: 8px;
            }}
        """)
        layout.addWidget(self.text_input)
        
        # Buttons
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Save & Align")
        self.save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.app_palette['primary']};
                color: {self.app_palette['background']};
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #729cb3;
            }}
        """)
        self.save_btn.clicked.connect(self.accept)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border-radius: 4px;
                padding: 8px 16px;
            }}
        """)
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addStretch()
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.save_btn)
        layout.addLayout(btn_layout)
        
        self._old_pos = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._old_pos = event.globalPos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._old_pos:
            delta = QPoint(event.globalPos() - self._old_pos)
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self._old_pos = event.globalPos()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._old_pos = None
        super().mouseReleaseEvent(event)

    def get_context(self):
        return self.text_input.toPlainText()

class CodeWindow(QDialog):
    """A simple window to display formatted code with stealth features."""
    # --- MODIFIED: Added app_palette parameter ---
    def __init__(self, app_palette, parent=None):
        super().__init__(parent)
        self.app_palette = app_palette # Store the palette
        self.setWindowTitle("Generated Code")
        self.setGeometry(200, 200, 800, 600) # Adjust position and size as needed

        # --- Add Stealth Window Flags ---
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        # --- End Add Stealth Window Flags ---

        # --- Attempt to Apply Screen Capture Protection ---
        QTimer.singleShot(50, lambda: set_display_affinity(self, True))
        # --- End Screen Capture Protection ---

        # --- MODIFIED: Apply dark theme styling ---
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {self.app_palette['background']};
                border: 1px solid {self.app_palette['border']};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5) # Optional: Add small margins
        self.code_display = QTextEdit()
        self.code_display.setReadOnly(True)
        # Set font, can be customized further if needed
        self.code_display.setFont(QFont('Consolas', 11))
        self.code_display.setLineWrapMode(QTextEdit.WidgetWidth) # Use WidgetWidth for wrapping
        self.code_display.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.code_display.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) # Keep horizontal off

        # --- MODIFIED: Apply dark theme styling to QTextEdit ---
        self.code_display.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border: none; /* Remove border if dialog has one */
                padding: 10px; /* Add some padding inside the text area */
            }}
            QScrollBar:vertical {{
                width: 12px;
                background: {self.app_palette['code_bg']};
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {self.app_palette['scroll_handle']};
                min-height: 20px;
                border-radius: 4px;
            }}
             QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px; /* Hide arrows if desired */
             }}
             QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                 background: none;
             }}
        """)
        # --- End MODIFIED styling ---

        # --- Add Mouse Dragging for Frameless Window ---
        self._old_pos = None

        layout.addWidget(self.code_display)
        self.setLayout(layout)

    def setCode(self, html_content):
        """Sets the HTML content in the code display."""
        # The HTML content itself should ideally contain dark theme styles
        # (which format_gemini_response likely does via Pygments CSS)
        self.code_display.setHtml(html_content)

    # --- Mouse Event Handlers for Dragging (Unchanged) ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._old_pos = event.globalPos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._old_pos:
            delta = QPoint(event.globalPos() - self._old_pos)
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self._old_pos = event.globalPos()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._old_pos = None
        super().mouseReleaseEvent(event)
    # --- End Mouse Event Handlers ---

    # --- Close Event (Unchanged) ---
    def closeEvent(self, event):
        """Hide the window and attempt reset affinity instead of closing."""
        print("Hiding Code Window and resetting affinity...")
        set_display_affinity(self, False) # Attempt to reset affinity
        self.hide()
        event.ignore()

    # --- Force Close (Unchanged) ---
    def forceClose(self):
        print("Force closing Code Window and resetting affinity...")
        set_display_affinity(self, False)
        super(CodeWindow, self).close()

# --- END OF CodeWindow CLASS DEFINITION ---

class MainWindow(QMainWindow):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.is_listening = False
        self.audio_processor = None
        self.gemini_processor = None
        self.old_pos = None
        self.thinking_animation = QMovie('thinking.gif')
        self.thinking_label = QLabel(self)
        self.thinking_label.setAlignment(Qt.AlignCenter)
        self.api_key_valid = self.config.API_KEY and "YOUR_API_KEY" not in self.config.API_KEY
        
        # Debounce timer for answer streaming
        self.answer_update_timer = QTimer()
        self.answer_update_timer.setSingleShot(True)
        self.answer_update_timer.timeout.connect(self._render_current_answer)
        self.pending_answer_html = ""
        self.pending_answer_source = ""

        # Initialize theme colors
        self.app_palette = {
            'background': '#282c34',
            'foreground': '#abb2bf',
            'primary': '#61afef',
            'secondary': '#98c379',
            'accent': '#c678dd',
            'warning': '#e06c75',
            'code_bg': '#2d3139',
            'border': '#3c3f41',
            'scroll_handle': '#4b5263'
        }

        # Pygments initialization
        self.pygments_style = 'monokai'
        self.pygments_formatter = None
        self.pygments_css = ""
        self.code_window = None # Initialize code window reference
        if pygments_available:
            try:
                self.pygments_formatter = HtmlFormatter(style=self.pygments_style, cssclass="highlight", linenos=False)
                self.pygments_css = self.pygments_formatter.get_style_defs('.highlight')
            except Exception as e:
                print(f"Error initializing Pygments formatter: {e}")

        self.initUI()
        self.init_processors()

        if not self.api_key_valid:
            QMessageBox.warning(self, "API Key Error", 
                                "Gemini API Key is missing or invalid in config.py.\n"
                                "Please configure it to enable AI features.")
        if not markdown_available:
            QMessageBox.warning(self, "Dependency Warning",
                                 "'Markdown' library not found. Responses will not be formatted.")
        if not pygments_available:
            QMessageBox.warning(self, "Dependency Warning",
                                 "'Pygments' library not found. Code syntax highlighting is disabled.")

    def _show_thinking_animation(self):
        self.thinking_label.show()
        self.thinking_animation.start()
        
    def _hide_thinking_animation(self):
        self.thinking_animation.stop()
        self.thinking_label.hide()
        
    def display_answer_legacy(self, answer):
        pass # Replaced by the streaming display_answer below

    def initUI(self):
         # Add animation to layout

        # Central widget setup
        central_widget = QWidget()
        central_widget.setStyleSheet(f"""
            background-color: {self.app_palette['background']};
            color: {self.app_palette['foreground']};
        """)
        central_widget.mousePressEvent = self.windowMousePressEvent
        central_widget.mouseMoveEvent = self.windowMouseMoveEvent
        central_widget.mouseReleaseEvent = self.windowMouseReleaseEvent
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)
        
        # --- Custom Title Bar ---
        title_bar_layout = QHBoxLayout()
        title_bar_layout.setContentsMargins(0, 0, 0, 0)
        
        title_label = QLabel("Interviewer AI")
        title_label.setStyleSheet(f"color: {self.app_palette['foreground']}; font-weight: bold; font-size: 14px;")
        title_bar_layout.addWidget(title_label)
        
        title_bar_layout.addStretch()
        
        self.exit_button = QPushButton("✕")
        self.exit_button.setFixedSize(30, 30)
        self.exit_button.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: #e06c75;
                font-weight: bold;
                font-size: 16px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: rgba(224, 108, 117, 0.2);
                border-radius: 15px;
            }}
        """)
        self.exit_button.clicked.connect(self.force_exit)
        title_bar_layout.addWidget(self.exit_button)
        
        main_layout.addLayout(title_bar_layout)
        # ------------------------

        main_layout.addWidget(self.thinking_label)
        """Sets up the main window UI elements with enhanced styling"""
        self.setWindowTitle("Interview Assistant")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        QTimer.singleShot(50, lambda: set_display_affinity(self, True))
        self.setGeometry(100, 100, 1000, 800)  # Increased window size

        # Configure fonts
        self.app_font = QFont('Segoe UI', self.config.DEFAULT_FONT_SIZE)
        self.code_font = QFont('Consolas', self.config.DEFAULT_FONT_SIZE + 1)
        QApplication.setFont(self.app_font)

        

        # Sensitivity controls
        sensitivity_layout = QHBoxLayout()
        sensitivity_layout.addWidget(QLabel("Sensitivity:", styleSheet="color: #abb2bf;"))
        self.sensitivity_slider = QProgressBar()
        self.sensitivity_slider.setRange(10, 1000)
        self.sensitivity_slider.setValue(int(self.config.AMPLITUDE_THRESHOLD * 10000))
        self.sensitivity_slider.setTextVisible(False)
        self.sensitivity_slider.setFixedHeight(15)
        self.sensitivity_slider.setStyleSheet(f"""
            QProgressBar {{ 
                border: 1px solid {self.app_palette['border']}; 
                border-radius: 5px; 
                background-color: {self.app_palette['code_bg']};
            }}
            QProgressBar::chunk {{ 
                background-color: {self.app_palette['primary']}; 
                border-radius: 5px;
            }}
        """)
        sensitivity_layout.addWidget(self.sensitivity_slider)
        
        # Sensitivity buttons
        button_style = f"""
            QPushButton {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border-radius: 4px;
                padding: 4px 8px;
                border: 1px solid {self.app_palette['border']};
                min-width: 30px;
            }}
            QPushButton:hover {{
                background-color: #3d4149;
            }}
            QPushButton:pressed {{
                background-color: #34373d;
            }}
        """
        self.dec_sens_button = QPushButton("-")
        self.dec_sens_button.setStyleSheet(button_style)
        self.dec_sens_button.clicked.connect(self.decrease_sensitivity)
        self.inc_sens_button = QPushButton("+")
        self.inc_sens_button.setStyleSheet(button_style)
        self.inc_sens_button.clicked.connect(self.increase_sensitivity)
        sensitivity_layout.addWidget(self.dec_sens_button)
        sensitivity_layout.addWidget(self.inc_sens_button)
        main_layout.addLayout(sensitivity_layout)

        # Control buttons
        control_layout = QHBoxLayout()
        button_style = f"""
            QPushButton {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border-radius: 4px;
                padding: 8px 12px;
                min-width: 100px;
                border: 1px solid {self.app_palette['border']};
            }}
            QPushButton:hover {{
                background-color: #3d4149;
            }}
            QPushButton:pressed {{
                background-color: #34373d;
            }}
            QPushButton:disabled {{
                background-color: #2a2d32;
                color: #666666;
            }}
        """
        self.start_button = QPushButton("Start Listening")
        self.start_button.setStyleSheet(button_style.replace('code_bg', 'secondary'))
        self.start_button.clicked.connect(self.start_listening)
        
        self.stop_button = QPushButton("Stop")
        self.stop_button.setStyleSheet(button_style.replace('code_bg', 'warning'))
        self.stop_button.clicked.connect(self.stop_listening)
        self.stop_button.setEnabled(False)
        
        self.font_button = QPushButton("Font")
        self.font_button.setStyleSheet(button_style.replace('code_bg', 'primary'))
        self.font_button.clicked.connect(self.change_font_size)
        
        self.screenshot_button = QPushButton("Screen Text → Code")
        self.screenshot_button.setStyleSheet(button_style.replace('code_bg', 'accent'))
        self.screenshot_button.clicked.connect(self.analyze_screenshot_text)
        self.screenshot_deps_ok = pillow_available and easyocr_available
        if not self.screenshot_deps_ok:
            self.screenshot_button.setEnabled(False)
            
        self.context_button = QPushButton("JD / Context")
        self.context_button.setStyleSheet(button_style.replace('code_bg', 'primary'))
        self.context_button.clicked.connect(self.open_context_dialog)
        
        control_layout.addWidget(self.start_button)
        control_layout.addWidget(self.stop_button)
        control_layout.addWidget(self.font_button)
        control_layout.addWidget(self.screenshot_button)
        control_layout.addWidget(self.context_button)
        control_layout.addStretch(1)
        
        # Audio level bar
        self.audio_level_bar = QProgressBar()
        self.audio_level_bar.setRange(0, 100)
        self.audio_level_bar.setValue(0)
        self.audio_level_bar.setFixedWidth(120)
        self.audio_level_bar.setFixedHeight(15)
        self.audio_level_bar.setStyleSheet(f"""
            QProgressBar {{ 
                border: 1px solid {self.app_palette['border']}; 
                border-radius: 5px; 
                background-color: {self.app_palette['code_bg']};
            }}
            QProgressBar::chunk {{ 
                background-color: {self.app_palette['secondary']}; 
                border-radius: 5px;
            }}
        """)
        control_layout.addWidget(QLabel("Mic Level:", styleSheet="color: #abb2bf;"))
        control_layout.addWidget(self.audio_level_bar)
        main_layout.addLayout(control_layout)

        # Status label
        self.status_label = QLabel("Status: Ready")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(f"color: {self.app_palette['primary']}; font-weight: bold;")
        main_layout.addWidget(self.status_label)

        # Main content splitter
        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(8)
        splitter.setStyleSheet(f"""
            QSplitter::handle {{
                background: {self.app_palette['border']};
            }}
        """)

        # Transcription area
        transcription_widget = QWidget()
        transcription_layout = QVBoxLayout(transcription_widget)
        transcription_layout.setContentsMargins(0, 0, 0, 0)
        transcription_layout.setSpacing(6)
        
        transcription_label = QLabel("Input (Voice/Screenshot/Manual):")
        transcription_label.setStyleSheet(f"color: {self.app_palette['foreground']}; font-weight: bold;")
        transcription_layout.addWidget(transcription_label)
        
        text_edit_style = f"""
            QTextEdit {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border: 1px solid {self.app_palette['border']};
                border-radius: 4px;
                padding: 12px;
                font-family: {self.app_font.family()};
                font-size: {self.config.DEFAULT_FONT_SIZE + 1}pt;
            }}
            QScrollBar:vertical {{
                width: 12px;
                background: {self.app_palette['code_bg']};
            }}
            QScrollBar::handle:vertical {{
                background: {self.app_palette['scroll_handle']};
                min-height: 20px;
                border-radius: 4px;
            }}
        """
        
        self.transcription_text = QTextEdit()
        self.transcription_text.setReadOnly(True)
        self.transcription_text.setStyleSheet(text_edit_style)
        self.transcription_text.setPlaceholderText("Detected input will appear here...")
        transcription_layout.addWidget(self.transcription_text)
        
        # Manual input area
        manual_input_layout = QHBoxLayout()
        self.manual_input = QTextEdit()
        self.manual_input.setMaximumHeight(60)
        self.manual_input.setStyleSheet(text_edit_style)
        self.manual_input.setPlaceholderText("Type question manually...")
        
        self.submit_button = QPushButton("Submit")
        self.submit_button.setStyleSheet(button_style)
        self.submit_button.clicked.connect(self.submit_manual_input)
        manual_input_layout.addWidget(self.manual_input, 1)
        manual_input_layout.addWidget(self.submit_button)
        transcription_layout.addLayout(manual_input_layout)
        splitter.addWidget(transcription_widget)

        # Answer area
        answer_widget = QWidget()
        answer_layout = QVBoxLayout(answer_widget)
        answer_layout.setContentsMargins(0, 0, 0, 0)
        answer_layout.setSpacing(6)
        
        answer_label = QLabel("AI Response:")
        answer_label.setStyleSheet(f"color: {self.app_palette['foreground']}; font-weight: bold;")
        answer_layout.addWidget(answer_label)
        
        self.answer_text = QTextEdit()
        self.answer_text.setReadOnly(True)
        self.answer_text.setStyleSheet(text_edit_style)
        self.answer_text.setFont(self.code_font)
        # --- MODIFIED LINES START ---
        self.answer_text.setLineWrapMode(QTextEdit.WidgetWidth) # Enable word wrap
        self.answer_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) # Disable horizontal scroll
        # --- MODIFIED LINES END ---
        self.answer_text.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn) # Keep vertical scroll on
        self.answer_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        answer_layout.addWidget(self.answer_text)
        
        # Quick actions
        quick_actions_layout = QHBoxLayout()
        quick_actions_layout.addStretch(1)
        self.copy_button = QPushButton("Copy Answer")
        self.copy_button.setStyleSheet(button_style)
        self.copy_button.clicked.connect(self.copy_answer)
        quick_actions_layout.addWidget(self.copy_button)
        answer_layout.addLayout(quick_actions_layout)
        splitter.addWidget(answer_widget)

        splitter.setSizes([300, 500])
        main_layout.addWidget(splitter, 1)

        # History controls
        history_layout = QHBoxLayout()
        self.history_combo = QComboBox()
        self.history_combo.addItem("Session History")
        self.history_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                border: 1px solid {self.app_palette['border']};
                border-radius: 4px;
                padding: 4px 20px 4px 8px;
            }}
            QComboBox::drop-down {{ border: none; }}
            QComboBox QAbstractItemView {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                selection-background-color: {self.app_palette['primary']};
            }}
        """)
        self.history_combo.currentIndexChanged.connect(self.load_history_item)
        history_layout.addWidget(self.history_combo, 1)
        
        self.clear_history_button = QPushButton("Clear History")
        self.clear_history_button.setStyleSheet(button_style)
        self.clear_history_button.clicked.connect(self.clear_history)
        history_layout.addWidget(self.clear_history_button)
        
        self.save_session_button = QPushButton("Save Session")
        self.save_session_button.setStyleSheet(button_style)
        self.save_session_button.clicked.connect(self.save_session)
        history_layout.addWidget(self.save_session_button)
        main_layout.addLayout(history_layout)

        # Tray icon setup
        self.setup_tray_icon()

        # --- Initial State (Unchanged) ---
        if not self.api_key_valid:
            self.start_button.setEnabled(False)
            self.start_button.setToolTip("Requires valid Gemini API key in config.py")
            self.submit_button.setEnabled(False)
            self.submit_button.setToolTip("Requires valid Gemini API key in config.py")
            self.screenshot_button.setEnabled(False)
            if self.screenshot_deps_ok:
                 self.screenshot_button.setToolTip(self.screenshot_button.toolTip() + "\n(Requires valid Gemini API key)")

        if self.config.START_HIDDEN:
            QTimer.singleShot(100, self.hide_window)
        else:
            self.show()

     # --- Helper Function for Formatting ---
    def format_gemini_response(self, text):
        """Enhanced formatting for Gemini responses with proper code highlighting"""
        if not text:
            return ""

        html_parts = []
        font_size = self.answer_text.font().pointSize()

        base_css = f"""
        <style>
            body {{
                background-color: {self.app_palette['code_bg']};
                color: {self.app_palette['foreground']};
                font-family: {self.code_font.family()};
                font-size: {font_size}pt;
                line-height: 1.6;
                padding: 12px;
            }}
            h1, h2, h3 {{
                color: {self.app_palette['primary']};
                margin: 1em 0 0.5em 0;
            }}
            code {{
                background-color: {self.app_palette['background']};
                padding: 2px 4px;
                border-radius: 3px;
                font-size: 0.95em;
            }}
            pre {{
                background-color: {self.app_palette['background']};
                padding: 15px;
                border-radius: 6px;
                border: 1px solid {self.app_palette['border']};
                overflow-x: auto;
                margin: 1em 0;
                line-height: 1.4;
            }}
            .highlight {{
                background-color: {self.app_palette['background']};
                padding: 15px;
                border-radius: 6px;
            }}
            {self.pygments_css if pygments_available else ""}
        </style>
        """
        html_parts.append(base_css)


        if not markdown_available:
            escaped_text = text.replace('&', '&').replace('<', '<').replace('>', '>')
            html_parts.append(f"<pre><code>{escaped_text}</code></pre>")
            return "".join(html_parts)

        try:
            md_converter = markdown.Markdown(extensions=['fenced_code', 'extra'])
            code_block_pattern = re.compile(r'```(\w*)\n(.*?)```', re.DOTALL | re.MULTILINE)
            last_end = 0

            for match in code_block_pattern.finditer(text):
                start, end = match.span()
                lang = match.group(1).strip().lower() or 'text'
                code = match.group(2)

                non_code_part = text[last_end:start]
                html_parts.append(md_converter.convert(non_code_part))

                # Check pygments_available AND if formatter was successfully created
                if pygments_available and self.pygments_formatter:
                    try:
                        lexer = get_lexer_by_name(lang, stripall=True)
                    except pygments_util.ClassNotFound: # Use imported util
                        try:
                            lexer = guess_lexer(code)
                        except pygments_util.ClassNotFound: # Use imported util
                            lexer = TextLexer()
                    highlighted_code = highlight(code, lexer, self.pygments_formatter)
                    html_parts.append(highlighted_code)
                else:
                    escaped_code = code.replace('&', '&').replace('<', '<').replace('>', '>')
                    html_parts.append(f'<pre><code class="language-{lang}">{escaped_code}</code></pre>')

                last_end = end

            remaining_part = text[last_end:]
            html_parts.append(md_converter.convert(remaining_part))

            return "".join(html_parts)

        except Exception as e:
            print(f"Error formatting response: {e}")
            escaped_text = text.replace('&', '&').replace('<', '<').replace('>', '>')
            return f"{base_css}<p><b>Error formatting response:</b></p><pre><code>{escaped_text}</code></pre>"


    # --- Processor Initialization and Connections (Unchanged) ---
    def init_processors(self):
        if self.api_key_valid:
            self.gemini_processor = GeminiProcessor(self.config)
            self.gemini_processor.status_update.connect(self.update_status)
            self.gemini_processor.answer_ready.connect(self.display_answer)
            self.gemini_processor.transcription_ready.connect(self.process_transcription)
            self.gemini_processor.screenshot_processing_finished.connect(self.on_screenshot_processing_finished)
        else:
            self.update_status("Ready (Gemini API key missing)")

        try:
            self.audio_processor = AudioProcessor(self.config)
            self.audio_processor.status_update.connect(self.update_status)
            self.audio_processor.audio_level.connect(self.update_audio_level)
            if self.gemini_processor:
                # Connect raw audio chunk straight to Gemini Live WebSocket sender
                self.audio_processor.audio_completed.connect(self.gemini_processor.receive_audio_chunk)
        except Exception as e:
             print(f"Failed to initialize Audio Processor: {e}")
             self.update_status(f"Error initializing audio: {e}")
             self.start_button.setEnabled(False)
             self.start_button.setToolTip("Audio system initialization failed.")

    # --- Window Dragging Methods (Unchanged) ---
    def closeEvent(self, event):
        """Cleanly close the application."""
        print("Closing application...")
        self.stop_listening()
        event.accept()

    def force_exit(self):
        """Called by the custom exit button."""
        self.close()

    def windowMousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.old_pos = event.globalPos()
    def windowMouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.old_pos:
            delta = QPoint(event.globalPos() - self.old_pos)
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.old_pos = event.globalPos()
    def windowMouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.old_pos = None

    # --- Tray Icon Methods (Unchanged) ---
    def setup_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self)
        icon_path = "icon.png"
        if os.path.exists(icon_path):
            self.tray_icon.setIcon(QIcon(icon_path))
        else:
            print(f"Warning: Tray icon '{icon_path}' not found. Using default.")
            std_icon = getattr(QStyle, 'SP_ComputerIcon', QStyle.SP_DesktopIcon)
            self.tray_icon.setIcon(self.style().standardIcon(std_icon))
        tray_menu = QMenu()
        tray_menu.setStyleSheet("""
            QMenu { background-color: #282c34; color: #abb2bf; border: 1px solid #3c3f41; }
            QMenu::item:selected { background-color: #61afef; color: black; }
        """)
        self.show_action = QAction("Show", self)
        self.show_action.triggered.connect(self.show_window)
        tray_menu.addAction(self.show_action)
        self.hide_action = QAction("Hide", self)
        self.hide_action.triggered.connect(self.hide_window)
        tray_menu.addAction(self.hide_action)
        tray_menu.addSeparator()
        quit_action = QAction("Quit Interview Assistant", self)
        quit_action.triggered.connect(self.quit_app)
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.setToolTip("Interview Assistant")
        self.tray_icon.activated.connect(self.handle_tray_activation)
        self.show_action.setEnabled(self.config.START_HIDDEN)
        self.hide_action.setEnabled(not self.config.START_HIDDEN)
        self.tray_icon.show()
    def show_window(self):
        set_display_affinity(self, True)
        self.showNormal()
        self.activateWindow()
        self.show_action.setEnabled(False)
        self.hide_action.setEnabled(True)
    def hide_window(self):
        self.hide()
        self.show_action.setEnabled(True)
        self.hide_action.setEnabled(False)
    def handle_tray_activation(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            if self.isHidden(): self.show_window()
            else: self.hide_window()
        elif reason == QSystemTrayIcon.Trigger:
             self.tray_icon.contextMenu().popup(QCursor.pos())
    def quit_app(self):
        print("Quit action triggered.")
        self.cleanup_before_exit()
        QApplication.instance().quit()

    # --- UI Control Methods (Unchanged except analyze_screenshot_text placeholder) ---
    def increase_sensitivity(self):
        current = self.config.AMPLITUDE_THRESHOLD
        self.config.AMPLITUDE_THRESHOLD = max(0.001, current * 0.8)
        self.sensitivity_slider.setValue(int(self.config.AMPLITUDE_THRESHOLD * 10000))
        self.update_status(f"Sensitivity increased (Threshold: {self.config.AMPLITUDE_THRESHOLD:.4f})")
    def decrease_sensitivity(self):
        current = self.config.AMPLITUDE_THRESHOLD
        self.config.AMPLITUDE_THRESHOLD = min(0.1, current * 1.2)
        self.sensitivity_slider.setValue(int(self.config.AMPLITUDE_THRESHOLD * 10000))
        self.update_status(f"Sensitivity decreased (Threshold: {self.config.AMPLITUDE_THRESHOLD:.4f})")
    def submit_manual_input(self):
        text = self.manual_input.toPlainText().strip()
        if text and self.gemini_processor:
            self.transcription_text.setText(f"[Manual]: {text}")
            self.gemini_processor.process_text_query(text)
            self.manual_input.clear()
        elif not self.gemini_processor:
            self.update_status("Cannot submit: Gemini processor not ready.")
    def open_context_dialog(self):
        current_context = ""
        if self.gemini_processor:
            current_context = self.gemini_processor.additional_context
            
        dialog = ContextDialog(current_context, self.app_palette, self)
        if dialog.exec_() == QDialog.Accepted:
            new_context = dialog.get_context()
            if self.gemini_processor:
                self.gemini_processor.update_context(new_context)
                self.update_status("Context aligned successfully")

    def analyze_screenshot_text(self):
        # This method now primarily just triggers the process
        if not self.screenshot_deps_ok:
            # ... (handle missing deps) ...
            return
        if self.gemini_processor:
            self.update_status("Requesting screenshot text analysis...")
            self.screenshot_button.setEnabled(False)
            # Clear the main answer box? Optional, maybe not needed now.
            # self.answer_text.clear()
            self.transcription_text.setText("[Processing Screenshot with OCR...]")
            # This call now sets a flag internally in gemini_processor
            self.gemini_processor.process_screenshot_request()
        else:
            self.update_status("Cannot analyze: Gemini processor not ready.")

    def on_screenshot_processing_finished(self, extracted_text_or_error):
        if extracted_text_or_error.startswith("[Error:") or \
           extracted_text_or_error == "[No Text Found]" or \
           extracted_text_or_error == "[OCR Error]":
             self.transcription_text.setText(f"Screenshot OCR Result: {extracted_text_or_error}")
        else:
             self.transcription_text.setText(f"[Screen Text Extracted]:\n{extracted_text_or_error}")
        if self.screenshot_deps_ok:
            self.screenshot_button.setEnabled(True)
    def copy_answer(self):
        # Copy the underlying plain text, not the HTML
        clipboard = QApplication.clipboard()
        clipboard.setText(self.answer_text.toPlainText())
        self.update_status("Answer copied to clipboard")
    def change_font_size(self):
        font, ok = QFontDialog.getFont(QApplication.font(), self, "Select Font")
        if ok:
            self.app_font = font
            QApplication.setFont(font)
            # Update answer text font size immediately if needed (HTML CSS uses it now)
            self.display_answer(self.answer_text.toPlainText()) # Re-render with new font size in CSS
            self.update_status(f"Font set to {font.family()} {font.pointSize()}pt")

    # --- Core Logic Methods (display_answer modified) ---
    def start_listening(self):
        if self.is_listening or not self.audio_processor:
            print("Cannot start listening: Already listening or audio processor not ready.")
            return
        print("Starting listening...")
        try:
            if self.gemini_processor and not self.gemini_processor.isRunning():
                self.gemini_processor.start()
            self.audio_level_bar.setValue(0)
            self.audio_processor.start()
            self.is_listening = True
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
        except Exception as e:
             self.update_status(f"Failed to start audio thread: {e}")
             print(f"Failed to start audio processor thread: {e}")
             self.is_listening = False
             self.start_button.setEnabled(True)
             self.stop_button.setEnabled(False)
    def stop_listening(self):
        if not self.is_listening or not self.audio_processor: return
        print("Stopping listening...")
        self.audio_processor.stop()
        if self.gemini_processor:
            self.gemini_processor.stop()
        self.is_listening = False
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.update_status("Stopped")
        self.audio_level_bar.setValue(0)
    def update_status(self, status):
        self.status_label.setText(f"Status: {status}")
    def update_audio_level(self, level):
        self.audio_level_bar.setValue(int(level))
    def process_transcription(self, text):
        self.transcription_text.setText(f"[User / Input]:\n{text}")
        # Note: We NO LONGER call self.gemini_processor.process_text_query(text) here
        # Because the audio was ALREADY streamed to Gemini Live natively. 
        # Calling process_text_query would double-send the prompt.

    # --- Modified display_answer ---
    def display_answer(self, answer, source):
        """Buffers the answer to prevent UI freeze and starts a render timer."""
        if not answer:
            self.answer_text.clear()
            return
            
        # Format the raw answer text using the helper function
        self.pending_answer_html = self.format_gemini_response(answer)
        self.pending_answer_source = source
        
        # Debounce the UI render to 100ms
        if not self.answer_update_timer.isActive():
            self.answer_update_timer.start(100)
            
        # We also need to add it to history, but we should do that ONLY 
        # when the turn is fully complete. Since we don't know that here, 
        # we update the combo box if it's the last history item.
        if self.gemini_processor:
            history = self.gemini_processor.get_history()
            if history:
                last_item = history[-1]
                if "question" in last_item and last_item.get("answer") == answer:
                    question = last_item["question"]
                    timestamp = datetime.now().strftime("%H:%M")
                    display_question = question[:40].replace('\n', ' ') + ('...' if len(question) > 40 else '')
                    history_item_text = f"{timestamp}: {display_question}"
                    
                    is_new_history = True
                    if self.history_combo.count() > 0:
                        if self.history_combo.itemText(self.history_combo.count() - 1) == history_item_text:
                            is_new_history = False
                    if is_new_history:
                         self.history_combo.addItem(history_item_text)

    def _render_current_answer(self):
        """Actually renders the HTML to the UI to avoid flickering."""
        source = self.pending_answer_source
        html_content = self.pending_answer_html
        
        if source == 'screenshot':
            if self.code_window is None:
                self.code_window = CodeWindow(self.app_palette, self)
            self.code_window.setCode(html_content)
            self.code_window.show()
            self.code_window.raise_()
            self.code_window.activateWindow()
        else:
            # Maintain scroll to bottom
            scrollbar = self.answer_text.verticalScrollBar()
            is_at_bottom = scrollbar.value() >= scrollbar.maximum() - 10
            
            self.answer_text.setHtml(html_content)
            
            if is_at_bottom:
                scrollbar.setValue(scrollbar.maximum())

    # --- End Modified display_answer ---

    # --- History Methods (Unchanged) ---
    def load_history_item(self, index):
        if index == 0 or not self.gemini_processor: return
        history_index = index - 1
        history = self.gemini_processor.get_history()
        if 0 <= history_index < len(history):
            history_item = history[history_index]
            if "question" in history_item:
                self.transcription_text.setText(history_item["question"])
                # Display the stored raw answer using the formatter
                self.display_answer(history_item.get("answer", ""))
                self.update_status(f"Loaded history item {index}")
            else:
                self.update_status(f"Cannot load item {index}: Invalid format.")
                self.history_combo.setCurrentIndex(0)
    def clear_history(self):
        if self.gemini_processor:
            self.gemini_processor.clear_history()
        self.history_combo.clear()
        self.history_combo.addItem("Interview History")
        self.transcription_text.clear()
        self.answer_text.clear()
        self.update_status("History cleared")
    def save_session(self):
        history_to_save = []
        if self.gemini_processor:
             history_to_save = self.gemini_processor.get_history()
        if not history_to_save:
            self.update_status("No history to save")
            return
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"interview_session_{timestamp}.txt"
            with open(filename, "w", encoding='utf-8') as f:
                f.write("INTERVIEW PRACTICE SESSION\n")
                f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                for i, item in enumerate(history_to_save, 1):
                    q = item.get('question', '[Question Missing]')
                    a = item.get('answer', '[Answer Missing]') # Save raw answer
                    f.write(f"Q{i}: {q}\n\n")
                    f.write(f"A{i}: {a}\n\n")
                    f.write("-" * 50 + "\n\n")
            self.update_status(f"Session saved to {filename}")
        except Exception as e:
            self.update_status(f"Error saving session: {str(e)}")
            print(f"Error saving session: {e}")
            QMessageBox.warning(self, "Save Error", f"Could not save session:\n{e}")

    # --- Cleanup and Exit (Unchanged) ---
    def cleanup_before_exit(self):
        print("Cleaning up resources...")
        if self.is_listening and self.audio_processor:
            self.stop_listening()
            if self.audio_processor.isRunning():
                 print("Waiting for AudioProcessor to finish...")
                 if not self.audio_processor.wait(1000):
                      print("Warning: Audio processor did not stop cleanly.")
        if self.gemini_processor and self.gemini_processor.isRunning():
            print("Stopping Gemini processor...")
            self.gemini_processor.stop()
            print("Waiting for GeminiProcessor to finish...")
            if not self.gemini_processor.wait(1500):
                 print("Warning: Gemini processor did not stop cleanly.")
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.hide()
        
        if self.code_window:
             print("Closing code window...")
             self.code_window.close() # P
        print("Resetting display affinity...")
        set_display_affinity(self, False)
        print("Cleanup finished.")
    def closeEvent(self, event):
        print("Close event triggered -> Hiding window.")
        self.hide_window()
        event.ignore()