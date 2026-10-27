"""
JarvisAI - Settings and Configuration Manager
Handles persistent configuration, approved application allowlists,
voice preferences, and AI credentials.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional
from dotenv import load_dotenv

# Base paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_FILE = PROJECT_ROOT / "app_settings.json"
ENV_FILE = PROJECT_ROOT / ".env"

# Load environment variables once at module startup
load_dotenv(dotenv_path=ENV_FILE)


def find_executable(name: str) -> Optional[str]:
    """Find the full path of an executable on the system PATH."""
    return shutil.which(name)


def get_default_approved_apps() -> Dict[str, str]:
    """
    Returns an allowlist dictionary of approved application names
    mapped to executable commands or paths.
    """
    apps = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "paint": "mspaint.exe",
        "explorer": "explorer.exe",
        "taskmgr": "taskmgr.exe",
        "cmd": "cmd.exe",
        "powershell": "powershell.exe",
    }

    # Common Windows program paths
    chrome_path = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    if not chrome_path.exists():
        chrome_path = Path(
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe")
        )
    if chrome_path.exists():
        apps["chrome"] = str(chrome_path)

    edge_path = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if edge_path.exists():
        apps["edge"] = str(edge_path)

    vscode_path = find_executable("code")
    if vscode_path:
        apps["vscode"] = vscode_path
    else:
        vscode_local = Path(
            os.path.expanduser(r"~\AppData\Local\Programs\Microsoft VS Code\Code.exe")
        )
        if vscode_local.exists():
            apps["vscode"] = str(vscode_local)

    return apps


@dataclass
class VoiceConfig:
    enabled: bool = True
    rate: int = 175  # Words per minute (approx)
    volume: float = 0.9  # 0.0 to 1.0
    voice_index: int = 0  # 0 = default, 1 = alternative voice
    voice_id: str = ""  # Specific voice identifier if selected
    language: str = "en-US"  # BCP-47 speech recognition language code (e.g. en-US, hi-IN, es-ES)


@dataclass
class AIConfig:
    enabled: bool = True
    provider: str = "gemini"  # "gemini" or "openai"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 500


@dataclass
class AppConfig:
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    approved_apps: Dict[str, str] = field(default_factory=get_default_approved_apps)
    user_name: str = "Sir"
    assistant_name: str = "JARVIS"

    @classmethod
    def load(cls) -> "AppConfig":
        """Load settings from JSON file and merge with environment variables."""
        config = cls()

        # Load from .env first as base/fallback for API keys
        env_gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        env_openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        env_provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
        env_gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        env_openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

        if env_gemini_key:
            config.ai.gemini_api_key = env_gemini_key
        if env_openai_key:
            config.ai.openai_api_key = env_openai_key
        if env_provider in ("gemini", "openai"):
            config.ai.provider = env_provider
        if env_gemini_model:
            config.ai.gemini_model = env_gemini_model
        if env_openai_model:
            config.ai.openai_model = env_openai_model

        # Load stored JSON settings if available
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)

                # Voice
                v_data = data.get("voice", {})
                config.voice.enabled = v_data.get("enabled", config.voice.enabled)
                config.voice.rate = v_data.get("rate", config.voice.rate)
                config.voice.volume = v_data.get("volume", config.voice.volume)
                config.voice.voice_index = v_data.get("voice_index", config.voice.voice_index)
                config.voice.voice_id = v_data.get("voice_id", config.voice.voice_id)
                config.voice.language = v_data.get("language", config.voice.language)

                # AI
                ai_data = data.get("ai", {})
                config.ai.enabled = ai_data.get("enabled", config.ai.enabled)
                config.ai.provider = ai_data.get("provider", config.ai.provider)
                # Only overwrite API keys from JSON if non-empty
                json_gemini_key = ai_data.get("gemini_api_key", "").strip()
                if json_gemini_key:
                    config.ai.gemini_api_key = json_gemini_key
                json_openai_key = ai_data.get("openai_api_key", "").strip()
                if json_openai_key:
                    config.ai.openai_api_key = json_openai_key

                config.ai.gemini_model = ai_data.get("gemini_model", config.ai.gemini_model)
                config.ai.openai_model = ai_data.get("openai_model", config.ai.openai_model)
                config.ai.temperature = ai_data.get("temperature", config.ai.temperature)
                config.ai.max_tokens = ai_data.get("max_tokens", config.ai.max_tokens)

                # Apps
                stored_apps = data.get("approved_apps", {})
                if isinstance(stored_apps, dict) and stored_apps:
                    config.approved_apps.update(stored_apps)

                config.user_name = data.get("user_name", config.user_name)
                config.assistant_name = data.get("assistant_name", config.assistant_name)
            except Exception as e:
                # Corrupt or unreadable settings file - fallback to defaults
                print(f"[Settings] Warning: Failed to parse settings file: {e}")

        return config

    def save(self) -> None:
        """Save settings to JSON file."""
        try:
            # We save configuration without stripping keys, but in a sanitized local file
            data = asdict(self)
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"[Settings] Warning: Failed to save settings file: {e}")

    def is_ai_available(self) -> bool:
        """Returns True if the active AI provider has an API key configured."""
        if not self.ai.enabled:
            return False
        if self.ai.provider == "gemini":
            return bool(self.ai.gemini_api_key and self.ai.gemini_api_key.strip())
        elif self.ai.provider == "openai":
            return bool(self.ai.openai_api_key and self.ai.openai_api_key.strip())
        return False
