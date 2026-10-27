"""
JarvisAI - Optional AI LLM Client Integration
Supports Google Gemini and OpenAI with graceful degradation,
error handling, and secure credential handling.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

from app.settings import AppConfig

logger = logging.getLogger("JarvisAI.AIClient")

SYSTEM_INSTRUCTION = (
    "You are JARVIS, an advanced, sophisticated, and polite personal AI desktop assistant "
    "inspired by the AI in Iron Man. Keep your responses concise, intelligent, clear, and helpful. "
    "Do not use overly complex markdown tables or huge blocks unless requested. "
    "Address the user politely as 'Sir' (or user name if provided). "
    "Keep answers conversational and suitable for spoken text-to-speech."
)


class AIClient:
    """Manages optional remote AI LLM queries with robust error isolation."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or AppConfig.load()

    def is_configured(self) -> bool:
        """Checks whether the currently active AI provider has an API key."""
        return self.config.is_ai_available()

    def ask(self, prompt: str, chat_history: Optional[List[Dict[str, str]]] = None) -> Tuple[bool, str]:
        """
        Queries the configured AI provider.
        Returns:
            (success: bool, response_or_error_message: str)
        """
        if not self.config.ai.enabled:
            return False, "AI features are currently disabled in Settings."

        provider = (self.config.ai.provider or "gemini").lower()

        if provider == "gemini":
            return self._ask_gemini(prompt)
        elif provider == "openai":
            return self._ask_openai(prompt, chat_history)
        else:
            return False, f"Unknown AI provider configured: {provider}. Supported providers are 'gemini' and 'openai'."

    def _ask_gemini(self, prompt: str) -> Tuple[bool, str]:
        """Query Google Gemini API using the official google-genai SDK or REST fallback."""
        api_key = self.config.ai.gemini_api_key.strip()
        if not api_key or api_key == "your_gemini_api_key_here":
            return (
                False,
                "Gemini API key is not configured. Add your key to `.env` (GEMINI_API_KEY=...) "
                "or open Settings in Jarvis to configure it."
            )

        model_name = self.config.ai.gemini_model or "gemini-2.5-flash"

        try:
            # Try importing official google-genai
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=self.config.ai.temperature,
                    max_output_tokens=self.config.ai.max_tokens,
                ),
            )

            text = response.text if response and response.text else ""
            if not text.strip():
                return False, "Received an empty response from the Gemini model."
            return True, text.strip()

        except ImportError:
            # Fallback to direct REST API if SDK isn't available
            return self._ask_gemini_rest(api_key, model_name, prompt)
        except Exception as e:
            return self._handle_ai_exception(e, "Google Gemini")

    def _ask_gemini_rest(self, api_key: str, model_name: str, prompt: str) -> Tuple[bool, str]:
        """Direct REST fallback for Gemini if library import fails."""
        try:
            import requests

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            payload = {
                "contents": [{"parts": [{"text": f"{SYSTEM_INSTRUCTION}\n\nUser: {prompt}"}]}],
                "generationConfig": {
                    "temperature": self.config.ai.temperature,
                    "maxOutputTokens": self.config.ai.max_tokens,
                },
            }
            resp = requests.post(url, json=payload, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                if text:
                    return True, text.strip()
                return False, "Gemini returned no response text."
            elif resp.status_code in (401, 403):
                return False, "Gemini authentication failed: Invalid API key."
            elif resp.status_code == 429:
                return False, "Gemini rate limit exceeded. Please wait a moment."
            else:
                return False, f"Gemini API returned error code {resp.status_code}."
        except Exception as e:
            return self._handle_ai_exception(e, "Google Gemini REST")

    def _ask_openai(
        self, prompt: str, chat_history: Optional[List[Dict[str, str]]] = None
    ) -> Tuple[bool, str]:
        """Query OpenAI API using the official openai SDK."""
        api_key = self.config.ai.openai_api_key.strip()
        if not api_key or api_key == "your_openai_api_key_here":
            return (
                False,
                "OpenAI API key is not configured. Add your key to `.env` (OPENAI_API_KEY=...) "
                "or open Settings in Jarvis to configure it."
            )

        model_name = self.config.ai.openai_model or "gpt-4o-mini"

        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, timeout=25.0)

            messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
            if chat_history:
                # Add up to 4 recent messages for context
                for m in chat_history[-4:]:
                    role = "user" if m.get("sender") == "user" else "assistant"
                    messages.append({"role": role, "content": m.get("text", "")})

            messages.append({"role": "user", "content": prompt})

            completion = client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=self.config.ai.temperature,
                max_tokens=self.config.ai.max_tokens,
            )

            text = completion.choices[0].message.content
            if text:
                return True, text.strip()
            return False, "Received empty response from OpenAI."

        except Exception as e:
            return self._handle_ai_exception(e, "OpenAI")

    def _handle_ai_exception(self, err: Exception, provider_name: str) -> Tuple[bool, str]:
        """Translates low-level exceptions into safe, user-friendly messages without leaking keys."""
        err_msg = str(err).lower()
        logger.error(f"[{provider_name}] Error during API request: {type(err).__name__}: {err}")

        # Check common error categories
        if "401" in err_msg or "unauthorized" in err_msg or "invalid api key" in err_msg or "authentication" in err_msg:
            return False, f"Authentication Failed: The provided {provider_name} API key is invalid or expired."

        if "429" in err_msg or "rate limit" in err_msg or "quota" in err_msg or "resource_exhausted" in err_msg:
            return False, f"Rate Limit / Quota Exceeded: {provider_name} request limits reached. Please try again shortly."

        if "timeout" in err_msg or "timed out" in err_msg:
            return False, f"Request Timed Out: {provider_name} took too long to respond. Please verify your connection."

        if "connection" in err_msg or "failed to establish a new connection" in err_msg or "nameresolutionerror" in err_msg:
            return False, "Network Error: Could not reach the AI service. Please check your internet connection."

        # Generic safe error
        return False, f"AI Service Error ({provider_name}): Unable to complete request. ({type(err).__name__})"
