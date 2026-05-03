from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QTextEdit)
from PyQt5.QtCore import Qt, QPoint, QTimer
from src.core.utils import set_display_affinity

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
    def __init__(self, app_palette, parent=None):
        super().__init__(parent)
        self.app_palette = app_palette # Store the palette
        self.setWindowTitle("Generated Code")
        self.setGeometry(200, 200, 800, 600) # Adjust position and size as needed

        # --- Add Stealth Window Flags ---
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)

        # --- Attempt to Apply Screen Capture Protection ---
        QTimer.singleShot(50, lambda: set_display_affinity(self, True))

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
        # self.code_display.setFont(QFont('Consolas', 11))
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

        # --- Add Mouse Dragging for Frameless Window ---
        self._old_pos = None

        layout.addWidget(self.code_display)
        self.setLayout(layout)

    def setCode(self, html_content):
        """Sets the HTML content in the code display."""
        self.code_display.setHtml(html_content)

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

    def closeEvent(self, event):
        """Hide the window and attempt reset affinity instead of closing."""
        print("Hiding Code Window and resetting affinity...")
        set_display_affinity(self, False) # Attempt to reset affinity
        self.hide()
        event.ignore()

    def forceClose(self):
        print("Force closing Code Window and resetting affinity...")
        set_display_affinity(self, False)
        super(CodeWindow, self).close()