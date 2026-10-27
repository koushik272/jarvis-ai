"""
JarvisAI - Core Assistant Controller
Orchestrates command parsing, AI fallbacks, speech synthesis,
and assistant state transitions.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from app.ai_client import AIClient
from app.commands import CommandHandler, CommandResult
from app.settings import AppConfig
from app.voice_output import VoiceOutputManager

logger = logging.getLogger("JarvisAI.Assistant")


@dataclass
class AssistantResponse:
    text: str
    spoken_text: str = ""
    action: str = "none"
    is_ai: bool = False
    success: bool = True


def clean_text_for_speech(text: str) -> str:
    """Removes markdown syntax and symbols so the text-to-speech sounds natural."""
    # Remove markdown links [text](url) -> text
    t = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    # Remove bold, italics, bullets, code blocks
    t = re.sub(r"```[\s\S]*?```", " Code block omitted. ", t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = re.sub(r"[*_~#>•]", "", t)
    # Replace multiple spaces/newlines with single space
    t = re.sub(r"\s+", " ", t).strip()
    return t


class JarvisAssistant:
    """Core controller for Jarvis assistant operations."""

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        on_status_change: Optional[Callable[[str], None]] = None,
    ):
        self.config = config or AppConfig.load()
        self._on_status_change = on_status_change

        self.commands = CommandHandler(self.config)
        self.ai_client = AIClient(self.config)

        # Initialize TTS
        self.voice_output = VoiceOutputManager(
            rate=self.config.voice.rate,
            volume=self.config.voice.volume,
            voice_id=self.config.voice.voice_id,
            on_started=lambda: self._set_status("Speaking"),
            on_finished=lambda: self._set_status("Idle"),
        )
        if not self.config.voice.enabled:
            self.voice_output.set_muted(True)

        self._chat_history: List[Dict[str, str]] = []
        self._status = "Idle"
        self._is_sleeping = False

    def is_sleeping(self) -> bool:
        return self._is_sleeping

    def go_to_sleep(self) -> None:
        self._is_sleeping = True
        self._set_status("Sleeping")

    def wake_up(self) -> None:
        self._is_sleeping = False
        self._set_status("Idle")

    def _set_status(self, status: str) -> None:
        """Updates internal status and notifies callback."""
        self._status = status
        if self._on_status_change:
            try:
                self._on_status_change(status)
            except Exception as e:
                logger.error(f"Error in status callback: {e}")

    def get_status(self) -> str:
        return self._status

    def set_muted(self, muted: bool) -> None:
        """Mutes or unmutes speech output."""
        self.config.voice.enabled = not muted
        self.config.save()
        self.voice_output.set_muted(muted)

    def is_muted(self) -> bool:
        return self.voice_output.is_muted()

    def process_message(self, user_text: str) -> AssistantResponse:
        """
        Processes a user message (from text input or speech recognition).
        Evaluates local commands first; falls back to AI client if not handled.
        """
        cleaned = user_text.strip()
        if not cleaned:
            return AssistantResponse(text="Yes, Sir? How may I assist you?")

        # If assistant is sleeping, only wake on wake-word
        if self._is_sleeping:
            if re.search(r"\b(?:wake\s+up|hey\s+jarvis|jarvis|meluko)\b", cleaned.lower()):
                self.wake_up()
                resp = f"Yes, {self.config.user_name}? I am online and listening."
                self._speak_if_enabled(resp)
                self._chat_history.append({"sender": "jarvis", "text": resp})
                return AssistantResponse(text=resp, spoken_text=resp, action="wake", success=True)
            else:
                return AssistantResponse(
                    text="[Assistant is asleep. Say 'Hey Jarvis' or 'Wake up' to activate]",
                    spoken_text="",
                    action="sleep",
                    success=True,
                )

        # Save to chat history
        self._chat_history.append({"sender": "user", "text": cleaned})

        self._set_status("Thinking")

        # 1. Process local commands
        cmd_result: CommandResult = self.commands.process_command(cleaned)

        if cmd_result.handled:
            resp_text = cmd_result.response
            spoken = clean_text_for_speech(resp_text) if cmd_result.should_speak else ""

            # Check if this was a sleep command
            if cmd_result.action == "sleep":
                self.go_to_sleep()
                self._speak_if_enabled(spoken)
                self._chat_history.append({"sender": "jarvis", "text": resp_text})
                return AssistantResponse(
                    text=resp_text,
                    spoken_text=spoken,
                    action="sleep",
                    success=True,
                )

            # Check if this was an exit command
            if cmd_result.action == "exit":
                self._speak_if_enabled(spoken)
                self._chat_history.append({"sender": "jarvis", "text": resp_text})
                return AssistantResponse(
                    text=resp_text,
                    spoken_text=spoken,
                    action="exit",
                    success=True,
                )

            self._speak_if_enabled(spoken)
            self._chat_history.append({"sender": "jarvis", "text": resp_text})
            # If not speaking, reset status to idle
            if not spoken or self.is_muted():
                self._set_status("Idle")

            return AssistantResponse(
                text=resp_text,
                spoken_text=spoken,
                action=cmd_result.action,
                success=True,
            )

        # 2. Command not handled by local rules -> Optional AI query
        if self.ai_client.is_configured():
            ai_success, ai_text = self.ai_client.ask(cleaned, self._chat_history)
            spoken = clean_text_for_speech(ai_text)
            self._speak_if_enabled(spoken)
            self._chat_history.append({"sender": "jarvis", "text": ai_text})
            if not spoken or self.is_muted():
                self._set_status("Idle")

            return AssistantResponse(
                text=ai_text,
                spoken_text=spoken,
                action="ai",
                is_ai=True,
                success=ai_success,
            )
        else:
            # AI is not configured - provide helpful guidance
            fallback_msg = self.commands.format_unsupported_command_message(cleaned)
            spoken = (
                f"I did not recognize the command: {cleaned}. "
                "You can configure an AI key in settings to enable full conversational intelligence, "
                "or type 'help' for local commands."
            )
            self._speak_if_enabled(spoken)
            self._chat_history.append({"sender": "jarvis", "text": fallback_msg})
            if not spoken or self.is_muted():
                self._set_status("Idle")

            return AssistantResponse(
                text=fallback_msg,
                spoken_text=spoken,
                action="fallback",
                is_ai=False,
                success=False,
            )

    def _speak_if_enabled(self, text: str) -> None:
        """Speaks the text if not muted and text is non-empty."""
        if text and not self.is_muted():
            self.voice_output.speak(text)

    def reload_settings(self) -> None:
        """Reloads configuration and updates all subordinate components."""
        self.config = AppConfig.load()
        self.commands.config = self.config
        self.ai_client.config = self.config
        self.voice_output.update_settings(
            rate=self.config.voice.rate,
            volume=self.config.voice.volume,
            voice_id=self.config.voice.voice_id,
        )
        self.voice_output.set_muted(not self.config.voice.enabled)

    def shutdown(self) -> None:
        """Clean shutdown of assistant threads."""
        self.voice_output.shutdown()
