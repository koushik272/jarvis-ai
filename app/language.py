"""
JarvisAI - Multi-Language Translation and Localization Engine
Provides universal multi-language understanding for any spoken or typed language
with Google Translate API integration and offline multi-lingual phrase fallbacks.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger("JarvisAI.Language")

# Major supported language codes for speech recognition and translation
SUPPORTED_LANGUAGES: List[Tuple[str, str]] = [
    ("Auto / English (US)", "en-US"),
    ("Hindi / हिन्दी (India)", "hi-IN"),
    ("English (India)", "en-IN"),
    ("Spanish / Español", "es-ES"),
    ("French / Français", "fr-FR"),
    ("German / Deutsch", "de-DE"),
    ("Telugu / తెలుగు", "te-IN"),
    ("Tamil / தமிழ்", "ta-IN"),
    ("Kannada / ಕನ್ನಡ", "kn-IN"),
    ("Bengali / বাংলা", "bn-IN"),
    ("Marathi / मराठी", "mr-IN"),
    ("Gujarati / ગુજરાતી", "gu-IN"),
    ("Urdu / اردو", "ur-IN"),
    ("Arabic / العربية", "ar-SA"),
    ("Russian / Русский", "ru-RU"),
    ("Chinese / 中文", "zh-CN"),
    ("Japanese / 日本語", "ja-JP"),
    ("Portuguese / Português", "pt-BR"),
    ("Italian / Italiano", "it-IT"),
    ("Korean / 한국어", "ko-KR"),
]

# Offline fallback dictionary for core system commands across common languages
OFFLINE_PHRASE_MAP: Dict[str, str] = {
    # Hindi / Hinglish
    "kya time hua hai": "what time is it",
    "kya time ho raha hai": "what time is it",
    "time kya hai": "what time is it",
    "samay kya hai": "what time is it",
    "समय क्या हुआ है": "what time is it",
    "समय क्या है": "what time is it",
    "aaj ka date kya hai": "what is today's date",
    "aaj ki tarikh kya hai": "what is today's date",
    "आज की तारीख क्या है": "what is today's date",
    "youtube kholo": "open youtube",
    "youtube open karo": "open youtube",
    "youtobe kholo": "open youtube",
    "यूट्यूब खोलो": "open youtube",
    "gana bajao": "play music",
    "gaana bajao": "play music",
    "kuch gana bajao": "play music",
    "kuch bajao": "play music",
    "music bajao": "play music",
    "play music": "play music",
    "mood theek karo": "any song according to my mood swing",
    "mood swing ho raha hai": "any song according to my mood swing",
    "mood ke hisab se gaana bajao": "any song according to my mood swing",
    "mood ke hisab se gana bajao": "any song according to my mood swing",
    "मूड ठीक करो": "any song according to my mood swing",
    "मूड स्विंग": "any song according to my mood swing",
    "मूड के हिसाब से गाना बजाओ": "any song according to my mood swing",
    "google kholo": "open google",
    "गूगल खोलो": "open google",
    "notepad kholo": "open notepad",
    "नोटपैड खोलो": "open notepad",
    "calculator kholo": "open calculator",
    "कैलकुलेटर खोलो": "open calculator",
    "namaste": "hello",
    "namaskar": "hello",
    "shukriya": "thank you",
    "dhanyawad": "thank you",
    "dhanyavad": "thank you",
    "band karo": "exit",
    "alvida": "goodbye",

    # Spanish
    "qué hora es": "what time is it",
    "que hora es": "what time is it",
    "cuál es la fecha de hoy": "what is today's date",
    "cual es la fecha de hoy": "what is today's date",
    "abre youtube": "open youtube",
    "abre google": "open google",
    "abre el bloc de notas": "open notepad",
    "abre la calculadora": "open calculator",
    "hola": "hello",
    "hola jarvis": "hello jarvis",
    "gracias": "thank you",
    "adiós": "goodbye",
    "adios": "goodbye",

    # French
    "quelle heure est-il": "what time is it",
    "quelle est la date d'aujourd'hui": "what is today's date",
    "ouvre youtube": "open youtube",
    "ouvre google": "open google",
    "ouvre le bloc-notes": "open notepad",
    "ouvre la calculatrice": "open calculator",
    "bonjour": "hello",
    "merci": "thank you",
    "au revoir": "goodbye",

    # German
    "wie spät ist es": "what time is it",
    "welcher tag ist heute": "what is today's date",
    "öffne youtube": "open youtube",
    "öffne google": "open google",
    "öffne den rechner": "open calculator",
    "öffne den taschenrechner": "open calculator",
    "öffne den editor": "open notepad",
    "hallo": "hello",
    "danke": "thank you",
    "auf wiedersehen": "goodbye",
}


def translate_to_english(text: str) -> Tuple[str, str]:
    """
    Translates input text from any language into English using Google Translate API
    with offline phrase map fallback for common system commands.
    Returns:
        (translated_text_in_english, detected_source_language_code)
    """
    cleaned = text.strip()
    if not cleaned:
        return "", "en"

    # 1. Quick check for exact matches in offline phrase map
    lower_norm = "".join(ch for ch in cleaned.lower() if not unicodedata.category(ch).startswith("P")).strip()
    if lower_norm in OFFLINE_PHRASE_MAP:
        return OFFLINE_PHRASE_MAP[lower_norm], "offline"
    if cleaned.lower() in OFFLINE_PHRASE_MAP:
        return OFFLINE_PHRASE_MAP[cleaned.lower()], "offline"

    # 2. Check Google Translate endpoint
    try:
        encoded = urllib.parse.quote(cleaned)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q={encoded}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
            },
        )
        with urllib.request.urlopen(req, timeout=3.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
            translated_parts = [p[0] for p in payload[0] if p and p[0]]
            translated_text = "".join(translated_parts).strip()
            detected_lang = payload[2] if len(payload) > 2 else "auto"
            if translated_text:
                return translated_text, detected_lang
    except Exception as e:
        logger.warning(f"Translation API error: {e}")

    # 3. Partial phrase fallback
    for phrase, english_equiv in OFFLINE_PHRASE_MAP.items():
        if phrase in lower_norm:
            return english_equiv, "offline"

    return cleaned, "en"


def translate_from_english(text: str, target_lang: str) -> str:
    """
    Translates English text into the target language (e.g. for conversational replies).
    If target_lang is 'en' or translation fails, returns original text.
    """
    if not target_lang or target_lang in ("en", "auto", "offline"):
        return text

    try:
        lang_code = target_lang.split("-")[0].lower()
        encoded = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl={lang_code}&dt=t&q={encoded}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            },
        )
        with urllib.request.urlopen(req, timeout=3.0) as response:
            payload = json.loads(response.read().decode("utf-8"))
            translated_parts = [p[0] for p in payload[0] if p and p[0]]
            res = "".join(translated_parts).strip()
            if res:
                return res
    except Exception:
        pass
    return text
