"""
JarvisAI - Natural Language Intent Parsing & Entity Extraction
Transforms spoken voice and typed commands into structured automation intents.
Supports English, Indian English, and Telugu-accented / bilingual expressions.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("JarvisAI.IntentParser")


class IntentType:
    OPEN_YOUTUBE_AND_PLAY = "OPEN_YOUTUBE_AND_PLAY"
    PLAY_MEDIA = "PLAY_MEDIA"
    PAUSE_MEDIA = "PAUSE_MEDIA"
    RESUME_MEDIA = "RESUME_MEDIA"
    SEEK_MEDIA = "SEEK_MEDIA"
    NEXT_MEDIA = "NEXT_MEDIA"
    CONTROL_VOLUME = "CONTROL_VOLUME"
    TOGGLE_CAPTIONS = "TOGGLE_CAPTIONS"
    STOP_MEDIA = "STOP_MEDIA"
    SEARCH_WEBSITE = "SEARCH_WEBSITE"
    OPEN_WEBSITE = "OPEN_WEBSITE"
    OPEN_APP = "OPEN_APP"
    INSTALL_APP = "INSTALL_APP"
    MANAGE_DOWNLOADS = "MANAGE_DOWNLOADS"
    DOWNLOAD_FILE = "DOWNLOAD_FILE"
    SCROLL_PAGE = "SCROLL_PAGE"
    GO_TO_SLEEP = "GO_TO_SLEEP"
    WAKE_UP = "WAKE_UP"
    TIME_DATE = "TIME_DATE"
    HELP = "HELP"
    UNKNOWN = "UNKNOWN"


@dataclass
class ParsedIntent:
    intent: str
    website: Optional[str] = None
    query: Optional[str] = None
    show: Optional[str] = None
    episode: Optional[str] = None
    app_name: Optional[str] = None
    package: Optional[str] = None
    offset_seconds: int = 0
    volume_level: Optional[int] = None
    direction: Optional[str] = None
    confidence: float = 1.0
    raw_text: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)


class IntentParser:
    """Parses natural voice commands into structured intent objects with entity extraction."""

    def __init__(self):
        self._init_patterns()

    def _init_patterns(self):
        # Known show name normalizers
        self.show_aliases = {
            "taarak mehta": "Taarak Mehta Ka Ooltah Chashmah",
            "tarak mehta": "Taarak Mehta Ka Ooltah Chashmah",
            "tmkoc": "Taarak Mehta Ka Ooltah Chashmah",
            "taarak mehta ka ooltah chashmah": "Taarak Mehta Ka Ooltah Chashmah",
            "cid": "CID",
            "the kapil sharma show": "The Kapil Sharma Show",
            "kapil sharma": "The Kapil Sharma Show",
        }

    def clean_voice_prefix(self, text: str) -> str:
        """Strips wake words, polite prefixes, and conversational openers."""
        t = text.strip()
        # Remove wake word "hey jarvis" / "jarvis" / "ok jarvis"
        t = re.sub(r"^(?:hey\s+|hi\s+|ok\s+|hello\s+)?jarvis[,\s:]*", "", t, flags=re.IGNORECASE)
        # Remove politeness openers
        t = re.sub(
            r"^(?:please|could you please|can you please|would you please|can you|could you|kindly)\s+",
            "",
            t,
            flags=re.IGNORECASE,
        )
        return t.strip()

    def parse(self, text: str) -> ParsedIntent:
        """Parses a raw text/voice command into a structured ParsedIntent."""
        raw = text.strip()
        raw_lower = re.sub(r"[.?!,]+$", "", raw.lower()).strip()

        # Check for wake word invocation alone ("Hey Jarvis", "Jarvis")
        if re.search(r"^(?:hey\s+|hi\s+|ok\s+|hello\s+)?jarvis$", raw_lower):
            return ParsedIntent(intent=IntentType.WAKE_UP, raw_text=raw)

        cleaned = self.clean_voice_prefix(raw)
        # Strip trailing punctuation
        lower = re.sub(r"[.?!,]+$", "", cleaned.lower()).strip()

        # -------------------------------------------------------------
        # 1. Sleep & Wake Control
        # -------------------------------------------------------------
        if re.search(r"\b(?:go\s+to\s+sleep|sleep\s+now|take\s+a\s+rest|paduko)\b", lower):
            return ParsedIntent(intent=IntentType.GO_TO_SLEEP, raw_text=raw)

        if re.search(r"\b(?:wake\s+up|meluko)\b", lower) and len(lower.split()) <= 4:
            return ParsedIntent(intent=IntentType.WAKE_UP, raw_text=raw)

        # -------------------------------------------------------------
        # 2. In-Page Media Controls (Pause, Resume, Seek, Next, Volume)
        # -------------------------------------------------------------
        # Pause
        if re.search(r"\b(?:pause|pause\s+the\s+video|pause\s+playback|pause\s+cheyyi|aapu|ruk\s+jao)\b", lower) and not re.search(r"\b(?:play|search|open)\b", lower):
            return ParsedIntent(intent=IntentType.PAUSE_MEDIA, raw_text=raw)

        # Resume / Continue
        if re.search(r"\b(?:resume|resume\s+playback|resume\s+the\s+video|continue|unpause|start\s+again)\b", lower):
            return ParsedIntent(intent=IntentType.RESUME_MEDIA, raw_text=raw)

        # Next video
        if re.search(r"\b(?:play\s+the\s+next\s+video|next\s+video|next\s+song|next\s+media|next\s+video\s+play\s+cheyyi)\b", lower):
            return ParsedIntent(intent=IntentType.NEXT_MEDIA, raw_text=raw)

        # Stop video
        if re.search(r"\b(?:stop\s+the\s+video|stop\s+video|stop\s+playback|band\s+karo)\b", lower):
            return ParsedIntent(intent=IntentType.STOP_MEDIA, raw_text=raw)

        # Subtitles / Captions
        if re.search(r"\b(?:turn\s+on\s+captions|turn\s+off\s+captions|toggle\s+captions|subtitles|captions)\b", lower):
            return ParsedIntent(intent=IntentType.TOGGLE_CAPTIONS, raw_text=raw)

        # Seek Forward: "skip forward 30 seconds", "forward 30 seconds", "go forward 10s"
        seek_fwd_match = re.search(r"(?:skip\s+forward|forward|go\s+forward|fast\s+forward|jump)\s+(\d+)\s*(?:seconds|sec|s)?", lower)
        if seek_fwd_match:
            sec = int(seek_fwd_match.group(1))
            return ParsedIntent(intent=IntentType.SEEK_MEDIA, offset_seconds=sec, raw_text=raw)

        # Seek Backward: "go back 10 seconds", "rewind 20 seconds", "backward 15 seconds"
        seek_bwd_match = re.search(r"(?:go\s+back|rewind|backward|back)\s+(\d+)\s*(?:seconds|sec|s)?", lower)
        if seek_bwd_match:
            sec = int(seek_bwd_match.group(1))
            return ParsedIntent(intent=IntentType.SEEK_MEDIA, offset_seconds=-sec, raw_text=raw)

        # Volume Controls: "increase volume to 70 percent", "set volume to 50%", "sound penchu", "volume tagginchu"
        vol_set_match = re.search(r"(?:set\s+volume|volume|sound|audio)\s+(?:to\s+)?(\d+)\s*(?:percent|%)?", lower)
        if vol_set_match:
            pct = int(vol_set_match.group(1))
            return ParsedIntent(intent=IntentType.CONTROL_VOLUME, volume_level=pct, raw_text=raw)

        vol_inc_match = re.search(r"(?:increase|raise|turn\s+up|boost)\s+(?:the\s+)?(?:volume|sound|audio)\s+(?:to\s+)?(\d+)?", lower)
        if vol_inc_match:
            val = int(vol_inc_match.group(1)) if vol_inc_match.group(1) else 80
            return ParsedIntent(intent=IntentType.CONTROL_VOLUME, volume_level=val, raw_text=raw)

        # Telugu volume idioms: "sound penchu", "volume tagginchu"
        if re.search(r"\b(?:sound|volume)\s+penchu\b", lower):
            return ParsedIntent(intent=IntentType.CONTROL_VOLUME, volume_level=80, raw_text=raw)
        if re.search(r"\b(?:sound|volume)\s+tagginchu\b", lower):
            return ParsedIntent(intent=IntentType.CONTROL_VOLUME, volume_level=30, raw_text=raw)

        # -------------------------------------------------------------
        # 3. Scrolling Automation ("scroll down", "scroll up")
        # -------------------------------------------------------------
        scroll_match = re.search(r"\bscroll\s+(down|up|bottom|top)\b", lower)
        if scroll_match:
            dir_str = scroll_match.group(1)
            return ParsedIntent(intent=IntentType.SCROLL_PAGE, direction=dir_str, raw_text=raw)

        # -------------------------------------------------------------
        # 4. Intelligent YouTube Media Automation
        # -------------------------------------------------------------
        # Example: "open YouTube and play Taarak Mehta Ka Ooltah Chashmah episode 500"
        # Example: "YouTube lo Taarak Mehta episode 500 play cheyyi" (Telugu)
        # Example: "play today's latest Telugu news"
        # Example: "search YouTube for Python tutorials and play the first relevant result"

        # Check Telugu pattern: "YouTube lo [content] play cheyyi / choodu"
        telugu_yt = re.search(r"(?:youtube\s+lo|youtube\s+lo\s+)\s*(.+?)\s+(?:play\s+cheyyi|play\s+chey|pettuko|choodu)$", lower)
        if telugu_yt:
            content_query = telugu_yt.group(1).strip()
            show, episode = self._extract_show_and_episode(content_query)
            return ParsedIntent(
                intent=IntentType.PLAY_MEDIA,
                website="youtube",
                query=content_query,
                show=show,
                episode=episode,
                raw_text=raw,
            )

        # "open youtube and play [content]"
        yt_open_and_play = re.search(
            r"^(?:open|launch)\s+(?:youtube|youtobe)\s+(?:and\s+)?(?:play|search\s+for|watch)\s+(.+)$",
            lower,
        )
        if yt_open_and_play:
            content = yt_open_and_play.group(1).strip()
            show, episode = self._extract_show_and_episode(content)
            return ParsedIntent(
                intent=IntentType.PLAY_MEDIA,
                website="youtube",
                query=content,
                show=show,
                episode=episode,
                raw_text=raw,
            )

        # "search youtube for [content] and play (the first relevant result)?"
        yt_search_and_play = re.search(
            r"^search\s+(?:youtube|youtobe)\s+for\s+(.+?)(?:\s+and\s+play.*)?$",
            lower,
        )
        if yt_search_and_play:
            content = yt_search_and_play.group(1).strip()
            show, episode = self._extract_show_and_episode(content)
            return ParsedIntent(
                intent=IntentType.PLAY_MEDIA,
                website="youtube",
                query=content,
                show=show,
                episode=episode,
                raw_text=raw,
            )

        # Direct "play [content]" (e.g. "play Taarak Mehta episode 500", "play latest Telugu news", "play Java full course")
        if lower.startswith("play ") or lower.startswith("watch "):
            content = re.sub(r"^(?:play|watch)\s+", "", lower).strip()
            # Strip trailing "on youtube"
            content = re.sub(r"\s+on\s+(?:youtube|youtobe)$", "", content).strip()
            show, episode = self._extract_show_and_episode(content)
            return ParsedIntent(
                intent=IntentType.PLAY_MEDIA,
                website="youtube",
                query=content,
                show=show,
                episode=episode,
                raw_text=raw,
            )

        # Standalone show and episode mentions without "play"
        # e.g. "Taarak Mehta Ka Ooltah Chashmah episode 500", "Naruto episode 167", "Friends season 1 episode 1"
        if re.search(r"\b(?:episode|ep|season\s*\d+\s+episode)\b", lower):
            show, episode = self._extract_show_and_episode(cleaned)
            if show or episode:
                return ParsedIntent(
                    intent=IntentType.PLAY_MEDIA,
                    website="youtube",
                    query=cleaned,
                    show=show,
                    episode=episode,
                    raw_text=raw,
                )

        # -------------------------------------------------------------
        # 5. Universal Website Navigation & Automated Search
        # -------------------------------------------------------------
        # "open google and search for latest java interview questions"
        # "Google lo Java interview questions vethuku" (Telugu)
        google_search = re.search(
            r"(?:open\s+google\s+(?:and\s+)?search\s+(?:for\s+)?|search\s+google\s+for\s+|google\s+lo\s+)(.+?)(?:\s+vethuku)?$",
            lower,
        )
        if google_search:
            q = google_search.group(1).strip()
            return ParsedIntent(intent=IntentType.SEARCH_WEBSITE, website="google", query=q, raw_text=raw)

        # "open amazon and search for wireless headphones"
        amazon_search = re.search(
            r"(?:open\s+amazon\s+(?:and\s+)?search\s+(?:for\s+)?|search\s+amazon\s+for\s+)(.+)$",
            lower,
        )
        if amazon_search:
            q = amazon_search.group(1).strip()
            return ParsedIntent(intent=IntentType.SEARCH_WEBSITE, website="amazon", query=q, raw_text=raw)

        # "open github and open my repositories" / "open github"
        if "github" in lower:
            if "repo" in lower or "repository" in lower or "repositories" in lower:
                return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="github", query="repositories", raw_text=raw)
            return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="github", raw_text=raw)

        # "open google maps and show directions to Charminar"
        maps_match = re.search(
            r"(?:open\s+(?:google\s+)?maps\s+(?:and\s+)?(?:show\s+)?(?:directions?\s+to\s+)?|directions?\s+to\s+)(.+)$",
            lower,
        )
        if maps_match and ("map" in lower or "direction" in lower):
            destination = maps_match.group(1).strip()
            return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="maps", query=destination, raw_text=raw)

        # "open chatgpt"
        if re.search(r"\b(?:open|launch)\s+chatgpt\b", lower):
            return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="chatgpt", raw_text=raw)

        # "open gmail" / "open gmail inbox"
        if re.search(r"\b(?:open|launch)\s+gmail(?:\s+inbox)?\b", lower):
            return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="gmail", raw_text=raw)

        # "open official python documentation"
        if re.search(r"\bpython\s+(?:docs|documentation)\b", lower):
            return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="python_docs", raw_text=raw)

        # "open youtube" / "open youtobe" / "open you tube" / "open utube"
        if re.search(r"^(?:open|launch|go\s+to|visit)\s+(?:youtube|youtobe|you\s+tube|u\s*tube)(?:\s+(?:site|website|com|app))?$", lower) or lower in ("youtube", "youtobe", "you tube", "u tube", "utube"):
            return ParsedIntent(intent=IntentType.OPEN_WEBSITE, website="youtube", raw_text=raw)

        # Play Store direct open
        if re.search(r"^(?:open|launch|go\s+to)\s+(?:the\s+)?(?:play\s*store|playstore|google\s+play)(?:\s+(?:app|store))?$", lower) or lower in ("playstore", "play store", "google play"):
            return ParsedIntent(intent=IntentType.OPEN_APP, app_name="Google Play Store", website="playstore", raw_text=raw)

        # Play Store Open & Download / Install / Search
        play_open_download = re.search(
            r"\b(?:open\s+(?:the\s+)?(?:play\s*store|playstore|google\s+play)\s+(?:and\s+|to\s+)?(?:download|install|search\s+for|get)?|play\s*store\s+(?:and\s+|to\s+)?(?:download|install|get))\s*(.*)$",
            lower,
        )

        play_install = re.search(r"\b(?:install|download|get)\s+([a-zA-Z0-9_\-\.\s]+?)(?:\s+(?:from|on|in)\s+(?:the\s+)?(?:play\s*store|playstore|google\s+play))?$", lower)
        play_search = re.search(r"\b(?:search\s+(?:the\s+)?(?:play\s*store|playstore)\s+(?:for\s+)?|(?:the\s+)?(?:play\s*store|playstore)\s+lo\s+)(.+)$", lower)

        if play_open_download:
            target_str = play_open_download.group(1).strip()
            target_str = re.sub(r"^(?:download|install|get|search\s+for)\s+", "", target_str).strip()
            extracted_app = target_str if target_str else "apps"
            if extracted_app.lower() in ("what we want", "what i want", "anything", "any app"):
                extracted_app = "apps"
            return ParsedIntent(intent=IntentType.INSTALL_APP, query=extracted_app, raw_text=raw)
        elif play_install and not ("permitted file" in lower or "http" in lower or "downloads" in lower):
            app_query = play_install.group(1).strip()
            return ParsedIntent(intent=IntentType.INSTALL_APP, query=app_query, raw_text=raw)
        elif play_search:
            search_query = play_search.group(1).strip()
            return ParsedIntent(intent=IntentType.INSTALL_APP, query=search_query, raw_text=raw)

        # Downloads Management
        if re.search(r"\b(?:open\s+downloads?|show\s+downloads?|manage\s+downloads?)\b", lower):
            return ParsedIntent(intent=IntentType.MANAGE_DOWNLOADS, raw_text=raw)

        # Generic "open [website or application]"
        open_web_match = re.search(r"^(?:open|go\s+to|visit|launch)\s+([a-zA-Z0-9_\-\.\s]+)$", lower)
        if open_web_match:
            site = open_web_match.group(1).strip().lower()
            return ParsedIntent(intent=IntentType.OPEN_APP, app_name=site.title(), website=site, raw_text=raw)

        return ParsedIntent(intent=IntentType.UNKNOWN, raw_text=raw)

    def _normalize_show_name(self, name: Optional[str]) -> Optional[str]:
        if not name:
            return None
        n_clean = name.strip()
        n_clean = re.sub(r"^(?:the|a|an)\s+", "", n_clean, flags=re.IGNORECASE).strip()
        n_lower = n_clean.lower()
        if n_lower in self.show_aliases:
            return self.show_aliases[n_lower]
        return n_clean.title()

    def _extract_show_and_episode(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Universally extracts any show title and episode number/identifier from any media query.
        Works dynamically across all television shows, anime, web series, cartoons, and podcasts.
        """
        cleaned = text.strip()
        # Clean query prefixes & language artifacts
        cleaned = re.sub(r"^(?:play|watch|stream|put\s+on|listen\s+to|choodu|pettuko)\s+", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"\s+on\s+(?:youtube|youtobe)$", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"\s+(?:play\s+cheyyi|play\s+chey|pettuko|choodu|play)$", "", cleaned, flags=re.IGNORECASE).strip()

        show_name = None
        episode_identifier = None

        # Pattern 1: "episode <ep> of <show>" or "season <S> episode <ep> of <show>"
        # e.g. "episode 500 of Taarak Mehta", "season 2 episode 4 of Breaking Bad", "episode 10 of Naruto"
        m_of = re.search(
            r"^(?:season\s*(\d+)\s+)?(?:episode|ep|part|#)\s*(\d+|latest|today|next)\s+of\s+(.+)$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if m_of:
            season_num = m_of.group(1)
            ep_val = m_of.group(2)
            show_name = m_of.group(3).strip()
            episode_identifier = f"Season {season_num} Episode {ep_val}" if season_num else ep_val
            return self._normalize_show_name(show_name), episode_identifier

        # Pattern 2: "<show> season <S> episode <ep>"
        # e.g. "Breaking Bad season 1 episode 1", "Friends season 2 episode 14", "Mirzapur s02e05"
        m_season_ep = re.search(
            r"^(.+?)\s+(?:season|s)\s*(\d+)\s*(?:episode|ep|e|part)\s*(\d+)(.*)$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if m_season_ep:
            show_name = m_season_ep.group(1).strip()
            season_num = m_season_ep.group(2)
            ep_num = m_season_ep.group(3)
            episode_identifier = f"Season {season_num} Episode {ep_num}"
            return self._normalize_show_name(show_name), episode_identifier

        # Pattern 3: "<show> (latest|next|today's|new) episode"
        # e.g. "Anupama latest episode", "Taarak Mehta next episode", "today's episode of Bigg Boss"
        m_special_ep = re.search(
            r"^(.+?)\s+(?:the\s+)?(latest|next|today'?s?|new)\s+(?:episode|ep|part)(.*)$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if m_special_ep:
            show_name = m_special_ep.group(1).strip()
            show_name = re.sub(r"\s+of$", "", show_name, flags=re.IGNORECASE).strip()
            ep_tag = m_special_ep.group(2).lower()
            return self._normalize_show_name(show_name), ep_tag

        # Pattern 4: "<show> episode <number>"
        # e.g. "Taarak Mehta Ka Ooltah Chashmah episode 500", "Naruto Shippuden episode 167", "Shinchan episode 45"
        m_show_ep = re.search(
            r"^(.+?)\s+(?:episode|ep|part|#)\s*(\d+)(.*)$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if m_show_ep:
            show_name = m_show_ep.group(1).strip()
            episode_identifier = m_show_ep.group(2).strip()
            return self._normalize_show_name(show_name), episode_identifier

        # Pattern 5: "<show> <number>" where number is 2-4 digits (e.g. "TMKOC 500", "CID 1120")
        m_num = re.search(
            r"^([a-zA-Z\s]{2,})\s+(\d{2,4})$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if m_num:
            show_name = m_num.group(1).strip()
            episode_identifier = m_num.group(2).strip()
            return self._normalize_show_name(show_name), episode_identifier

        # Pattern 6: Fallback for generic text containing an episode number
        m_any_ep = re.search(r"\b(?:episode|ep|part|#)\s*(\d+)\b", cleaned, flags=re.IGNORECASE)
        if m_any_ep:
            episode_identifier = m_any_ep.group(1)
            # Take everything before "episode" as show name
            before_ep = cleaned[: m_any_ep.start()].strip()
            if before_ep and len(before_ep) > 1:
                show_name = before_ep

        return self._normalize_show_name(show_name), episode_identifier
