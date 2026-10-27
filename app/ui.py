"""
JarvisAI - Desktop Graphical User Interface (PySide6)
Features a modern JARVIS HUD aesthetic with dark navy/black tones,
neon cyan accents, animated Arc Reactor widget, thread-safe asynchronous
processing, speech recognition with hardware auto-selection, and settings modal.
"""

from __future__ import annotations

import datetime
import logging
import math
import os
import sys
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import (
    QObject,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QIcon,
    QKeyEvent,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
    QGroupBox,
)

from app.assistant import AssistantResponse, JarvisAssistant
from app.language import SUPPORTED_LANGUAGES
from app.settings import AppConfig, get_default_approved_apps
from app.voice_input import VoiceInputManager, check_speech_recognition_available, get_best_microphone_index
from app.voice_output import VoiceOutputManager

logger = logging.getLogger("JarvisAI.UI")

# ==============================================================================
# Theme & Stylesheet Definition
# ==============================================================================
JARVIS_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #070B14;
    color: #E2E8F0;
    font-family: 'Segoe UI', -apple-system, Roboto, sans-serif;
}

QWidget {
    background-color: transparent;
    color: #E2E8F0;
    font-size: 13px;
}

#HeaderBar {
    background-color: #0B1120;
    border-bottom: 1px solid #1E293B;
    padding: 8px 16px;
}

#ControlPanel {
    background-color: #0B1120;
    border-right: 1px solid #1E293B;
}

#ChatContainer {
    background-color: #070B14;
}

#StatusBadge {
    background-color: #0F172A;
    border: 1px solid #00E5FF;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 11px;
    letter-spacing: 1px;
    color: #00E5FF;
}

QPushButton {
    background-color: #0F172A;
    color: #38BDF8;
    border: 1px solid #1E3A8A;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #1E293B;
    border-color: #00E5FF;
    color: #00E5FF;
}

QPushButton:pressed {
    background-color: #0369A1;
    color: #FFFFFF;
}

QPushButton:disabled {
    background-color: #0B1120;
    border-color: #1E293B;
    color: #475569;
}

QPushButton#PrimaryButton {
    background-color: #0284C7;
    color: #FFFFFF;
    border: 1px solid #38BDF8;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #00E5FF;
    color: #070B14;
    border-color: #FFFFFF;
}

QPushButton#ListenButtonActive {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #F87171;
    font-weight: 600;
}

QLineEdit {
    background-color: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 6px;
    padding: 8px 12px;
    color: #F8FAFC;
    selection-background-color: #0284C7;
}

QLineEdit:focus {
    border: 1px solid #00E5FF;
    background-color: #0B132B;
}

QScrollBar:vertical {
    border: none;
    background: #070B14;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #1E293B;
    min-height: 20px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #0284C7;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QTabWidget::pane {
    border: 1px solid #1E293B;
    background-color: #0B1120;
    border-radius: 6px;
}

QTabBar::tab {
    background: #070B14;
    color: #94A3B8;
    border: 1px solid #1E293B;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}

QTabBar::tab:selected {
    background: #0B1120;
    color: #00E5FF;
    border-bottom: 2px solid #00E5FF;
}

QTableWidget {
    background-color: #070B14;
    border: 1px solid #1E293B;
    gridline-color: #1E293B;
    color: #E2E8F0;
}

QHeaderView::section {
    background-color: #0F172A;
    color: #38BDF8;
    padding: 4px;
    border: 1px solid #1E293B;
    font-weight: 600;
}
"""


# ==============================================================================
# Custom Animated Arc Reactor Widget
# ==============================================================================
class ArcReactorWidget(QWidget):
    """
    Renders an Iron-Man inspired circular Arc Reactor animation.
    Spins, pulses, and alters color themes dynamically based on assistant status.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMinimumSize(180, 180)
        self.setMaximumSize(220, 220)
        self._status = "Idle"
        self._angle = 0.0
        self._pulse = 0.0
        self._pulse_direction = 1

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate_step)
        self._timer.start(33)

    def set_status(self, status: str) -> None:
        self._status = status
        self.update()

    def _animate_step(self) -> None:
        speed = 1.5
        if self._status == "Listening":
            speed = 4.0
        elif self._status == "Thinking":
            speed = 6.0
        elif self._status == "Speaking":
            speed = 3.0

        self._angle = (self._angle + speed) % 360.0

        self._pulse += 0.03 * self._pulse_direction
        if self._pulse > 1.0:
            self._pulse = 1.0
            self._pulse_direction = -1
        elif self._pulse < 0.0:
            self._pulse = 0.0
            self._pulse_direction = 1

        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        width = self.width()
        height = self.height()
        side = min(width, height)
        cx = width / 2.0
        cy = height / 2.0
        radius = (side / 2.0) - 10.0

        if self._status == "Error":
            primary = QColor(255, 60, 60)
            glow = QColor(255, 20, 20, 60)
            core = QColor(255, 120, 120)
        elif self._status == "Listening":
            primary = QColor(0, 255, 240)
            glow = QColor(0, 229, 255, 80)
            core = QColor(200, 255, 255)
        elif self._status == "Thinking":
            primary = QColor(255, 200, 0)
            glow = QColor(255, 180, 0, 70)
            core = QColor(255, 240, 180)
        elif self._status == "Speaking":
            primary = QColor(0, 180, 255)
            glow = QColor(0, 160, 255, 90)
            core = QColor(180, 240, 255)
        else:  # Idle
            primary = QColor(0, 229, 255)
            glow = QColor(0, 140, 255, 40)
            core = QColor(160, 240, 255)

        # 1. Background radial glow
        bg_glow = QRadialGradient(cx, cy, radius)
        bg_glow.setColorAt(0.0, glow)
        bg_glow.setColorAt(0.7, QColor(glow.red(), glow.green(), glow.blue(), 10))
        bg_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(bg_glow))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # 2. Outer boundary ring
        painter.setPen(QPen(primary, 2.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # 3. Rotating segmented arc tracks
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle)

        num_segments = 12
        seg_pen = QPen(primary, 3.0)
        seg_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(seg_pen)

        track_radius = radius - 8.0
        arc_len = 16.0
        for i in range(num_segments):
            start_deg = i * (360.0 / num_segments)
            painter.drawArc(
                QRectF(-track_radius, -track_radius, track_radius * 2, track_radius * 2),
                int(start_deg * 16),
                int(arc_len * 16),
            )

        # 4. Counter-rotating inner ring
        painter.rotate(-self._angle * 2.2)
        inner_track = radius * 0.65
        inner_pen = QPen(primary, 1.5, Qt.DashLine)
        painter.setPen(inner_pen)
        painter.drawEllipse(QPointF(0, 0), inner_track, inner_track)

        cell_pen = QPen(primary, 2.0)
        painter.setPen(cell_pen)
        for i in range(6):
            deg = i * 60.0
            rad = math.radians(deg)
            r1 = inner_track * 0.7
            r2 = inner_track * 0.95
            x1 = r1 * math.cos(rad)
            y1 = r1 * math.sin(rad)
            x2 = r2 * math.cos(rad)
            y2 = r2 * math.sin(rad)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        painter.restore()

        # 5. Core energy node
        pulse_r = (radius * 0.32) + (self._pulse * 4.0)
        core_grad = QRadialGradient(cx, cy, pulse_r)
        core_grad.setColorAt(0.0, core)
        core_grad.setColorAt(0.6, primary)
        core_grad.setColorAt(1.0, QColor(0, 0, 0, 0))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(core_grad))
        painter.drawEllipse(QPointF(cx, cy), pulse_r, pulse_r)

        # 6. Inner glass ring
        painter.setPen(QPen(QColor(255, 255, 255, 180), 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), pulse_r * 0.55, pulse_r * 0.55)


# ==============================================================================
# Chat Bubble / Message Widget
# ==============================================================================
class ChatMessageWidget(QFrame):
    """Displays a single user or assistant chat card with timestamps and styling."""

    def __init__(self, sender: str, text: str, is_ai: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(2)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        now = datetime.datetime.now().strftime("%I:%M %p").lstrip("0")
        is_user = (sender.lower() == "user")

        if is_user:
            sender_label = QLabel("YOU")
            sender_label.setStyleSheet("color: #38BDF8; font-weight: bold; font-size: 11px;")
        else:
            tag = "JARVIS - AI" if is_ai else "JARVIS"
            sender_label = QLabel(tag)
            sender_label.setStyleSheet("color: #00E5FF; font-weight: bold; font-size: 11px;")

        time_label = QLabel(now)
        time_label.setStyleSheet("color: #64748B; font-size: 10px;")
        header_layout.addWidget(sender_label)
        header_layout.addSpacing(6)
        header_layout.addWidget(time_label)
        header_layout.addStretch()

        layout.addLayout(header_layout)

        content_box = QTextBrowser()
        content_box.setOpenExternalLinks(True)
        content_box.setMarkdown(text)
        content_box.document().setTextWidth(600)
        content_box.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content_box.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        if is_user:
            card_style = """
                QTextBrowser {
                    background-color: #0F172A;
                    border: 1px solid #1E293B;
                    border-radius: 8px;
                    padding: 8px 12px;
                    color: #F8FAFC;
                    font-size: 13px;
                }
            """
        else:
            card_style = """
                QTextBrowser {
                    background-color: #091322;
                    border: 1px solid #0E3558;
                    border-left: 3px solid #00E5FF;
                    border-radius: 8px;
                    padding: 8px 12px;
                    color: #E2E8F0;
                    font-size: 13px;
                }
            """
        content_box.setStyleSheet(card_style)

        doc_height = int(content_box.document().size().height()) + 24
        content_box.setFixedHeight(max(40, min(doc_height, 450)))
        layout.addWidget(content_box)


# ==============================================================================
# Robust Asynchronous Thread for Processing Commands
# ==============================================================================
class AssistantTaskThread(QThread):
    """
    Independent QThread that executes assistant directives in the background
    without freezing the PySide6 GUI thread or being vulnerable to GC drops.
    """

    response_ready = Signal(object)

    def __init__(self, assistant: JarvisAssistant, query: str):
        super().__init__()
        self.assistant = assistant
        self.query = query

    def run(self) -> None:
        try:
            resp = self.assistant.process_message(self.query)
            self.response_ready.emit(resp)
        except Exception as e:
            logger.exception("Error processing directive")
            fallback = AssistantResponse(
                text=f"An error occurred while executing directive: {e}",
                spoken_text="An error occurred while executing the directive, Sir.",
                action="error",
                success=False,
            )
            self.response_ready.emit(fallback)


# ==============================================================================
# Settings Dialog
# ==============================================================================
class SettingsDialog(QDialog):
    """Configuration modal for voice, speech synthesizer, AI provider, and apps."""

    def __init__(self, config: AppConfig, voice_input_mgr: VoiceInputManager, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.config = config
        self.voice_input_mgr = voice_input_mgr
        self.setWindowTitle("JARVIS - System Configuration")
        self.resize(600, 530)
        self.setModal(True)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        tabs = QTabWidget()
        main_layout.addWidget(tabs)

        tabs.addTab(self._build_voice_tab(), "Audio & Voice")
        tabs.addTab(self._build_ai_tab(), "AI Intelligence")
        tabs.addTab(self._build_apps_tab(), "Approved Apps")

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save_and_close)
        btn_layout.addWidget(save_btn)

        main_layout.addLayout(btn_layout)

    def _build_voice_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(14)

        self.voice_enabled_cb = QCheckBox("Enable Spoken Voice Replies (Windows Speech Synthesizer)")
        self.voice_enabled_cb.setChecked(self.config.voice.enabled)
        layout.addWidget(self.voice_enabled_cb)

        # Rate
        rate_layout = QHBoxLayout()
        rate_layout.addWidget(QLabel("Speech Rate (Speed):"))
        self.rate_slider = QSlider(Qt.Horizontal)
        self.rate_slider.setRange(100, 280)
        self.rate_slider.setValue(self.config.voice.rate)
        self.rate_val_lbl = QLabel(f"{self.config.voice.rate} wpm")
        self.rate_slider.valueChanged.connect(lambda v: self.rate_val_lbl.setText(f"{v} wpm"))
        rate_layout.addWidget(self.rate_slider)
        rate_layout.addWidget(self.rate_val_lbl)
        layout.addLayout(rate_layout)

        # Volume
        vol_layout = QHBoxLayout()
        vol_layout.addWidget(QLabel("Speech Volume:"))
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(int(self.config.voice.volume * 100))
        self.vol_val_lbl = QLabel(f"{int(self.config.voice.volume * 100)}%")
        self.vol_slider.valueChanged.connect(lambda v: self.vol_val_lbl.setText(f"{v}%"))
        vol_layout.addWidget(self.vol_slider)
        vol_layout.addWidget(self.vol_val_lbl)
        layout.addLayout(vol_layout)

        # Voice Synthesizer
        voice_layout = QHBoxLayout()
        voice_layout.addWidget(QLabel("Voice Selection:"))
        self.voice_combo = QComboBox()
        self.voices = VoiceOutputManager.get_available_voices()
        for v in self.voices:
            self.voice_combo.addItem(v["name"], v["id"])
        voice_layout.addWidget(self.voice_combo)
        layout.addLayout(voice_layout)

        # Microphone Selection
        mic_layout = QHBoxLayout()
        mic_layout.addWidget(QLabel("Microphone Device:"))
        self.mic_combo = QComboBox()
        microphones = VoiceInputManager.get_microphones()
        best_mic_idx = self.voice_input_mgr.get_device_index()
        selected_combo_idx = 0

        for i, mic in enumerate(microphones):
            is_best = (mic["index"] == best_mic_idx)
            tag = " (Recommended Physical Mic)" if is_best else ""
            self.mic_combo.addItem(f"[{mic['index']}] {mic['name']}{tag}", mic["index"])
            if is_best:
                selected_combo_idx = i

        if microphones:
            self.mic_combo.setCurrentIndex(selected_combo_idx)
        else:
            self.mic_combo.addItem("Default System Microphone", None)

        mic_layout.addWidget(self.mic_combo)
        layout.addLayout(mic_layout)

        # Voice Input Language Selection
        lang_layout = QHBoxLayout()
        lang_layout.addWidget(QLabel("Voice Input Language:"))
        self.speech_lang_combo = QComboBox()
        cur_lang = getattr(self.config.voice, "language", "en-US")
        sel_lang_idx = 0
        for i, (name, code) in enumerate(SUPPORTED_LANGUAGES):
            self.speech_lang_combo.addItem(name, code)
            if code == cur_lang:
                sel_lang_idx = i
        self.speech_lang_combo.setCurrentIndex(sel_lang_idx)
        lang_layout.addWidget(self.speech_lang_combo)
        layout.addLayout(lang_layout)

        # Test Voice Button
        test_btn = QPushButton("Test Spoken Output")
        test_btn.clicked.connect(self._test_speech)
        layout.addWidget(test_btn)

        layout.addStretch()
        return widget

    def _test_speech(self) -> None:
        try:
            from app.voice_output import VoiceOutputManager
            test_tts = VoiceOutputManager(
                rate=self.rate_slider.value(),
                volume=self.vol_slider.value() / 100.0,
                voice_id=self.voice_combo.currentData() or "",
            )
            test_tts.speak("Jarvis speech synthesis online and fully operational, Sir.")
        except Exception as e:
            QMessageBox.warning(self, "Voice Test", f"Failed to test speech: {e}")

    def _build_ai_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)

        self.ai_enabled_cb = QCheckBox("Enable Optional AI Intelligence (LLM)")
        self.ai_enabled_cb.setChecked(self.config.ai.enabled)
        layout.addWidget(self.ai_enabled_cb)

        prov_layout = QHBoxLayout()
        prov_layout.addWidget(QLabel("AI Provider:"))
        self.provider_combo = QComboBox()
        self.provider_combo.addItem("Google Gemini (Recommended)", "gemini")
        self.provider_combo.addItem("OpenAI (ChatGPT)", "openai")
        if self.config.ai.provider == "openai":
            self.provider_combo.setCurrentIndex(1)
        else:
            self.provider_combo.setCurrentIndex(0)
        prov_layout.addWidget(self.provider_combo)
        layout.addLayout(prov_layout)

        gemini_box = QGroupBox("Google Gemini Settings")
        g_layout = QVBoxLayout(gemini_box)
        g_key_layout = QHBoxLayout()
        g_key_layout.addWidget(QLabel("Gemini API Key:"))
        self.gemini_key_edit = QLineEdit()
        self.gemini_key_edit.setEchoMode(QLineEdit.Password)
        self.gemini_key_edit.setText(self.config.ai.gemini_api_key)
        self.gemini_key_edit.setPlaceholderText("Enter API key or leave in .env")
        g_key_layout.addWidget(self.gemini_key_edit)

        show_g_btn = QPushButton("Show")
        show_g_btn.setFixedWidth(55)
        show_g_btn.clicked.connect(lambda: self._toggle_echo(self.gemini_key_edit, show_g_btn))
        g_key_layout.addWidget(show_g_btn)
        g_layout.addLayout(g_key_layout)

        g_model_layout = QHBoxLayout()
        g_model_layout.addWidget(QLabel("Gemini Model:"))
        self.gemini_model_edit = QLineEdit(self.config.ai.gemini_model)
        g_model_layout.addWidget(self.gemini_model_edit)
        g_layout.addLayout(g_model_layout)
        layout.addWidget(gemini_box)

        openai_box = QGroupBox("OpenAI Settings")
        o_layout = QVBoxLayout(openai_box)
        o_key_layout = QHBoxLayout()
        o_key_layout.addWidget(QLabel("OpenAI API Key:"))
        self.openai_key_edit = QLineEdit()
        self.openai_key_edit.setEchoMode(QLineEdit.Password)
        self.openai_key_edit.setText(self.config.ai.openai_api_key)
        self.openai_key_edit.setPlaceholderText("Enter API key or leave in .env")
        o_key_layout.addWidget(self.openai_key_edit)

        show_o_btn = QPushButton("Show")
        show_o_btn.setFixedWidth(55)
        show_o_btn.clicked.connect(lambda: self._toggle_echo(self.openai_key_edit, show_o_btn))
        o_key_layout.addWidget(show_o_btn)
        o_layout.addLayout(o_key_layout)

        o_model_layout = QHBoxLayout()
        o_model_layout.addWidget(QLabel("OpenAI Model:"))
        self.openai_model_edit = QLineEdit(self.config.ai.openai_model)
        o_model_layout.addWidget(self.openai_model_edit)
        o_layout.addLayout(o_model_layout)
        layout.addWidget(openai_box)

        layout.addStretch()
        return widget

    def _toggle_echo(self, edit: QLineEdit, btn: QPushButton) -> None:
        if edit.echoMode() == QLineEdit.Password:
            edit.setEchoMode(QLineEdit.Normal)
            btn.setText("Hide")
        else:
            edit.setEchoMode(QLineEdit.Password)
            btn.setText("Show")

    def _build_apps_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.addWidget(QLabel("Approved Applications Allowlist:"))
        self.apps_table = QTableWidget()
        self.apps_table.setColumnCount(2)
        self.apps_table.setHorizontalHeaderLabels(["Application Name", "Executable / Path"])
        self.apps_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.apps_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        self._populate_apps_table()
        layout.addWidget(self.apps_table)

        btn_layout = QHBoxLayout()
        add_btn = QPushButton("Add Program (.exe)")
        add_btn.clicked.connect(self._add_app)
        btn_layout.addWidget(add_btn)

        remove_btn = QPushButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_app)
        btn_layout.addWidget(remove_btn)

        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.clicked.connect(self._reset_apps)
        btn_layout.addWidget(reset_btn)

        layout.addLayout(btn_layout)
        return widget

    def _populate_apps_table(self) -> None:
        self.apps_table.setRowCount(0)
        for name, path in self.config.approved_apps.items():
            row = self.apps_table.rowCount()
            self.apps_table.insertRow(row)
            self.apps_table.setItem(row, 0, QTableWidgetItem(name))
            self.apps_table.setItem(row, 1, QTableWidgetItem(path))

    def _add_app(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Application Executable", "C:\\", "Executables (*.exe *.bat *.cmd)"
        )
        if file_path:
            base_name = os.path.splitext(os.path.basename(file_path))[0].lower()
            row = self.apps_table.rowCount()
            self.apps_table.insertRow(row)
            self.apps_table.setItem(row, 0, QTableWidgetItem(base_name))
            self.apps_table.setItem(row, 1, QTableWidgetItem(file_path))

    def _remove_app(self) -> None:
        row = self.apps_table.currentRow()
        if row >= 0:
            self.apps_table.removeRow(row)

    def _reset_apps(self) -> None:
        self.config.approved_apps = get_default_approved_apps()
        self._populate_apps_table()

    def _save_and_close(self) -> None:
        self.config.voice.enabled = self.voice_enabled_cb.isChecked()
        self.config.voice.rate = self.rate_slider.value()
        self.config.voice.volume = self.vol_slider.value() / 100.0
        self.config.voice.voice_id = self.voice_combo.currentData() or ""

        # Update language
        chosen_lang = self.speech_lang_combo.currentData() or "en-US"
        self.config.voice.language = chosen_lang
        self.voice_input_mgr.set_language(chosen_lang)

        # Update selected microphone
        chosen_mic = self.mic_combo.currentData()
        self.voice_input_mgr.set_device_index(chosen_mic)

        self.config.ai.enabled = self.ai_enabled_cb.isChecked()
        self.config.ai.provider = self.provider_combo.currentData()
        self.config.ai.gemini_api_key = self.gemini_key_edit.text().strip()
        self.config.ai.gemini_model = self.gemini_model_edit.text().strip() or "gemini-2.5-flash"
        self.config.ai.openai_api_key = self.openai_key_edit.text().strip()
        self.config.ai.openai_model = self.openai_model_edit.text().strip() or "gpt-4o-mini"

        apps = {}
        for r in range(self.apps_table.rowCount()):
            name_item = self.apps_table.item(r, 0)
            path_item = self.apps_table.item(r, 1)
            if name_item and path_item:
                name = name_item.text().strip().lower()
                path = path_item.text().strip()
                if name and path:
                    apps[name] = path
        self.config.approved_apps = apps

        self.config.save()
        self.accept()


# ==============================================================================
# Main Application Window
# ==============================================================================
class MainWindow(QMainWindow):
    """Primary JARVIS Desktop Assistant Window."""

    sig_status_changed = Signal(str)
    sig_user_text_received = Signal(str)
    sig_speech_error = Signal(str)

    def __init__(self, assistant: Optional[JarvisAssistant] = None):
        super().__init__()
        self.setWindowTitle("JARVIS - Personal AI Desktop Assistant")
        self.resize(1060, 720)
        self.setMinimumSize(850, 560)

        # Thread management list
        self._running_threads: List[QThread] = []

        # Backend assistant
        self.assistant = assistant or JarvisAssistant(on_status_change=self._on_assistant_status_change)
        # Ensure callback is connected
        self.assistant._on_status_change = self._on_assistant_status_change

        # Voice input manager
        self.voice_input = VoiceInputManager(
            on_text=lambda t: self.sig_user_text_received.emit(t),
            on_status=lambda s: self.sig_status_changed.emit(s),
            on_error=lambda e: self.sig_speech_error.emit(e),
            language=getattr(self.assistant.config.voice, "language", "en-US"),
        )

        # Connect signals for thread safety
        self.sig_status_changed.connect(self._apply_status_ui)
        self.sig_user_text_received.connect(self._on_speech_text_safe)
        self.sig_speech_error.connect(self._on_speech_error_safe)

        self._init_ui()
        self._show_welcome_message()

    def _init_ui(self) -> None:
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._create_header_bar())

        content_splitter = QSplitter(Qt.Horizontal)
        content_splitter.setHandleWidth(1)
        content_splitter.setStyleSheet("QSplitter::handle { background-color: #1E293B; }")

        left_panel = self._create_control_panel()
        content_splitter.addWidget(left_panel)

        right_panel = self._create_chat_panel()
        content_splitter.addWidget(right_panel)

        content_splitter.setSizes([280, 780])
        root_layout.addWidget(content_splitter, 1)

    def _create_header_bar(self) -> QWidget:
        header = QWidget()
        header.setObjectName("HeaderBar")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(12)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title_lbl = QLabel("J.A.R.V.I.S.")
        title_lbl.setStyleSheet(
            "color: #00E5FF; font-size: 16px; font-weight: 800; letter-spacing: 2px;"
        )
        sub_lbl = QLabel("Personal AI Desktop Assistant")
        sub_lbl.setStyleSheet("color: #64748B; font-size: 11px;")
        title_box.addWidget(title_lbl)
        title_box.addWidget(sub_lbl)
        layout.addLayout(title_box)

        layout.addStretch()

        self.status_badge = QLabel("● IDLE")
        self.status_badge.setObjectName("StatusBadge")
        layout.addWidget(self.status_badge)

        self.mute_btn = QPushButton("Voice On")
        self.mute_btn.setToolTip("Toggle spoken replies")
        self.mute_btn.clicked.connect(self._toggle_mute)
        self._update_mute_btn_label()
        layout.addWidget(self.mute_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.setToolTip("Clear conversation history")
        clear_btn.clicked.connect(self._clear_chat)
        layout.addWidget(clear_btn)

        settings_btn = QPushButton("Settings")
        settings_btn.setToolTip("Configure voice, microphones, AI, and apps")
        settings_btn.clicked.connect(self._open_settings)
        layout.addWidget(settings_btn)

        return header

    def _create_control_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("ControlPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(16)

        arc_container = QHBoxLayout()
        arc_container.addStretch()
        self.arc_reactor = ArcReactorWidget()
        arc_container.addWidget(self.arc_reactor)
        arc_container.addStretch()
        layout.addLayout(arc_container)

        self.status_desc_lbl = QLabel("Systems operational. Standing by for directives.")
        self.status_desc_lbl.setAlignment(Qt.AlignCenter)
        self.status_desc_lbl.setWordWrap(True)
        self.status_desc_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; padding: 0 8px;")
        layout.addWidget(self.status_desc_lbl)

        self.listen_btn = QPushButton("Start Listening")
        self.listen_btn.setObjectName("PrimaryButton")
        self.listen_btn.setFixedHeight(38)
        self.listen_btn.setToolTip("Click to speak with microphone")
        self.listen_btn.clicked.connect(self._toggle_voice_input)
        layout.addWidget(self.listen_btn)

        self.continuous_cb = QCheckBox("Continuous Wake-Word Mode")
        self.continuous_cb.setStyleSheet("color: #38BDF8; font-size: 11px; padding: 2px 4px;")
        self.continuous_cb.setToolTip("Keeps listening for 'Hey Jarvis' wake word and commands continuously")
        self.continuous_cb.setChecked(True)
        layout.addWidget(self.continuous_cb)

        # Quick Language Selection
        lang_box = QVBoxLayout()
        lang_box.setSpacing(4)
        lang_hdr = QLabel("VOICE INPUT LANGUAGE")
        lang_hdr.setStyleSheet("color: #475569; font-size: 10px; font-weight: bold; letter-spacing: 1px;")
        lang_box.addWidget(lang_hdr)

        self.quick_lang_combo = QComboBox()
        self.quick_lang_combo.setStyleSheet("""
            QComboBox {
                background-color: #0B1528;
                border: 1px solid #1E293B;
                border-radius: 6px;
                color: #00E5FF;
                padding: 4px 8px;
                font-size: 11px;
            }
            QComboBox:hover {
                border-color: #00E5FF;
            }
        """)
        cur_lang = getattr(self.assistant.config.voice, "language", "en-US")
        sel_idx = 0
        for i, (name, code) in enumerate(SUPPORTED_LANGUAGES):
            self.quick_lang_combo.addItem(name, code)
            if code == cur_lang:
                sel_idx = i
        self.quick_lang_combo.setCurrentIndex(sel_idx)
        self.quick_lang_combo.currentIndexChanged.connect(self._on_quick_language_changed)
        lang_box.addWidget(self.quick_lang_combo)
        layout.addLayout(lang_box)

        chips_header = QLabel("VOICE & BROWSER CONTROLS")
        chips_header.setStyleSheet("color: #475569; font-size: 10px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(chips_header)

        quick_cmds = [
            ("Play TMKOC 500", "open YouTube and play Taarak Mehta episode 500"),
            ("Pause Video", "pause the video"),
            ("Resume Video", "resume playback"),
            ("Skip 30s", "skip forward 30 seconds"),
            ("Next Video", "play the next video"),
            ("Volume 70%", "increase the volume to 70 percent"),
            ("Search Google Qs", "open Google and search for latest Java interview questions"),
            ("Amazon Headphones", "open Amazon and search for wireless headphones"),
            ("Directions Charminar", "open Google Maps and show directions to Charminar"),
            ("Go to Sleep", "Jarvis, go to sleep"),
            ("Wake Up", "Hey Jarvis"),
            ("System Help", "help"),
        ]

        for label, cmd_text in quick_cmds:
            btn = QPushButton(label)
            btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #0B1528;
                    border: 1px solid #1E293B;
                    border-radius: 6px;
                    color: #94A3B8;
                    padding: 6px 10px;
                    font-size: 11px;
                    text-align: left;
                }
                QPushButton:hover {
                    background-color: #0F203C;
                    border-color: #00E5FF;
                    color: #00E5FF;
                }
                """
            )
            btn.clicked.connect(lambda checked=False, query=cmd_text: self.send_message(query))
            layout.addWidget(btn)

        layout.addStretch()

        ver_lbl = QLabel("JarvisAI Core • Python 3.11")
        ver_lbl.setAlignment(Qt.AlignCenter)
        ver_lbl.setStyleSheet("color: #334155; font-size: 10px;")
        layout.addWidget(ver_lbl)

        return panel

    def _create_chat_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("ChatContainer")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setFrameShape(QFrame.NoFrame)
        self.chat_scroll.setStyleSheet("background-color: transparent;")

        self.chat_content = QWidget()
        self.chat_content.setStyleSheet("background-color: transparent;")
        self.chat_layout = QVBoxLayout(self.chat_content)
        self.chat_layout.setContentsMargins(0, 0, 0, 0)
        self.chat_layout.setSpacing(10)
        self.chat_layout.addStretch()

        self.chat_scroll.setWidget(self.chat_content)
        layout.addWidget(self.chat_scroll, 1)

        input_bar = QHBoxLayout()
        input_bar.setSpacing(8)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(
            "Type a command or question (e.g., 'What time is it?', 'Open YouTube', 'Open Notepad', or 'help')..."
        )
        self.input_field.returnPressed.connect(self._on_send_clicked)
        input_bar.addWidget(self.input_field, 1)

        send_btn = QPushButton("Send")
        send_btn.setObjectName("PrimaryButton")
        send_btn.setFixedWidth(85)
        send_btn.clicked.connect(self._on_send_clicked)
        input_bar.addWidget(send_btn)

        layout.addLayout(input_bar)
        return panel

    def _show_welcome_message(self) -> None:
        has_ai = self.assistant.ai_client.is_configured()
        ai_status = (
            "Active (Ready for open questions)"
            if has_ai
            else "Unconfigured (Local commands fully operational)"
        )
        best_mic = self.voice_input.get_device_index()
        welcome_text = (
            f"**Greetings, {self.assistant.config.user_name}. JARVIS online.**\n\n"
            "All core diagnostic protocols verified. I am ready to process your desktop and web directives.\n\n"
            f"- **Universal Multi-Language:** Enabled (speaks & understands any language)\n"
            f"- **Speech Synthesis:** {'Active' if self.assistant.config.voice.enabled else 'Muted'}\n"
            f"- **AI Model Connection:** {ai_status}\n"
            f"- **Microphone Device Index:** {best_mic if best_mic is not None else 'Default'}\n\n"
            "You can type commands in any language, press **Start Listening** to speak, or type **'help'** for instructions."
        )
        self._add_chat_bubble("JARVIS", welcome_text, is_ai=False)

    def _add_chat_bubble(self, sender: str, text: str, is_ai: bool = False) -> None:
        count = self.chat_layout.count()
        bubble = ChatMessageWidget(sender=sender, text=text, is_ai=is_ai)
        self.chat_layout.insertWidget(count - 1, bubble)
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _scroll_to_bottom(self) -> None:
        vs = self.chat_scroll.verticalScrollBar()
        vs.setValue(vs.maximum())

    @Slot()
    def _on_send_clicked(self) -> None:
        text = self.input_field.text().strip()
        if not text:
            return
        self.input_field.clear()
        self.send_message(text)

    def send_message(self, text: str) -> None:
        """Dispatches user directive to background processing thread."""
        cleaned = text.strip()
        if not cleaned:
            return

        self._add_chat_bubble("User", cleaned)
        self._apply_status_ui("Thinking")

        # Spawn independent QThread
        task_thread = AssistantTaskThread(self.assistant, cleaned)
        self._running_threads.append(task_thread)

        task_thread.response_ready.connect(self._on_assistant_response)
        task_thread.finished.connect(
            lambda: self._running_threads.remove(task_thread)
            if task_thread in self._running_threads
            else None
        )
        task_thread.finished.connect(task_thread.deleteLater)
        task_thread.start()

    @Slot(object)
    def _on_assistant_response(self, response: AssistantResponse) -> None:
        """Called safely on main GUI thread when assistant response completes."""
        self._add_chat_bubble("JARVIS", response.text, is_ai=response.is_ai)

        if response.action == "exit":
            QTimer.singleShot(1500, self.close)

    def _on_assistant_status_change(self, status: str) -> None:
        try:
            self.sig_status_changed.emit(status)
        except Exception:
            pass

    @Slot(str)
    def _apply_status_ui(self, status: str) -> None:
        self.arc_reactor.set_status(status)

        status_colors = {
            "Idle": "#00E5FF",
            "Listening": "#00FFFF",
            "Thinking": "#F59E0B",
            "Speaking": "#38BDF8",
            "Sleeping": "#64748B",
            "Error": "#EF4444",
        }
        color = status_colors.get(status, "#00E5FF")
        self.status_badge.setText(f"● {status.upper()}")
        self.status_badge.setStyleSheet(
            f"background-color: #0F172A; border: 1px solid {color}; border-radius: 12px; "
            f"padding: 4px 12px; font-weight: 600; font-size: 11px; letter-spacing: 1px; color: {color};"
        )

        descriptions = {
            "Idle": "Systems operational. Standing by for directives.",
            "Listening": "Audio capture active. Speak clearly into your microphone.",
            "Thinking": "Evaluating directive through intelligence pipelines...",
            "Speaking": "Transmitting verbal response via speech synthesizer...",
            "Sleeping": "Assistant asleep. Say 'Hey Jarvis' or 'Wake up' to activate.",
            "Error": "An operational notice or hardware warning occurred.",
        }
        self.status_desc_lbl.setText(descriptions.get(status, "Standing by."))

    def _toggle_voice_input(self) -> None:
        if self.voice_input.is_listening():
            self.voice_input.stop_listening()
            self._update_listen_button(False)
        else:
            is_cont = getattr(self, "continuous_cb", None) is not None and self.continuous_cb.isChecked()
            started = self.voice_input.start_listening(continuous=is_cont)
            if started:
                self._update_listen_button(True)

    def _update_listen_button(self, is_listening: bool) -> None:
        if is_listening:
            self.listen_btn.setText("Stop Listening")
            self.listen_btn.setObjectName("ListenButtonActive")
        else:
            self.listen_btn.setText("Start Listening")
            self.listen_btn.setObjectName("PrimaryButton")
        self.listen_btn.setStyle(self.listen_btn.style())

    def _on_quick_language_changed(self, idx: int) -> None:
        lang_code = self.quick_lang_combo.itemData(idx) or "en-US"
        self.voice_input.set_language(lang_code)
        self.assistant.config.voice.language = lang_code
        self.assistant.config.save()

    @Slot(str)
    def _on_speech_text_safe(self, text: str) -> None:
        self._update_listen_button(False)
        self.send_message(text)

    @Slot(str)
    def _on_speech_error_safe(self, err_msg: str) -> None:
        self._update_listen_button(False)
        self.sig_status_changed.emit("Error")
        self._add_chat_bubble("JARVIS", f"**Voice Input Notice:** {err_msg}", is_ai=False)

    def _toggle_mute(self) -> None:
        new_mute = not self.assistant.is_muted()
        self.assistant.set_muted(new_mute)
        self._update_mute_btn_label()

    def _update_mute_btn_label(self) -> None:
        if self.assistant.is_muted():
            self.mute_btn.setText("Muted")
            self.mute_btn.setStyleSheet("color: #EF4444; border-color: #EF4444;")
        else:
            self.mute_btn.setText("Voice On")
            self.mute_btn.setStyleSheet("color: #38BDF8; border-color: #1E3A8A;")

    def _clear_chat(self) -> None:
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._show_welcome_message()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.assistant.config, self.voice_input, self)
        if dialog.exec():
            self.assistant.reload_settings()
            self._update_mute_btn_label()

    def closeEvent(self, event) -> None:
        self.voice_input.stop_listening()
        self.assistant.shutdown()
        event.accept()


# ==============================================================================
# Application Entry Point Helper
# ==============================================================================
def create_app() -> Tuple[QApplication, MainWindow]:
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
    app.setStyleSheet(JARVIS_STYLESHEET)
    window = MainWindow()
    return app, window
