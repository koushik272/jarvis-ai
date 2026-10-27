"""
JarvisAI - Voice Input (Speech Recognition)
Handles microphone input, background listening worker,
hardware auto-detection, ambient noise calibration, and robust error recovery.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("JarvisAI.VoiceInput")


def get_best_microphone_index() -> Optional[int]:
    """
    Scans available audio input devices and automatically chooses the best
    physical hardware microphone (Intel, Realtek, USB, etc.), filtering out
    virtual cables like Voice.ai, VB-Cable, or Stereo Mix.
    """
    try:
        import speech_recognition as sr
        names = sr.Microphone.list_microphone_names()
        priority_keywords = ["intel", "realtek", "array", "microphone array", "usb", "conexant", "synaptics"]
        blacklist_keywords = ["voice.ai", "cable", "virtual", "mapper", "stereo mix", "line in"]

        # 1. Search for real hardware microphone matching priority keywords
        for idx, name in enumerate(names):
            n_lower = name.lower()
            if any(k in n_lower for k in priority_keywords):
                if not any(b in n_lower for b in blacklist_keywords):
                    return idx

        # 2. Search for any device not in blacklist
        for idx, name in enumerate(names):
            n_lower = name.lower()
            if not any(b in n_lower for b in blacklist_keywords):
                return idx
    except Exception as e:
        logger.warning(f"Error finding best microphone: {e}")
    return None


def check_speech_recognition_available() -> Tuple[bool, str]:
    """Checks if speech_recognition and microphone support are installed and ready."""
    try:
        import speech_recognition as sr
    except ImportError:
        return False, "SpeechRecognition package is not installed."

    try:
        import pyaudio
    except ImportError:
        return False, "PyAudio is not installed. Microphone input requires PyAudio."

    try:
        p = pyaudio.PyAudio()
        count = p.get_device_count()
        input_devices = [
            p.get_device_info_by_index(i)
            for i in range(count)
            if p.get_device_info_by_index(i).get("maxInputChannels", 0) > 0
        ]
        p.terminate()
        if not input_devices:
            return False, "No audio input devices (microphones) detected on this computer."
    except Exception as e:
        return False, f"Audio hardware initialization error: {e}"

    return True, "Microphone available"


class VoiceInputWorker(threading.Thread):
    """
    Background worker that captures microphone audio and transcribes it
    without blocking the PySide6 UI loop.
    """

    def __init__(
        self,
        on_text_received: Callable[[str], None],
        on_status_change: Callable[[str], None],
        on_error: Callable[[str], None],
        device_index: Optional[int] = None,
        language: str = "en-US",
        continuous: bool = False,
    ):
        super().__init__(daemon=True, name="VoiceInput-Worker")
        self._on_text_received = on_text_received
        self._on_status_change = on_status_change
        self._on_error = on_error
        # Use provided device_index or auto-detect best physical hardware mic
        self._device_index = device_index if device_index is not None else get_best_microphone_index()
        self._language = language or "en-US"
        self._continuous = continuous
        self._is_active = True

    def stop(self) -> None:
        """Flags the worker to stop listening."""
        self._is_active = False

    def run(self) -> None:
        """Main listening cycle (single or continuous loop)."""
        available, reason = check_speech_recognition_available()
        if not available:
            self._on_error(reason)
            self._on_status_change("Error")
            return

        import speech_recognition as sr
        import time

        recognizer = sr.Recognizer()
        recognizer.energy_threshold = 250
        recognizer.dynamic_energy_threshold = True
        recognizer.pause_threshold = 0.8

        mic_args = {}
        if self._device_index is not None:
            mic_args["device_index"] = self._device_index

        try:
            with sr.Microphone(**mic_args) as source:
                # Initial ambient noise calibration
                recognizer.adjust_for_ambient_noise(source, duration=0.4)

                while self._is_active:
                    self._on_status_change("Listening")
                    try:
                        audio = recognizer.listen(source, timeout=6.0, phrase_time_limit=14.0)
                    except sr.WaitTimeoutError:
                        if not self._continuous:
                            if self._is_active:
                                self._on_error("Listening timed out: No speech detected.")
                                self._on_status_change("Idle")
                            return
                        continue

                    if not self._is_active:
                        break

                    self._on_status_change("Thinking")
                    try:
                        recognized_text = recognizer.recognize_google(audio, language=self._language)
                        if recognized_text and recognized_text.strip():
                            self._on_text_received(recognized_text.strip())
                    except sr.UnknownValueError:
                        if not self._continuous:
                            self._on_error(f"Could not understand audio in language [{self._language}]. Please speak clearly.")
                    except sr.RequestError as e:
                        self._on_error(f"Speech recognition network service unavailable: {e}")
                        if not self._continuous:
                            self._on_status_change("Error")
                            return
                        time.sleep(1.0)

                    if not self._continuous:
                        break
                    time.sleep(0.3)

            self._on_status_change("Idle")
        except Exception as e:
            logger.error(f"Microphone listening error: {e}")
            self._on_error(f"Microphone hardware error: {e}")
            self._on_status_change("Error")


class VoiceInputManager:
    """Public interface for managing background voice recognition."""

    def __init__(
        self,
        on_text: Callable[[str], None],
        on_status: Callable[[str], None],
        on_error: Callable[[str], None],
        language: str = "en-US",
    ):
        self._on_text = on_text
        self._on_status = on_status
        self._on_error = on_error
        self._language = language or "en-US"
        self._worker: Optional[VoiceInputWorker] = None
        self._device_index: Optional[int] = get_best_microphone_index()

    def set_language(self, language: str) -> None:
        self._language = language or "en-US"

    def get_language(self) -> str:
        return self._language

    def set_device_index(self, index: Optional[int]) -> None:
        self._device_index = index

    def get_device_index(self) -> Optional[int]:
        return self._device_index

    def is_listening(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def start_listening(self, continuous: bool = False) -> bool:
        """Starts an active background listening session (single or continuous)."""
        if self.is_listening():
            return True

        available, msg = check_speech_recognition_available()
        if not available:
            self._on_error(msg)
            return False

        def _on_text_wrapper(text: str) -> None:
            if not continuous:
                self._worker = None
            self._on_text(text)

        def _on_status_wrapper(st: str) -> None:
            self._on_status(st)

        def _on_error_wrapper(err: str) -> None:
            if not continuous:
                self._worker = None
            self._on_error(err)

        self._worker = VoiceInputWorker(
            on_text_received=_on_text_wrapper,
            on_status_change=_on_status_wrapper,
            on_error=_on_error_wrapper,
            device_index=self._device_index,
            language=self._language,
            continuous=continuous,
        )
        self._worker.start()
        return True

    def stop_listening(self) -> None:
        """Stops active listening session."""
        if self._worker:
            self._worker.stop()
            self._worker = None
        self._on_status("Idle")

    @staticmethod
    def get_microphones() -> List[Dict[str, Any]]:
        """Returns list of available microphone device names and indices."""
        devices = []
        try:
            import speech_recognition as sr
            names = sr.Microphone.list_microphone_names()
            for idx, name in enumerate(names):
                devices.append({"index": idx, "name": name})
        except Exception:
            pass
        return devices
