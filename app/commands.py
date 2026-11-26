"""
JarvisAI - Command Processor
Handles intent recognition, local commands, system automation, and safety validations.
"""

from __future__ import annotations

import datetime
import difflib
import os
import re
import subprocess
import urllib.parse
import webbrowser
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.language import translate_to_english
from app.settings import AppConfig
from app.intent_parser import IntentParser, IntentType, ParsedIntent


@dataclass
class CommandResult:
    handled: bool
    response: str
    action: str = "none"  # "none", "web", "app", "help", "exit", "confirm_required", "ai_fallback"
    data: Optional[str] = None
    should_speak: bool = True
    requires_confirmation: bool = False
    pending_action: Optional[str] = None


# Approved website bookmarks mapping
APPROVED_WEBSITES: Dict[str, str] = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "youtobe": "https://www.youtube.com",
    "you tube": "https://www.youtube.com",
    "u tube": "https://www.youtube.com",
    "utube": "https://www.youtube.com",
    "github": "https://www.github.com",
    "wikipedia": "https://www.wikipedia.org",
    "reddit": "https://www.reddit.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "gmail": "https://mail.google.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
}

# Sensitive operations that must be blocked or require explicit confirmation
SENSITIVE_KEYWORDS = [
    "delete", "remove", "erase", "format", "rmdir", "del", "shutdown",
    "restart", "reboot", "kill", "uninstall", "drop database"
]

# Mood-to-Playlist mappings for adaptive acoustic telemetry
MOOD_TABLE = [
    (
        "mood_swing",
        r"\b(?:mood\s*swings?|swinging\s+mood|bad\s+mood|mood\s+off|fix\s+my\s+mood|lift\s+my\s+mood|cheer\s+me\s+up|mood\s+booster)\b",
        "feel good mood booster uplifting songs playlist",
        "Calibrating audio to stabilize your emotional telemetry, Sir. Playing an uplifting mood-booster playlist to lift your spirits."
    ),
    (
        "stressed",
        r"\b(?:stress|stressed|anxious|anxiety|tension|overwhelmed|panic|calm\s+down)\b",
        "deep stress relief calming peaceful music",
        "Reducing systemic stress levels, Sir. Playing soothing, calming soundscapes to ease your mind."
    ),
    (
        "sad",
        r"\b(?:sad|depressed|unhappy|heartbroken|crying|lonely|gloomy|down|broken)\b",
        "comforting acoustic feel good healing songs",
        "Right by your side, Sir. Playing warm, comforting acoustic tracks to brighten your day."
    ),
    (
        "happy",
        r"\b(?:happy|joyful|cheerful|excited|celebrate|celebration|feeling\s+good|great\s+mood)\b",
        "upbeat feel good hits playlist",
        "Matching your high spirits, Sir! Playing upbeat, feel-good hits."
    ),
    (
        "chill",
        r"\b(?:chill|relax|relaxing|peaceful|soothing|mellow|lofi|lo-fi|aesthetic)\b",
        "chill lofi beats to relax to",
        "Setting acoustic ambiance to chill mode, Sir. Enjoy these relaxing beats."
    ),
    (
        "focus",
        r"\b(?:focus|study|studying|work|working|coding|concentrate|concentration)\b",
        "synthwave lofi coding focus beats",
        "Optimizing cognitive focus, Sir. Playing distraction-free concentration beats."
    ),
    (
        "workout",
        r"\b(?:workout|gym|exercise|hype|pumped|running|beast\s+mode|energetic|motivation|motivational)\b",
        "high energy workout beast mode motivation music",
        "Activating combat protocol energy, Sir! Playing high-octane workout beats."
    ),
    (
        "romantic",
        r"\b(?:romantic|love|date\s+night|romance)\b",
        "romantic acoustic love songs playlist",
        "Setting a romantic atmosphere, Sir. Playing sweet romantic melodies."
    ),
    (
        "party",
        r"\b(?:party|dance|dancing|club|edm|dj)\b",
        "top party dance club hits",
        "Initiating party protocol, Sir! Blasting top dance hits."
    ),
    (
        "sleep",
        r"\b(?:sleep|sleepy|sleeping|insomnia|bedtime|tired|exhausted)\b",
        "deep sleep healing delta waves music",
        "Initiating rest protocol, Sir. Playing soothing sleep-inducing melodies."
    ),
    (
        "angry",
        r"\b(?:angry|mad|furious|frustrated|rage|irritated)\b",
        "calming peaceful zen music anger relief",
        "Disengaging stress and restoring tranquility, Sir. Playing calming zen harmonies."
    ),
    (
        "bored",
        r"\b(?:bored|boring)\b",
        "exciting upbeat pop music hits",
        "Let's shake things up, Sir! Playing exciting upbeat pop hits to cure your boredom."
    ),
]


class CommandHandler:
    """Processes user queries against approved commands, web URLs, and applications."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or AppConfig.load()
        self.last_detected_lang = "en"
        self.intent_parser = IntentParser()
        self._browser_ctrl = None

    @property
    def browser(self):
        """Lazily initializes and returns the Playwright BrowserAutomationController."""
        if self._browser_ctrl is None:
            try:
                from app.browser_automation import BrowserAutomationController
                self._browser_ctrl = BrowserAutomationController.get_instance()
            except Exception as e:
                import logging
                logging.getLogger("JarvisAI.Commands").warning(f"Browser controller init error: {e}")
        return self._browser_ctrl

    def process_command(self, query: str) -> CommandResult:
        """
        Main entry point to evaluate and execute a user command.
        Supports any human language via real-time automatic translation.
        Returns a CommandResult indicating response and actions taken.
        """
        cleaned = query.strip()
        if not cleaned:
            return CommandResult(
                handled=True,
                response="Yes, Sir? I am listening.",
                action="none",
                should_speak=False,
            )

        # 1. Fast direct evaluation (English and offline patterns)
        direct_result = self._evaluate_intent(cleaned)
        if direct_result.handled:
            return direct_result

        # 2. Multi-language evaluation (Translate any language to English)
        eng_text, detected_lang = translate_to_english(cleaned)
        self.last_detected_lang = detected_lang

        if eng_text and eng_text.lower() != cleaned.lower():
            trans_result = self._evaluate_intent(eng_text)
            if trans_result.handled:
                return trans_result

        # 3. Unhandled by local commands -> eligible for AI
        return CommandResult(
            handled=False,
            response="",
            action="ai_fallback",
            data=cleaned,
            should_speak=True,
        )

    def _evaluate_intent(self, text: str) -> CommandResult:
        """Evaluates whether the given English or normalized command matches any intent."""
        cleaned = text.strip()
        lower = cleaned.lower()

        # 1. Safety check for potentially destructive or dangerous commands
        for word in SENSITIVE_KEYWORDS:
            if re.search(r"\b" + re.escape(word) + r"\b", lower):
                return CommandResult(
                    handled=True,
                    response=(
                        f"Safety Protocol Engaged: Commands containing sensitive action '{word}' "
                        "cannot be executed automatically. Jarvis does not execute arbitrary code or destructive operations."
                    ),
                    action="blocked",
                    should_speak=True,
                )

        # 2. Greetings & Status Check
        greeting_result = self._check_greetings(lower)
        if greeting_result:
            return greeting_result

        # 2.5 Structured Browser & Playback Intent Parsing (Playwright automation)
        parsed = self.intent_parser.parse(text)
        if parsed.intent != IntentType.UNKNOWN:
            structured_res = self._execute_structured_intent(parsed, text)
            if structured_res and structured_res.handled:
                return structured_res

        # Strip conversational and politeness prefixes / suffixes
        # e.g. "please play believer", "can you open youtobe", "jarvis what time is it"
        normalized = lower
        conversational_prefixes = [
            r"^(?:hey\s+|hi\s+|hello\s+)?jarvis[,\s]+",
            r"^jarvis\s+",
            r"^please\s+",
            r"^(?:can|could|would)\s+you\s+(?:please\s+)?",
            r"^i\s+(?:want|would like)\s+to\s+",
            r"^(?:kindly\s+|help\s+me\s+(?:to\s+)?|assist\s+me\s+(?:to\s+)?)",
        ]
        for pat in conversational_prefixes:
            normalized = re.sub(pat, "", normalized).strip()
        normalized = re.sub(r"\s+please$", "", normalized).strip()

        # 3. Help Command
        if normalized in ("help", "what can you do", "commands", "show commands", "list commands", "help me"):
            return self._handle_help()

        # 4. Time and Date
        time_result = self._check_time_and_date(normalized)
        if time_result:
            return time_result

        # 4.5 Mood Music & Telemetry ("any song according to my mood swing", "play chill music")
        mood_result = self._check_mood_music(normalized, cleaned)
        if mood_result:
            return mood_result

        # 4.6 Music & Video Playback on YouTube ("play ...", "play believer", "play music")
        play_result = self._check_play_music(normalized, cleaned)
        if play_result:
            return play_result

        # 5. Web Search ("search for ...", "google ...", "look up ...")
        search_result = self._check_web_search(normalized, cleaned)
        if search_result:
            return search_result

        # 6. Approved Websites ("open youtube", "open google", etc.)
        website_result = self._check_open_website(normalized)
        if website_result:
            return website_result

        # 7. Approved Applications ("open notepad", "launch calculator", etc.)
        app_result = self._check_open_app(normalized)
        if app_result:
            return app_result

        return CommandResult(handled=False, response="", action="none")

    def _check_greetings(self, text: str) -> Optional[CommandResult]:
        """Recognize conversational greetings and identity questions."""
        # Clean punctuation
        t = re.sub(r"[^\w\s]", "", text).strip()

        # Exit / Shutdown
        if t in ("exit", "quit", "goodbye", "bye", "shutdown", "close jarvis"):
            return CommandResult(
                handled=True,
                response=f"Powering down auxiliary systems. Goodbye, {self.config.user_name}.",
                action="exit",
                should_speak=True,
            )

        # Basic greetings
        greetings = ["hello", "hi", "hey", "hey jarvis", "hello jarvis", "hi jarvis", "greetings"]
        if t in greetings or any(t.startswith(g + " ") for g in greetings):
            # Time-aware greeting
            hour = datetime.datetime.now().hour
            if hour < 12:
                time_greet = "Good morning"
            elif hour < 18:
                time_greet = "Good afternoon"
            else:
                time_greet = "Good evening"
            return CommandResult(
                handled=True,
                response=f"{time_greet}, {self.config.user_name}. JARVIS online and standing by. How may I assist you?",
                action="none",
                should_speak=True,
            )

        # Status check
        if t in ("how are you", "status", "system status", "how are you doing", "are you ready"):
            return CommandResult(
                handled=True,
                response=(
                    "All diagnostic systems report optimal status. "
                    "Processor threads clear, memory allocated, and speech synthesizers standing by, Sir."
                ),
                action="none",
                should_speak=True,
            )

        # Identity
        if t in ("who are you", "what are you", "what is your name", "introduce yourself"):
            return CommandResult(
                handled=True,
                response=(
                    f"I am {self.config.assistant_name} — Just A Rather Very Intelligent System. "
                    "Your personal desktop assistant, engineered to assist with system controls, "
                    "web queries, applications, and intelligence tasks."
                ),
                action="none",
                should_speak=True,
            )

        # Thanks
        if t in ("thank you", "thanks", "thanks jarvis", "thank you jarvis"):
            return CommandResult(
                handled=True,
                response=f"Always at your service, {self.config.user_name}.",
                action="none",
                should_speak=True,
            )

        return None

    def _execute_structured_intent(self, parsed: ParsedIntent, raw: str) -> Optional[CommandResult]:
        """Executes structured intents using the Playwright browser automation controller."""
        intent = parsed.intent

        # Sleep & Wake
        if intent == IntentType.GO_TO_SLEEP:
            return CommandResult(
                handled=True,
                response="Going to sleep, Sir. Call 'Hey Jarvis' whenever you need me.",
                action="sleep",
                should_speak=True,
            )

        if intent == IntentType.WAKE_UP:
            return CommandResult(
                handled=True,
                response="Yes, Sir? I am listening.",
                action="wake",
                should_speak=True,
            )

        # Media controls
        if intent == IntentType.PAUSE_MEDIA:
            if self.browser:
                ok, msg = self.browser.pause_media()
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response="Playback paused, Sir.", action="browser", should_speak=True)

        if intent == IntentType.RESUME_MEDIA:
            if self.browser:
                ok, msg = self.browser.resume_media()
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response="Resuming playback, Sir.", action="browser", should_speak=True)

        if intent == IntentType.SEEK_MEDIA:
            if self.browser:
                ok, msg = self.browser.seek_media(parsed.offset_seconds)
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response=f"Seeked {parsed.offset_seconds} seconds.", action="browser", should_speak=True)

        if intent == IntentType.NEXT_MEDIA:
            if self.browser:
                ok, msg = self.browser.next_media()
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response="Playing the next video, Sir.", action="browser", should_speak=True)

        if intent == IntentType.CONTROL_VOLUME:
            vol = parsed.volume_level or 70
            if self.browser:
                ok, msg = self.browser.control_volume(vol)
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response=f"Volume set to {vol} percent, Sir.", action="browser", should_speak=True)

        if intent == IntentType.TOGGLE_CAPTIONS:
            if self.browser:
                ok, msg = self.browser.toggle_captions()
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response="Subtitles toggled, Sir.", action="browser", should_speak=True)

        if intent == IntentType.STOP_MEDIA:
            if self.browser:
                ok, msg = self.browser.stop_media()
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)
            return CommandResult(handled=True, response="Video stopped, Sir.", action="browser", should_speak=True)

        # Play YouTube media (e.g. "open YouTube and play Taarak Mehta episode 500")
        if intent == IntentType.PLAY_MEDIA:
            query = parsed.query or "popular music"
            show = parsed.show or ""
            episode = parsed.episode or ""
            if self.browser:
                try:
                    ok, msg = self.browser.play_youtube(query, show=show, episode=episode)
                    if ok:
                        return CommandResult(
                            handled=True,
                            response=msg,
                            action="browser",
                            data=query,
                            should_speak=True,
                        )
                except Exception as e:
                    import logging
                    logging.getLogger("JarvisAI.Commands").warning(f"Browser play_youtube error: {e}")

        # Search Website (Google, Amazon)
        if intent == IntentType.SEARCH_WEBSITE:
            if parsed.website == "google":
                if self.browser:
                    ok, msg = self.browser.search_google(parsed.query or "")
                    return CommandResult(handled=True, response=msg, action="browser", data=parsed.query, should_speak=True)
            elif parsed.website == "amazon":
                if self.browser:
                    ok, msg = self.browser.search_amazon(parsed.query or "")
                    return CommandResult(handled=True, response=msg, action="browser", data=parsed.query, should_speak=True)

        # Open Website (GitHub, Maps, ChatGPT, Gmail, Python docs, etc.)
        if intent == IntentType.OPEN_WEBSITE:
            site = (parsed.website or "").lower()
            if site == "github":
                try:
                    if self.browser:
                        ok, msg = self.browser.navigate_github(parsed.query or "")
                        if ok:
                            return CommandResult(handled=True, response=msg, action="browser", data="https://www.github.com", should_speak=True)
                except Exception:
                    pass
                url = "https://www.github.com"
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
                return CommandResult(handled=True, response="Opening GitHub for you, Sir.", action="web", data=url, should_speak=True)

            elif site == "maps":
                dest = parsed.query or "Charminar"
                try:
                    if self.browser:
                        ok, msg = self.browser.open_maps_directions(dest)
                        if ok:
                            return CommandResult(handled=True, response=msg, action="browser", data=dest, should_speak=True)
                except Exception:
                    pass
                url = f"https://www.google.com/maps/dir//{urllib.parse.quote_plus(dest)}"
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
                return CommandResult(handled=True, response=f"Opening Google Maps and showing directions to {dest}, Sir.", action="web", data=url, should_speak=True)

            elif site == "chatgpt":
                try:
                    if self.browser:
                        ok, msg = self.browser.navigate_url("https://chatgpt.com", "ChatGPT")
                        if ok:
                            return CommandResult(handled=True, response=msg, action="browser", data="https://chatgpt.com", should_speak=True)
                except Exception:
                    pass
                url = "https://chatgpt.com"
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
                return CommandResult(handled=True, response="Opening ChatGPT for you, Sir.", action="web", data=url, should_speak=True)

            elif site == "gmail":
                try:
                    if self.browser:
                        ok, msg = self.browser.navigate_url("https://mail.google.com", "Gmail inbox")
                        if ok:
                            return CommandResult(handled=True, response=msg, action="browser", data="https://mail.google.com", should_speak=True)
                except Exception:
                    pass
                url = "https://mail.google.com"
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
                return CommandResult(handled=True, response="Opening Gmail for you, Sir.", action="web", data=url, should_speak=True)

            elif site == "python_docs":
                try:
                    if self.browser:
                        ok, msg = self.browser.navigate_url("https://docs.python.org", "Python documentation")
                        if ok:
                            return CommandResult(handled=True, response=msg, action="browser", data="https://docs.python.org", should_speak=True)
                except Exception:
                    pass
                url = "https://docs.python.org"
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
                return CommandResult(handled=True, response="Opening official Python documentation for you, Sir.", action="web", data=url, should_speak=True)

        # Open Application or Website
        if intent in (IntentType.OPEN_WEBSITE, IntentType.OPEN_APP):
            site = (parsed.website or parsed.app_name or "").lower()
            # If this is a local desktop application (e.g. notepad, calc), delegate to desktop app handler
            if site in self.config.approved_apps:
                return None

            target_name = (parsed.app_name or site).title()

            if site in APPROVED_WEBSITES:
                url = APPROVED_WEBSITES[site]
            elif "." in site:
                url = f"https://{site}" if not site.startswith("http") else site
            else:
                return None

            try:
                if self.browser:
                    ok, msg = self.browser.navigate_url(url, target_name)
                    if ok:
                        return CommandResult(handled=True, response=msg, action="browser", data=url, should_speak=True)
            except Exception:
                pass

            try:
                webbrowser.open(url)
            except Exception:
                pass
            return CommandResult(handled=True, response=f"Opening {target_name} for you, Sir.", action="web", data=url, should_speak=True)

        # Install App via Google Play Store
        if intent == IntentType.INSTALL_APP:
            query = parsed.query or "apps"
            url = f"https://play.google.com/store/search?q={urllib.parse.quote_plus(query)}&c=apps"
            try:
                webbrowser.open(url)
            except Exception:
                pass
            return CommandResult(handled=True, response=f"Opening Google Play Store to install {query}, Sir.", action="web", data=url, should_speak=True)

        # Manage Downloads
        if intent == IntentType.MANAGE_DOWNLOADS:
            return CommandResult(handled=True, response="Accessing your device downloads, Sir.", action="downloads", should_speak=True)

        # Scroll Page
        if intent == IntentType.SCROLL_PAGE:
            if self.browser:
                ok, msg = self.browser.scroll_page(parsed.direction or "down")
                return CommandResult(handled=True, response=msg, action="browser", should_speak=True)

        return None

    def _check_time_and_date(self, text: str) -> Optional[CommandResult]:
        """Handles time and date questions."""
        # Time patterns
        time_patterns = [
            r"\bwhat\s+time\s+is\s+it\b",
            r"\bcurrent\s+time\b",
            r"\btell\s+me\s+the\s+time\b",
            r"\bthe\s+time\b",
            r"^time$",
            r"\bwhat(?:'s|s)\s+the\s+time\b",
        ]
        for pat in time_patterns:
            if re.search(pat, text):
                now = datetime.datetime.now()
                time_str = now.strftime("%I:%M %p").lstrip("0")
                return CommandResult(
                    handled=True,
                    response=f"The current time is {time_str}, Sir.",
                    action="none",
                    should_speak=True,
                )

        # Date patterns
        date_patterns = [
            r"\bwhat\s+(?:is|'s|s)\s+(?:the\s+)?date\b",
            r"\bwhat\s+(?:is|'s|s)\s+today(?:'s|s)?\s+date\b",
            r"\btoday(?:'s|s)?\s+date\b",
            r"\bwhat\s+day\s+is\s+it\b",
            r"^date$",
            r"\bcurrent\s+date\b",
            r"\btell\s+me\s+the\s+date\b",
        ]
        for pat in date_patterns:
            if re.search(pat, text):
                now = datetime.datetime.now()
                date_str = now.strftime("%A, %B %d, %Y")
                return CommandResult(
                    handled=True,
                    response=f"Today is {date_str}, Sir.",
                    action="none",
                    should_speak=True,
                )

        return None

    def _check_mood_music(self, lower: str, raw: str) -> Optional[CommandResult]:
        """
        Handles requests for mood-based songs and playlists.
        Detects mood swings, emotional states (happy, sad, chill, stressed, workout, focus, etc.)
        and triggers curated, uplifting playlists on YouTube.
        """
        # Exclude purely informational or educational questions
        if re.match(r"^(?:what\s+is|what\s+causes?|why\s+do|how\s+to\s+stop|explain)\b", lower):
            return None

        # Check if the query asks for music/song or directly mentions mood swing/fix mood
        has_music_indicator = bool(
            re.search(r"\b(?:song|songs|music|track|tracks|beats?|playlist|play|listen|put\s+on|stream|hear)\b", lower)
            or re.search(r"^(?:any|some|a)\s+song\b", lower)
            or re.search(r"\bmood\s*swings?\b", lower)
            or re.search(r"\b(?:fix|lift|change)\s+(?:my\s+)?mood\b", lower)
        )

        if not has_music_indicator:
            return None

        detected_mood = None
        target_playlist = None
        response_msg = None

        # Check specific mood presets
        for mood_key, regex_pat, playlist, speech in MOOD_TABLE:
            if re.search(regex_pat, lower):
                detected_mood = mood_key
                target_playlist = playlist
                response_msg = speech
                break

        # Check for general mood requests (e.g. "any song according to my mood", "music for my mood")
        if not detected_mood:
            if re.search(r"(?:song|music|track|beats?|playlist|something|anything)\s+(?:according\s+to|for|based\s+on|matching)\s+(?:my\s+)?mood", lower) or \
               re.search(r"^(?:any|some|a)?\s*(?:song|music)\s+(?:for|according\s+to)\s+mood", lower) or \
               re.search(r"\bmood\s+song\b", lower):
                detected_mood = "general_mood"
                target_playlist = "feel good mood booster uplifting songs playlist"
                response_msg = "Right away, Sir. Putting on an adaptive feel-good playlist tuned to lift and balance your mood."

        if not detected_mood:
            return None

        display_title = target_playlist.title()
        encoded = urllib.parse.quote_plus(target_playlist)
        target_url = f"https://www.youtube.com/results?search_query={encoded}"

        # Attempt to extract direct video URL for immediate autoplay
        try:
            req = urllib.request.Request(
                target_url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko)"
                    )
                },
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                video_ids = re.findall(r"watch\?v=([a-zA-Z0-9_-]{11})", html)
                if video_ids:
                    target_url = f"https://www.youtube.com/watch?v={video_ids[0]}"
        except Exception:
            pass

        try:
            webbrowser.open(target_url)
            return CommandResult(
                handled=True,
                response=response_msg,
                action="web",
                data=target_url,
                should_speak=True,
            )
        except Exception as e:
            return CommandResult(
                handled=True,
                response=f"Attempted to play mood music, but encountered a browser error: {e}",
                action="error",
                should_speak=True,
            )

    def _check_play_music(self, lower: str, raw: str) -> Optional[CommandResult]:
        """Handles requests to play songs, music, or videos on YouTube."""
        # Normalize commands like "open youtobe and play believer" -> "play believer"
        raw_clean = re.sub(
            r"^(?:open|launch)\s+(?:youtobe|youtube)\s+(?:and\s+)?(?:to\s+)?(?:play\s+)?",
            "play ",
            lower,
        ).strip()

        target_song = None

        play_prefixes = [
            "play on youtube ",
            "play on youtobe ",
            "play song ",
            "play music ",
            "play video ",
            "play track ",
            "play ",
            "stream ",
            "listen to ",
            "gana bajao ",
            "gaana bajao ",
            "music bajao ",
            "reproduce ",
            "joue ",
            "spiele ",
        ]

        for p in play_prefixes:
            if raw_clean.startswith(p):
                target_song = raw_clean[len(p):].strip()
                break

        # Check suffixes like "believer play karo" or "shape of you bajao"
        if not target_song:
            suffix_match = re.match(r"^(.+?)\s+(?:play\s+karo|bajao|chalao|play)$", raw_clean)
            if suffix_match:
                target_song = suffix_match.group(1).strip()

        # Check generic "play music", "play something", "play anything"
        generic_triggers = {
            "play",
            "play music",
            "play a song",
            "play songs",
            "play something",
            "play anything",
            "play any music",
            "play any song",
            "play some music",
            "play some songs",
            "kuch bajao",
            "gana bajao",
            "gaana bajao",
            "music bajao",
            "koi gana bajao",
            "koi gaana bajao",
        }
        if raw_clean in generic_triggers:
            target_song = "top hits music playlist"

        if target_song is not None:
            # Strip trailing "on youtube" / "on youtobe"
            target_song = re.sub(r"\s+on\s+(?:youtube|youtobe)$", "", target_song).strip()
            # If target is generic phrase, map to top hits
            generic_targets = {
                "music", "song", "songs", "something", "anything",
                "any music", "some music", "any song", "some songs",
                "a song", "some good music", "hits", "popular music",
            }
            if not target_song or target_song.lower() in generic_targets:
                target_song = "top hits music playlist"

            display_title = target_song.title()
            encoded = urllib.parse.quote_plus(target_song)
            target_url = f"https://www.youtube.com/results?search_query={encoded}"

            # Attempt to extract direct video URL for immediate autoplay
            try:
                req = urllib.request.Request(
                    target_url,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko)"
                        )
                    },
                )
                with urllib.request.urlopen(req, timeout=3.5) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                    video_ids = re.findall(r"watch\?v=([a-zA-Z0-9_-]{11})", html)
                    if video_ids:
                        target_url = f"https://www.youtube.com/watch?v={video_ids[0]}"
            except Exception:
                pass

            try:
                webbrowser.open(target_url)
                return CommandResult(
                    handled=True,
                    response=f"Playing '{display_title}' on YouTube for you, Sir.",
                    action="web",
                    data=target_url,
                    should_speak=True,
                )
            except Exception as e:
                return CommandResult(
                    handled=True,
                    response=f"Attempted to play '{display_title}', but encountered a browser error: {e}",
                    action="error",
                    should_speak=True,
                )

        return None

    def _check_web_search(self, lower: str, raw: str) -> Optional[CommandResult]:
        """Checks for web search commands and opens search in default browser."""
        search_prefixes = [
            "search for ",
            "search ",
            "google for ",
            "google ",
            "look up ",
            "looking for information on ",
            "find information on ",
            "find information about ",
            "information on ",
            "information about ",
            "find on web ",
            "find ",
        ]

        for prefix in search_prefixes:
            if lower.startswith(prefix):
                query = raw[len(prefix):].strip()
                if query:
                    encoded_query = urllib.parse.quote_plus(query)
                    url = f"https://www.google.com/search?q={encoded_query}"
                    try:
                        webbrowser.open(url)
                        return CommandResult(
                            handled=True,
                            response=f"Searching the web for '{query}', Sir. Opening your browser now.",
                            action="web",
                            data=url,
                            should_speak=True,
                        )
                    except Exception as e:
                        return CommandResult(
                            handled=True,
                            response=f"I attempted to search for '{query}', but encountered a browser error: {e}",
                            action="error",
                            should_speak=True,
                        )
        return None

    def _check_open_website(self, lower: str) -> Optional[CommandResult]:
        """Checks for requests to open specific websites with typo tolerance."""
        # Direct word match e.g. "youtube", "youtobe", "google"
        if lower in ("youtube", "youtobe", "ytube", "yt"):
            url = APPROVED_WEBSITES["youtube"]
            try:
                webbrowser.open(url)
                return CommandResult(
                    handled=True,
                    response="Opening YouTube for you, Sir.",
                    action="web",
                    data=url,
                    should_speak=True,
                )
            except Exception as e:
                return CommandResult(handled=True, response=f"Failed to open YouTube: {e}", action="error")

        match = re.match(r"^(?:open|go\s+to|visit|launch)\s+([a-zA-Z0-9_\-\.\s]+)$", lower)
        if not match:
            return None

        target = match.group(1).strip().lower()
        # Normalize articles ("open the youtube" -> "youtube")
        target = re.sub(r"^(?:the|a|an)\s+", "", target)

        # Common typos & aliases mapping
        aliases = {
            "youtobe": "youtube",
            "youtub": "youtube",
            "ytube": "youtube",
            "yt": "youtube",
            "googel": "google",
            "gogle": "google",
            "googl": "google",
            "facebok": "facebook",
            "fb": "facebook",
            "gitub": "github",
            "gh": "github",
            "wikepedia": "wikipedia",
            "wiki": "wikipedia",
        }
        if target in aliases:
            target = aliases[target]
        else:
            # Fuzzy match against approved websites
            close_matches = difflib.get_close_matches(target, APPROVED_WEBSITES.keys(), n=1, cutoff=0.7)
            if close_matches:
                target = close_matches[0]

        # 1. Match in APPROVED_WEBSITES
        if target in APPROVED_WEBSITES:
            url = APPROVED_WEBSITES[target]
            site_name = target.title()
            try:
                webbrowser.open(url)
                return CommandResult(
                    handled=True,
                    response=f"Opening {site_name} for you, Sir.",
                    action="web",
                    data=url,
                    should_speak=True,
                )
            except Exception as e:
                return CommandResult(
                    handled=True,
                    response=f"Failed to open {site_name}: {e}",
                    action="error",
                    should_speak=True,
                )

        # 2. Check if user typed a valid URL or domain
        if target.startswith("http://") or target.startswith("https://"):
            url = target
            try:
                webbrowser.open(url)
                return CommandResult(
                    handled=True,
                    response=f"Navigating to {url}, Sir.",
                    action="web",
                    data=url,
                    should_speak=True,
                )
            except Exception as e:
                return CommandResult(
                    handled=True,
                    response=f"Failed to open URL: {e}",
                    action="error",
                    should_speak=True,
                )

        if "." in target and not target.endswith(".exe"):
            url = f"https://{target}"
            try:
                webbrowser.open(url)
                return CommandResult(
                    handled=True,
                    response=f"Opening {target}, Sir.",
                    action="web",
                    data=url,
                    should_speak=True,
                )
            except Exception as e:
                return CommandResult(
                    handled=True,
                    response=f"Failed to open {target}: {e}",
                    action="error",
                    should_speak=True,
                )

        # 3. If target is a clean single word, open www.[target].com
        if re.match(r"^[a-zA-Z0-9\-]+$", target) and target not in self.config.approved_apps:
            url = f"https://www.{target}.com"
            try:
                webbrowser.open(url)
                return CommandResult(
                    handled=True,
                    response=f"Opening {target.title()} ({url}), Sir.",
                    action="web",
                    data=url,
                    should_speak=True,
                )
            except Exception as e:
                return CommandResult(
                    handled=True,
                    response=f"Failed to open {target}: {e}",
                    action="error",
                    should_speak=True,
                )

        return None

    def _check_open_app(self, lower: str) -> Optional[CommandResult]:
        """Checks for requests to open approved desktop applications."""
        match = re.match(r"^(?:open|launch|start|run)\s+([a-zA-Z0-9_\-\.\s]+)$", lower)
        if not match:
            return None

        app_query = match.group(1).strip().lower()
        # Normalize articles ("open the calculator" -> "calculator")
        app_query = re.sub(r"^(?:the|a|an)\s+", "", app_query)

        # Check against approved applications allowlist
        approved_map = self.config.approved_apps

        target_exe = None
        app_display_name = app_query

        # Direct match or partial match
        if app_query in approved_map:
            target_exe = approved_map[app_query]
            app_display_name = app_query.title()
        else:
            # Check aliases
            aliases = {
                "text editor": "notepad",
                "calc": "calculator",
                "the calculator": "calculator",
                "rechner": "calculator",
                "taschenrechner": "calculator",
                "calculatrice": "calculator",
                "calculadora": "calculator",
                "browser": "chrome" if "chrome" in approved_map else "edge",
                "terminal": "powershell" if "powershell" in approved_map else "cmd",
                "vs code": "vscode",
                "code": "vscode",
                "files": "explorer",
                "file manager": "explorer",
            }
            if app_query in aliases and aliases[app_query] in approved_map:
                target_key = aliases[app_query]
                target_exe = approved_map[target_key]
                app_display_name = target_key.title()

        if target_exe:
            return self._launch_application(app_display_name, target_exe)

        return None

    def _launch_application(self, display_name: str, executable: str) -> CommandResult:
        """Safely launches an executable from the allowlist after validation."""
        # Validation: executable must be a known Windows command or valid existing file path
        is_path = os.path.isabs(executable) or "/" in executable or "\\" in executable
        if is_path and not os.path.exists(executable):
            return CommandResult(
                handled=True,
                response=(
                    f"Application launch failed: The configured path for '{display_name}' "
                    f"does not exist on this machine ({executable}). Please check Settings."
                ),
                action="error",
                should_speak=True,
            )

        try:
            # We launch detached using subprocess without shell=True to avoid raw shell injection
            # On Windows, os.startfile or subprocess.Popen with executable list
            if is_path:
                subprocess.Popen([executable], shell=False)
            else:
                # System binary like notepad.exe, calc.exe
                # Use startfile or Popen
                subprocess.Popen([executable], shell=False)

            return CommandResult(
                handled=True,
                response=f"Launching {display_name}, Sir.",
                action="app",
                data=display_name,
                should_speak=True,
            )
        except Exception as e:
            return CommandResult(
                handled=True,
                response=f"Unable to launch {display_name}: {e}",
                action="error",
                should_speak=True,
            )

    def _handle_help(self) -> CommandResult:
        """Returns the help menu with supported capabilities."""
        help_text = (
            "**JARVIS System Capabilities:**\n\n"
            "• **Conversational:** Greetings, 'how are you', 'who are you', 'status'\n"
            "• **Time & Date:** 'What time is it?', 'What is today's date?'\n"
            "• **Web Browsing:** 'Open Google', 'Open YouTube', 'Open GitHub', 'Open Wikipedia'\n"
            "• **Web Search:** 'Search for [topic]', 'Google [topic]', 'Look up [topic]'\n"
            "• **Desktop Apps:** 'Open Notepad', 'Open Calculator', 'Open Paint', 'Open Explorer', 'Open VS Code'\n"
            "• **Voice Controls:** Click 'Start Listening' or toggle mute in the header\n"
            "• **AI Intelligence:** Ask any question (e.g., 'Explain quantum computing'). "
            "Requires an API key configured in `.env` or Settings.\n"
            "• **System Safety:** Destruction commands and arbitrary code execution are blocked."
        )
        spoken_summary = (
            "Here are my core capabilities, Sir. I can tell the time and date, open approved websites "
            "and desktop applications, search the web, and answer questions through an optional AI model."
        )
        return CommandResult(
            handled=True,
            response=help_text,
            action="help",
            should_speak=True,
        )

    def format_unsupported_command_message(self, query: str) -> str:
        """Generates a helpful explanation when an unrecognized command is given and AI is offline."""
        return (
            f"I did not recognize the local command: \"{query}\".\n\n"
            "* Tip: To ask general knowledge or programming questions, configure an AI API key "
            "(Google Gemini or OpenAI) in the Settings tab or in your .env file.\n"
            "Type 'help' to see all available local commands."
        )
