"""
JarvisAI - Voice Output (Text-To-Speech)
Thread-safe speech synthesizer with queue management,
status callbacks, Windows SpeechSynthesizer integration, and graceful error handling.
"""

from __future__ import annotations

import logging
import os
import queue
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("JarvisAI.VoiceOutput")

SPEAKER_PS1 = Path(__file__).resolve().parent / "speaker.ps1"


class TTSWorker(threading.Thread):
    """
    Dedicated background worker thread for speech synthesis.
    Uses Windows native SpeechSynthesizer via speaker.ps1 as primary engine on Windows,
    with pyttsx3 fallback. Keeps UI 100% fluid and responsive.
    """

    def __init__(
        self,
        voice_rate: int = 175,
        voice_volume: float = 0.9,
        voice_id: str = "",
        on_started: Optional[Callable[[], None]] = None,
        on_finished: Optional[Callable[[], None]] = None,
    ):
        super().__init__(daemon=True, name="TTS-Worker-Thread")
        self._queue: queue.Queue[Optional[str]] = queue.Queue()
        self._running = True
        self._muted = False
        self._rate = voice_rate
        self._volume = max(0.0, min(1.0, voice_volume))
        self._voice_id = voice_id
        self._on_started = on_started
        self._on_finished = on_finished
        self._is_speaking = False
        self._active_proc: Optional[subprocess.Popen] = None

    def run(self) -> None:
        """Worker loop that drains speech requests."""
        while self._running:
            try:
                text = self._queue.get(timeout=0.2)
                if text is None:
                    break

                if self._muted or not text.strip():
                    self._queue.task_done()
                    continue

                self._is_speaking = True
                if self._on_started:
                    try:
                        self._on_started()
                    except Exception as e:
                        logger.error(f"Error in on_started callback: {e}")

                try:
                    self._speak_text(text)
                except Exception as e:
                    logger.error(f"Error during speech synthesis: {e}")
                finally:
                    self._is_speaking = False
                    if self._on_finished:
                        try:
                            self._on_finished()
                        except Exception as e:
                            logger.error(f"Error in on_finished callback: {e}")

                self._queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Unexpected error in TTS loop: {e}")

    def _speak_text(self, text: str) -> None:
        """Speaks the text using Windows SpeechSynthesizer PowerShell script."""
        # Map rate (100-300 wpm) to System.Speech rate scale (-10 to +10)
        # Default ~175 wpm maps to 0
        ps_rate = int((self._rate - 175) / 12)
        ps_rate = max(-10, min(10, ps_rate))
        ps_volume = int(self._volume * 100)

        if SPEAKER_PS1.exists():
            cmd = [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(SPEAKER_PS1),
                "-Text",
                text,
                "-Rate",
                str(ps_rate),
                "-Volume",
                str(ps_volume),
            ]
            if self._voice_id:
                cmd.extend(["-Voice", self._voice_id])

            self._active_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            self._active_proc.wait()
            self._active_proc = None
        else:
            # Fallback to pyttsx3 if speaker.ps1 is missing
            try:
                import pyttsx3
                engine = pyttsx3.init()
                engine.setProperty("rate", self._rate)
                engine.setProperty("volume", self._volume)
                engine.say(text)
                engine.runAndWait()
            except Exception as e:
                logger.warning(f"Fallback speech failed: {e}")

    def speak(self, text: str) -> None:
        """Queue text to be spoken."""
        if not self._muted and text.strip():
            self._queue.put(text)

    def stop(self) -> None:
        """Clears pending speech and terminates active playback."""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except Exception:
                break
        if self._active_proc and self._active_proc.poll() is None:
            try:
                self._active_proc.terminate()
            except Exception:
                pass
            self._active_proc = None
        self._is_speaking = False

    def set_muted(self, muted: bool) -> None:
        self._muted = muted
        if muted:
            self.stop()

    def is_muted(self) -> bool:
        return self._muted

    def set_rate(self, rate: int) -> None:
        self._rate = rate

    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, volume))

    def set_voice(self, voice_id: str) -> None:
        self._voice_id = voice_id

    def shutdown(self) -> None:
        self._running = False
        self.stop()
        self._queue.put(None)


class VoiceOutputManager:
    """Public interface for managing text-to-speech in Jarvis."""

    def __init__(
        self,
        rate: int = 175,
        volume: float = 0.9,
        voice_id: str = "",
        on_started: Optional[Callable[[], None]] = None,
        on_finished: Optional[Callable[[], None]] = None,
    ):
        self._worker = TTSWorker(
            voice_rate=rate,
            voice_volume=volume,
            voice_id=voice_id,
            on_started=on_started,
            on_finished=on_finished,
        )
        self._worker.start()

    def speak(self, text: str) -> None:
        self._worker.speak(text)

    def stop(self) -> None:
        self._worker.stop()

    def set_muted(self, muted: bool) -> None:
        self._worker.set_muted(muted)

    def is_muted(self) -> bool:
        return self._worker.is_muted()

    def update_settings(self, rate: int, volume: float, voice_id: str = "") -> None:
        self._worker.set_rate(rate)
        self._worker.set_volume(volume)
        if voice_id:
            self._worker.set_voice(voice_id)

    @staticmethod
    def get_available_voices() -> List[Dict[str, str]]:
        """Returns installed system voices using PowerShell System.Speech inquiry."""
        voices = [
            {"id": "Microsoft Zira Desktop", "name": "Microsoft Zira (Female, English)"},
            {"id": "Microsoft David Desktop", "name": "Microsoft David (Male, English)"},
        ]
        try:
            cmd = [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices().VoiceInfo.Name",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                lines = [l.strip() for l in res.stdout.strip().splitlines() if l.strip()]
                if lines:
                    found_voices = []
                    for v in lines:
                        found_voices.append({"id": v, "name": v})
                    return found_voices
        except Exception:
            pass
        return voices

    def shutdown(self) -> None:
        self._worker.shutdown()
